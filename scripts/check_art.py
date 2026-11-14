#!/usr/bin/env python3
"""Measure authored art in a full PDF against its art-free counterpart."""
import argparse
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
import pymupdf
from PIL import Image
from pypdf import PdfReader
from pypdf.generic import ContentStream
from check_tagged_art import is_art

# Frame lines of the ledger-leaf look (tokens/layout, Letter, pt).
TEXT_END, MARGIN_START = 435.6, 457.2
MARGIN_END = 579.6
LIVE_START, LIVE_END = 72.0, 712.8
LETTER_HEIGHT = 792  # The live area ends 79.2 pt above the foot of any paper (header/shared.tex).
INK_LEVEL = 245  # A pixel is ink when one channel is under this value (kit/kitlib.py).
CLUSTER_GAP = 24  # A gap of more than 24 pt ends the cluster of margin text (fill-by-rule 3.1).
ART_FOLDER = Path(__file__).resolve().parent.parent / 'pandoc' / 'art'
# Ink area limit of a vine tailpiece, 0.20 of its box (fill-by-rule section 5). It stands in
# for the record value until pandoc/art/record.json has the item.
TAIL_INK_LIMIT = {'s': 3110.0, 'm': 4666.0, 'l': 6221.0}
# Rule T (fill-by-rule 3.3): the step of a vine tailpiece follows the space.
TAIL_SPACE = 216.0  # The least space: three times the smallest height.
TAIL_STEPS = ((432.0, 'l'), (324.0, 'm'), (216.0, 's'))
TAIL_HEIGHT = {'s': 72, 'm': 108, 'l': 144}
TAIL_SMALLER = {'l': 'm', 'm': 's', 's': 's'}
# Rule V (fill-by-rule 3.4): the margin vine.
VINE_SPACE = 120.0  # A section heading reserves 8 body lines, 120 pt.
VINE_HEIGHT = 144.8
VINE_DROP = 14.0  # The vine top is 14 pt under the cluster foot.
VINE_CLEAR = 12  # The margin column is clear from the vine top to 12 pt under its foot.
INK_LIMIT = 0.060  # Rules T-9 and V-8: planned ink share of a page with a fill.
TAIL_CENTRE = 253.8  # Rule T-6: the centre line of the text that a tailpiece closes.
FILL_KINDS = ('vine-tailpiece', 'margin-vine')
PAGE_NAMES = {'landscape': 'landscape page', 'threshold': 'threshold page', 'contents': 'contents page',
              'table': 'table page', 'last': 'last page'}


@dataclass
class Item:
    page: int
    kind: str
    rect: pymupdf.Rect
    failures: list = field(default_factory=list)
    ident: str = ''  # The destination name of a fill. A fill is identified by it, not by its size.


def horizontal(drawing):
    """Return the box of a thin horizontal stroke or fill, or None."""
    rect = drawing['rect']
    return rect if rect.height < 2 and rect.width > 0 else None


def touches(rect, y):
    """Is y within 2 pt of the line or bar in rect?"""
    return rect.y0 - 2 <= y <= rect.y1 + 2


def wide_rules(rules, boxes, end=LIVE_END):
    """Return the table rules: a thin rule that runs from the text column into the margin column.

    Full-width prose (a figure explanation) and ink inside a diagram form do not count.
    """
    return [rect for rect in rules if rect.x0 < TEXT_END and rect.x1 > MARGIN_START
            and LIVE_START <= rect.y0 <= end
            and not any((box + (-1, -1, 1, 1)).contains(rect) for box in boxes)]


def sprig_page_rules(page, base, item, others, diagrams):
    """Return the failures of a section sprig: anchor, stem and page class."""
    r, failures = item.rect, []
    rules = [rect for rect in map(horizontal, base.get_drawings()) if rect is not None]
    ground = [rect for rect in rules
              if rect.width > 100 and abs(rect.x1 - TEXT_END) <= 2 and touches(rect, r.y1)]
    if abs(r.x0 - MARGIN_START) > 2 or not ground:
        failures.append('sprig is off anchor')
    stems = [rect for rect in map(horizontal, page.get_drawings()) if rect is not None
             and abs(rect.x0 - TEXT_END) <= 2 and abs(rect.x1 - MARGIN_START) <= 2 and touches(rect, r.y1)]
    if not stems:
        failures.append('sprig stem is missing')
    # Plan-merged D-d: no art on a full-measure table page.
    if wide_rules(rules, diagrams, live_end(page)):
        failures.append('sprig is on a full-measure table page')
    # Plan-merged 7.2.12: when two section headings share a page, the first one gets the sprig.
    if any(other.page == item.page and other.rect.y1 < r.y1 for other in others):
        failures.append('sprig is not the first on its page')
    return failures


def live_end(page):
    """Return the foot of the live area of the paper of this page (fill-by-rule 7.5)."""
    return page.cropbox.height - (LETTER_HEIGHT - LIVE_END)


def table_page(page, boxes=()):
    """Is this a full-measure table page? boxes are the non-art forms (diagrams) of the page."""
    rules = [rect for rect in map(horizontal, page.get_drawings()) if rect is not None]
    return bool(wide_rules(rules, boxes, live_end(page)))


def page_ink(page, boxes=()):
    """Return the boxes of the page ink in the live area.

    The page ink is the words, the drawings and the forms that are not art, on the
    art-free page. boxes are the non-art forms.
    """
    rects = [pymupdf.Rect(w[:4]) for w in page.get_text('words')]
    rects += [pymupdf.Rect(d['rect']) for d in page.get_drawings()]
    rects += [pymupdf.Rect(i['bbox']) for i in page.get_image_info()]
    rects += [pymupdf.Rect(b) for b in boxes]
    end = live_end(page)
    return [r for r in rects if r.y1 > LIVE_START and r.y0 < end]


def page_space(page, boxes=()):
    """Return (foot of the page ink, space): the space is the live foot minus the foot of the ink."""
    end = live_end(page)
    foot = max([min(r.y1, end) for r in page_ink(page, boxes)], default=LIVE_START)
    return foot, end - foot


def text_foot(page, boxes=()):
    """Return the lowest edge of the page ink in the text column."""
    end = live_end(page)
    return max([min(r.y1, end) for r in page_ink(page, boxes) if r.x0 < TEXT_END], default=LIVE_START)


def cluster_foot(page, rule_foot):
    """Return the foot of the margin text under a section rule: the stage line and the aside.

    A gap of more than 24 pt ends the cluster. With no margin text, it is the rule foot.
    """
    end = live_end(page)
    foot = rule_foot
    for top, bottom in sorted((w[1], w[3]) for w in page.get_text('words')
                              if w[0] >= MARGIN_START - 2 and rule_foot - 2 <= w[1] < end):
        if top - foot > CLUSTER_GAP:
            break
        foot = max(foot, bottom)
    return foot


def rendered_share(page):
    """Return the share of the page pixels that are ink at 144 dpi (a diagnostic, and the base of the plan)."""
    from PIL import Image, ImageChops
    pixmap = page.get_pixmap(dpi=144, alpha=False)
    image = Image.frombytes('RGB', (pixmap.width, pixmap.height), pixmap.samples)
    red, green, blue = image.split()
    darkest = ImageChops.darker(ImageChops.darker(red, green), blue)
    return sum(darkest.histogram()[:INK_LEVEL]) / (pixmap.width * pixmap.height)


def ink_shares(page, areas):
    """Return (rendered share, planned share): the planned share adds the ink areas (pt2) of the art items."""
    rendered = rendered_share(page)
    return rendered, rendered + sum(areas) / (page.rect.width * page.rect.height)


def planned_share(page, areas):
    """Return the rendered ink share of the art-free page plus the ink areas (pt2) of its art items."""
    return ink_shares(page, areas)[1]


def art_record():
    return json.loads((ART_FOLDER / 'record.json').read_text())


def art_ink(key, record=None, folder=None):
    """Return the ink area (pt2) of an art item.

    The value is ink_pt2 in pandoc/art/record.json. If the record lacks it, the value is the
    ink of the art PDF at 144 dpi. If the item has no PDF yet, it is the limit of a vine tailpiece.
    """
    record = art_record() if record is None else record
    folder = ART_FOLDER if folder is None else Path(folder)
    item = next((entry for entry in record.get('items', []) if entry['key'] == key), None)
    if item is not None and item.get('ink_pt2') is not None:
        return float(item['ink_pt2'])
    if (folder / f'{key}.pdf').is_file():
        with pymupdf.open(folder / f'{key}.pdf') as art:
            return round(rendered_share(art[0]) * art[0].rect.width * art[0].rect.height, 1)
    tail = re.fullmatch(r'tail-(?:pepper|saffron)-([sml])', key)
    if tail:
        return TAIL_INK_LIMIT[tail.group(1)]
    raise KeyError(key)


def sprig_ink(plant, record=None, folder=None):
    """Return the largest ink area of the three sprig forms of a plant. The check cannot tell the forms apart."""
    return max(art_ink(f'sprig-{plant}-{form}', record, folder) for form in (1, 2, 3))


def ink_centre(key, rect, record=None):
    """Return the horizontal centre of the drawing, without its ground rule, for an item placed at rect."""
    record = art_record() if record is None else record
    item = next((entry for entry in record.get('items', []) if entry['key'] == key), None)
    bbox = item.get('plant_bbox_pt') if item else None
    return rect.x0 + (bbox[0] + bbox[2]) / 2 if bbox else (rect.x0 + rect.x1) / 2


def page_class(page, number, count, dests, boxes=()):
    """Return the class of a page of the art-free build (fill-by-rule 3.1).

    dests are the destination names on the page. The class is landscape, threshold, contents,
    table, last or passage.
    """
    if page.rotation in (90, 270) or page.rect.width > page.rect.height:
        return 'landscape'
    if number == 1 or any(name.startswith('ncart-') or name == 'nctailanchor' for name in dests):
        return 'threshold'
    if 'nccontents' in dests:
        return 'contents'
    if table_page(page, boxes):
        return 'table'
    return 'last' if number == count else 'passage'



def dests_by_page(names, count):
    """Return the destination names on each page, from the dict of resolve_names()."""
    found = {index: set() for index in range(count)}
    for name, dest in names.items():
        if dest['page'] in found:
            found[dest['page']].add(name)
    return found


def part_plants(doc, dests):
    """Return, for each page, (heading id, plant) of the last Part opener at or before it, or None.

    The plant is read from the plate caption of the opener page: Piper nigrum is pepper
    and Crocus sativus is saffron. The caption stays visible in the art-free build.
    """
    found, current = [], None
    for index, page in enumerate(doc):
        openers = sorted(name[len('ncart-'):] for name in dests[index] if name.startswith('ncart-'))
        if openers:
            words = {word[4] for word in page.get_text('words')}
            plant = 'pepper' if {'Piper', 'nigrum'} <= words else 'saffron' if {'Crocus', 'sativus'} <= words else None
            current = (openers[0], plant)
        found.append(current)
    return found


def tail_step(space):
    """Return the step (s, m or l) of a vine tailpiece for a space, or None under 216 pt."""
    return next((step for start, step in TAIL_STEPS if space >= start), None)


def fill_plan(plain, sprigs, record=None, folder=None):
    """Return the fill plan of an art-free build: where rules T and V put a fill, and why not.

    sprigs lists (page index, heading id, rule foot) of the sections that keep their sprig
    after the removals. A page gets a tailpiece or a vine, not both. Each placement and each
    page that can carry a fill but gets none is in the result, with its rule.
    """
    record = art_record() if record is None else record
    boxes = figures(plain)
    tails, vines, skipped, plants, shares = [], [], [], {}, []
    with pymupdf.open(plain) as doc:
        count = len(doc)
        dests = dests_by_page(doc.resolve_names(), count)
        parts = part_plants(doc, dests)
        heading = {index: (name, foot) for index, name, foot in sprigs}
        placed = {}
        for index, page in enumerate(doc):
            number, found = index + 1, boxes.get(index, [])
            kind = page_class(page, number, count, dests[index], found)
            if kind in ('landscape', 'threshold', 'contents', 'last'):
                continue
            foot, space = page_space(page, found)
            shown = f'{space:.1f}'
            plant = parts[index][1] if parts[index] else None
            sprig = heading.get(index)
            ink = [sprig_ink(plant, record, folder)] if sprig and plant else []

            def refuse(rule, entry='tailpiece'):
                row = {'page': number, 'kind': entry, 'rule': rule}
                skipped.append({'id': sprig[0], **row} if entry == 'vine' else row)

            if kind == 'table':
                refuse(f'T-1: table page, space {shown} pt')
            elif sprig and space < TAIL_SPACE:
                # Rule V. A space of 216 pt or more goes to rule T, not to the vine.
                if space < VINE_SPACE:
                    refuse(f'V-2: space {shown} pt is under {VINE_SPACE:.0f} pt', 'vine')
                elif plant is None:
                    refuse('V-1: the page has no Part plant', 'vine')
                else:
                    top = cluster_foot(page, sprig[1]) + VINE_DROP
                    bottom = top + VINE_HEIGHT
                    margin = [r for r in page_ink(page, found) if r.x1 > MARGIN_START and r.x0 < MARGIN_END
                              and r.y1 > top and r.y0 < bottom + VINE_CLEAR]
                    limit = text_foot(page, found)
                    rendered, share = ink_shares(page, ink + [art_ink(f'sprig-{plant}-strong', record, folder)])
                    shares.append((number, rendered, share))
                    if margin:
                        refuse(f'V-6: margin ink at y {max(top, min(r.y0 for r in margin)):.1f} pt is under the vine', 'vine')
                    elif bottom > limit:
                        refuse(f'V-7: the vine foot {bottom:.1f} pt is lower than the text foot {limit:.1f} pt', 'vine')
                    elif share > INK_LIMIT:
                        refuse(f'V-8: planned ink share {share:.4f} is above {INK_LIMIT:.3f}', 'vine')
                    else:
                        vines.append({'id': sprig[0], 'page': number, 'drop': round(top - sprig[1], 1),
                                      'space': round(space, 1), 'rule': f'V: space {shown} pt'})
            elif space < TAIL_SPACE:
                refuse(f'T-2: space {shown} pt is under {TAIL_SPACE:.0f} pt')
            elif plant is None:
                refuse('T-5: the page has no Part plant')
            else:
                step, note = tail_step(space), ''
                if placed.get(number - 1) == (plant, step) and step != 's':
                    step, note = TAIL_SMALLER[step], f'; T-8: page {number - 1} has the same item'
                rendered, share = ink_shares(page, ink + [art_ink(f'tail-{plant}-{step}', record, folder)])
                shares.append((number, rendered, share))
                if share > INK_LIMIT:
                    refuse(f'T-9: planned ink share {share:.4f} is above {INK_LIMIT:.3f}')
                else:
                    placed[number], plants[number] = (plant, step), plant
                    tails.append({'page': number, 'part': parts[index][0], 'step': step,
                                  'space': round(space, 1),
                                  'rule': f'T: space {shown} pt, step {TAIL_HEIGHT[step]} pt{note}'})
    return {'pages': count, 'tailpieces': tails, 'vines': vines, 'not-placed': skipped, 'plants': plants,
            'ink': sorted(shares)}


def fill_record(plan, source):
    """Return the fill record of a plan: the plan and the SHA-1 of the source and of its removal list.

    The hashes are of the file bytes. Without a removal list, the hash is that of empty bytes.
    The Lua filter checks both before it paints a fill (fill-by-rule 7.3, guard 1).
    """
    source = Path(source)
    removals = Path(str(source) + '.art-removals.json')
    return {'version': 1, 'pages': plan['pages'],
            'source-sha1': hashlib.sha1(source.read_bytes()).hexdigest(),
            'removals-sha1': hashlib.sha1(removals.read_bytes() if removals.exists() else b'').hexdigest(),
            'tailpieces': plan['tailpieces'], 'vines': plan['vines'], 'not-placed': plan['not-placed']}


def write_fill_record(record, target):
    """Write the record. Return False, and leave the file alone, when the file has this content already."""
    target = Path(target)
    text = json.dumps(record, indent=2) + '\n'
    if target.exists() and target.read_text() == text:
        return False
    target.write_text(text)
    return True


def fill_lines(record):
    """Return one line for each placement and each page that gets no fill, with its rule."""
    lines = [f"Art fill: tailpiece page {entry['page']}, step {entry['step']}, Part {entry['part']}: {entry['rule']}"
             for entry in record['tailpieces']]
    lines += [f"Art fill: vine {entry['id']}, page {entry['page']}, drop {entry['drop']} pt: {entry['rule']}"
              for entry in record['vines']]
    lines += [f"Art not placed: {entry['kind']} {entry['id'] + ', ' if 'id' in entry else ''}"
              f"page {entry['page']}: {entry['rule']}" for entry in record['not-placed']]
    return lines


def ink_lines(plan):
    """Return one diagnostic line for each page where the plan read the ink share (not a rule, not in the record)."""
    return [f'Art ink: page {page}, rendered share {rendered:.4f}, planned share {planned:.4f}, limit {INK_LIMIT:.3f}'
            for page, rendered, planned in plan['ink']]


def front_matter_value(source, key):
    """Return the lower-case value of a front-matter key of a Markdown source, or None."""
    lines = Path(source).read_text().splitlines()
    if not lines or lines[0].strip() != '---':
        return None
    for line in lines[1:]:
        if line.strip() in ('---', '...'):
            break
        found = re.fullmatch(rf'{re.escape(key)}:\s*(.*?)\s*', line)
        if found:
            return found.group(1).strip('"\'').lower()
    return None


def fill_failures(item, base, klass, part, sprig, heading, before, boxes, record, engine):
    """Return the failures of a painted fill against rules T and V (fill-by-rule 3.3 and 3.4).

    klass is the class of the art-free page and part is (heading id, plant) of its Part. sprig is the
    section sprig item of the page, and heading its id. before is the vine tailpiece of the page before.
    XeLaTeX and LuaLaTeX flow their own pages, so only Tectonic reads the space rules (fill-by-rule 7.5).
    Tectonic is the reference engine of the page-keyed measures (plan-merged 8.3). On it, the balance rules
    hold: V-5 gives 12 to 16 pt under the aside, and T-7 puts a tailpiece in the middle of its space to 2 pt.
    The other two engines are safety checks. They check the page class, the anchors and the clearance:
    a vine is 12 pt or more under its aside (V-5), and a tailpiece has white above and below it that is
    its height or more and overlaps no ink (T-7). These engines set a margin note line 2.3 pt tighter and
    can set more text on a page, so the balance is not their rule (DOV-126b F4-7).
    """
    failures, r, tectonic = [], item.rect, engine == 'tectonic'
    foot, space = page_space(base, boxes)
    plant = part[1] if part else None
    ink = [sprig_ink(plant, record)] if sprig is not None and plant else []
    if item.kind == 'vine-tailpiece':
        found = re.fullmatch(r'ncfill-(\d+)-(tail-(pepper|saffron)-([sml]))', item.ident)
        if not found:
            return ['vine tailpiece has a bad destination name']
        named, key, kind_plant, step = int(found[1]), found[2], found[3], found[4]
        if named != item.page + 1:
            failures.append(f'vine tailpiece destination names page {named}')
        if klass != 'passage':
            failures.append(f'vine tailpiece is on a {PAGE_NAMES[klass]}')  # T-1
        if kind_plant != plant:
            failures.append(f'vine tailpiece plant {kind_plant} is not the plant of the Part ({plant})')  # T-5
        centre = ink_centre(key, r, record)
        if abs(centre - TAIL_CENTRE) > 2:  # T-6
            failures.append(f'vine tailpiece is off its centre line: ink centre x {centre:.1f}, line x {TAIL_CENTRE}')
        above, below = r.y0 - foot, live_end(base) - r.y1
        if klass == 'passage' and tectonic and abs(above - below) > 2:  # T-7, reference engine: the balance
            failures.append(f'vine tailpiece is off the middle of its space: {above:.1f} pt above, {below:.1f} pt below')
        if klass == 'passage' and not tectonic and min(above, below) < r.height:  # T-7, safety engine: the clearance
            failures.append(f'vine tailpiece has less white than its height ({r.height:.0f} pt): '
                            f'{above:.1f} pt above, {below:.1f} pt below')
        if klass == 'passage' and any(r.x0 < ink.x1 and ink.x0 < r.x1 and r.y0 < ink.y1 and ink.y0 < r.y1
                                      for ink in page_ink(base, boxes)):  # T-7: no overlap with a word or a drawing
            failures.append('vine tailpiece overlaps the ink of the page')
        if tectonic and klass == 'passage':
            if space < TAIL_SPACE:  # T-2
                failures.append(f'vine tailpiece space {space:.1f} pt is under {TAIL_SPACE:.0f} pt')
            elif r.height > TAIL_HEIGHT[tail_step(space)] + .1:  # T-3
                failures.append(f'vine tailpiece height {r.height:.0f} pt is above the step for space {space:.1f} pt')
            if before is not None and before.ident[len('ncfill-'):].split('-', 1)[1] == key and step != 's':
                failures.append('vine tailpiece repeats the item of the page before')  # T-8
            share = planned_share(base, ink + [art_ink(key, record)])
            if share > INK_LIMIT:  # T-9
                failures.append(f'vine tailpiece: planned ink share {share:.4f} is above {INK_LIMIT:.3f}')
        return failures
    found = re.fullmatch(r'ncvine-(pepper|saffron)-(.+)', item.ident)
    if not found:
        return ['vine has a bad destination name']
    kind_plant, name = found[1], found[2]
    if klass != 'passage':
        failures.append(f'vine is on a {PAGE_NAMES[klass]}')
    if sprig is None or heading != name:  # V-1
        failures.append(f"vine on heading '{name}' has no sprig")
    if kind_plant != plant:
        failures.append(f'vine plant {kind_plant} is not the plant of the Part ({plant})')
    if abs(r.x0 - MARGIN_START) > 2:  # V-4
        failures.append('vine is off anchor')
    if sprig is not None:
        gap = r.y0 - cluster_foot(base, sprig.rect.y1)
        if tectonic and not 12 - .05 <= gap <= 16 + .05:  # V-5, reference engine: 12 to 16 pt
            failures.append(f'vine is {gap:.1f} pt under its aside, not 12 to 16 pt')
        if not tectonic and gap < 12 - .05:  # V-5, safety engine: the 12 pt clearance
            failures.append(f'vine is {gap:.1f} pt under its aside, not 12 pt or more')
    if tectonic and klass == 'passage':
        if not VINE_SPACE <= space < TAIL_SPACE:  # V-2
            failures.append(f'vine space {space:.1f} pt is outside {VINE_SPACE:.0f} to {TAIL_SPACE:.0f} pt')
        if any(m.x1 > MARGIN_START and m.x0 < MARGIN_END and m.y1 > r.y0 and m.y0 < r.y1 + VINE_CLEAR
               for m in page_ink(base, boxes)):  # V-6
            failures.append('vine margin run is not clear')
        if r.y1 > text_foot(base, boxes) + .05:  # V-7
            failures.append('vine foot is lower than the text foot')
        share = planned_share(base, ink + [art_ink(f'sprig-{kind_plant}-strong', record)])
        if share > INK_LIMIT:  # V-8
            failures.append(f'vine: planned ink share {share:.4f} is above {INK_LIMIT:.3f}')
    return failures


def compare_fills(art, plan):
    """Return the stale-record errors: the fills that the build painted against the fills of the plan."""
    errors = []
    painted = {item.page + 1: item for item in art if item.kind == 'vine-tailpiece'}
    for entry in plan['tailpieces']:
        wanted = f"ncfill-{entry['page']}-tail-{plan['plants'][entry['page']]}-{entry['step']}"
        if entry['page'] not in painted:
            errors.append(f"fill record is stale: the tailpiece of page {entry['page']} is not placed")
        elif painted[entry['page']].ident != wanted:
            errors.append(f"fill record is stale: the tailpiece of page {entry['page']} is not the item {wanted!r}")
    planned = {entry['page'] for entry in plan['tailpieces']}
    errors += [f'fill record is stale: page {page} has a tailpiece that the plan does not place'
               for page in sorted(set(painted) - planned)]
    vines = {item.ident[len('ncvine-'):].split('-', 1)[1]: item for item in art if item.kind == 'margin-vine'}
    errors += [f"fill record is stale: the vine of {entry['id']} is not placed"
               for entry in plan['vines'] if entry['id'] not in vines]
    errors += [f'fill record is stale: page {item.page + 1} has a vine that the plan does not place'
               for name, item in sorted(vines.items()) if name not in {entry['id'] for entry in plan['vines']}]
    return errors


def multiply(m, n):
    a,b,c,d,e,f = m
    A,B,C,D,E,F = n
    return (a*A+c*B, b*A+d*B, a*C+c*D, b*C+d*D, a*E+c*F+e, b*E+d*F+f)


def placements(path):
    """Yield (page index, placed rect, form) for each form XObject drawn on a page."""
    pdf = PdfReader(path)
    for index, page in enumerate(pdf.pages):
        resources = page.get('/Resources', {}).get_object()
        forms = resources.get('/XObject', {})
        forms = forms.get_object() if forms else {}
        matrix = (1,0,0,1,0,0)
        stack = []
        for args, op in ContentStream(page.get_contents(), pdf).operations:
            if op == b'q':
                stack.append(matrix)
            elif op == b'Q':
                matrix = stack.pop()
            elif op == b'cm':
                matrix = multiply(matrix, tuple(map(float,args)))
            elif op == b'Do' and args[0] in forms:
                obj = forms[args[0]].get_object()
                if obj.get('/Subtype') != '/Form' or not obj.get('/BBox'):
                    continue
                x0,y0,x1,y1 = map(float, obj['/BBox'])
                a,b,c,d,e,f = matrix
                points = [(a*x+c*y+e, b*x+d*y+f) for x in (x0,x1) for y in (y0,y1)]
                h = float(page.mediabox.height)
                rect = pymupdf.Rect(min(x for x,y in points), h-max(y for x,y in points),
                                    max(x for x,y in points), h-min(y for x,y in points))
                yield index, rect, forms[args[0]]


def fill_name(names, heights, index, prefix, rect, edges):
    """Return the name of the fill destination (prefix) on page index at one of the y edges of rect, or ''."""
    for name, dest in sorted(names.items()):
        if name.startswith(prefix) and dest['page'] == index:
            y = heights[index] - dest['to'][1]
            if any(abs(y - edge) <= 2 for edge in edges):
                return name
    return ''


def items(path):
    result = []
    with pymupdf.open(path) as doc:
        names = doc.resolve_names()
        heights = [page.cropbox.height for page in doc]
    for index, rect, form in placements(path):
        if not is_art(form):
            continue
        x0,y0,x1,y1 = map(float, form.get_object()['/BBox'])
        width, height = x1-x0, y1-y0
        kind = ('cover' if height > 900 else 'plate' if height == 288 else 'tailpiece' if width == 216
                else 'mark' if width == 9 else 'sprig' if abs(height-36.8) < .1 else 'sprig-strong')
        ident = ''
        # A fill has its own destination. The 72 pt vine tailpiece and the end tailpiece have one box.
        if kind == 'tailpiece':
            ident = fill_name(names, heights, index, 'ncfill-', rect, (rect.y1,))
            kind = 'vine-tailpiece' if ident else kind
        elif kind == 'sprig-strong':
            ident = fill_name(names, heights, index, 'ncvine-', rect, (rect.y0, rect.y1))
            kind = 'margin-vine' if ident else kind
        result.append(Item(index,kind,rect,ident=ident))
    return result


def figures(path):
    """Return the boxes of the forms that are not authored art (diagrams), by page."""
    boxes = {}
    for index, rect, form in placements(path):
        if not is_art(form):
            boxes.setdefault(index, []).append(rect)
    return boxes


def painted_ink_centre(page, rect):
    """Measure artwork ink without its thin ground rule."""
    clip = pymupdf.Rect(rect.x0, rect.y0, rect.x1, rect.y1 - 3)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(4, 4), clip=clip,
                          colorspace=pymupdf.csRGB, alpha=False)
    bitmap = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    bounds = bitmap.convert('L').point(lambda value: 255 if value < 235 else 0).getbbox()
    if not bounds:
        return None
    return clip.x0 + (bounds[0] + bounds[2]) / 8


def measure(full, plain, engine='tectonic'):
    errors = []
    art = items(full)
    if not art:
        return art, ['no authored art forms found']
    a,b = pymupdf.open(full),pymupdf.open(plain)
    anchors = a.resolve_names()
    if len(a) != len(b):
        return art, [f'page count differs: {len(a)} and {len(b)}']
    components = []
    for n,(page,base) in enumerate(zip(a,b),1):
        aw = [(w[4],tuple(round(v,1) for v in w[:4])) for w in page.get_text('words')]
        bw = [(w[4],tuple(round(v,1) for v in w[:4])) for w in base.get_text('words')]
        if aw != bw:
            errors.append(f'page {n}: words or positions differ')
        # PyMuPDF reports text and path boxes in the unrotated crop-box space.
        band = pymupdf.Rect(18,18,base.cropbox.width-18,base.cropbox.height-18)
        for word in base.get_text('words'):
            if not band.contains(pymupdf.Rect(word[:4])):
                errors.append(f'page {n}: text enters edge band')
                break
        for drawing in base.get_drawings():
            rect = drawing['rect'] + (-.1,-.1,.1,.1)
            if not band.contains(rect):
                errors.append(f'page {n}: drawing enters edge band')
                break
    sprigs = [item for item in art if item.kind == 'sprig']
    diagrams = figures(plain)
    for item in art:
        page,base = a[item.page],b[item.page]
        r=item.rect
        start = len(errors)
        component = pymupdf.Rect(r)
        caption_words = []
        if item.kind == 'plate':
            nearby = [word for word in base.get_text('words')
                      if r.x0-2 <= word[0] and word[2] <= r.x1+2
                      and r.y1-3 <= word[1] <= r.y1+55]
            choices = (('Plate', 'I', 'Piper', 'nigrum', 'Black', 'pepper'),
                       ('Plate', 'II', 'Crocus', 'sativus', 'Saffron'))
            for choice in choices:
                selected = []
                for token in choice:
                    found = next((word for word in nearby if word[4] == token and word not in selected), None)
                    if found is None:
                        break
                    selected.append(found)
                if len(selected) == len(choice):
                    caption_words = selected
                    break
            if not caption_words:
                errors.append(f'page {item.page+1}: plate caption is missing')
            for word in caption_words:
                component |= pymupdf.Rect(word[:4])
        components.append((item, component))
        middle = (r.x0+r.x1)/2
        expected = page.rect.width/2 if item.kind == 'cover' else 518.4 if item.kind == 'plate' and middle > 400 else 253.8
        threshold = (item.kind in ('plate', 'tailpiece') and abs(middle - page.rect.width / 2) < 30)
        actual = painted_ink_centre(page, r) if threshold else middle
        if threshold:
            expected = page.rect.width / 2
        if item.kind not in ('sprig', 'sprig-strong', 'mark', *FILL_KINDS) and (actual is None or abs(actual-expected)>2):
            errors.append(f'page {item.page+1}: {item.kind} is off anchor')
        if item.kind == 'sprig':
            errors.extend(f'page {item.page+1}: {failure}'
                          for failure in sprig_page_rules(page, base, item, sprigs, diagrams.get(item.page, [])))
        if item.kind == 'cover':
            rules = [d['rect'] for d in base.get_drawings()
                     if d['rect'].width > 100 and d['rect'].height < 2]
            if not any(abs(line.y0-r.y1) < 2 and line.x0 < middle < line.x1 for line in rules):
                errors.append(f'page {item.page+1}: cover is off ground rule')
        if item.kind == 'mark':
            spans = [span for block in base.get_text('dict')['blocks']
                     for line in block.get('lines', []) for span in line['spans']]
            if abs(r.x0-50) > 2 or not any(abs(span['origin'][1]-r.y1) < 2 and 70 <= span['origin'][0] <= 74 for span in spans):
                errors.append(f'page {item.page+1}: mark is off anchor')
        if item.kind == 'plate' and middle > 400 and abs(r.y1-712.8)>2:
            errors.append(f'page {item.page+1}: {item.kind} is off foot anchor')
        if item.kind == 'tailpiece' or (item.kind == 'plate' and middle <= 400):
            prefix = 'nctailanchor' if item.kind == 'tailpiece' else 'ncplateanchor-'
            candidates = [dest for name,dest in anchors.items()
                          if (name == prefix if item.kind == 'tailpiece' else name.startswith(prefix))
                          and dest['page'] == item.page]
            if len(candidates) != 1 or abs((page.cropbox.height - candidates[0]['to'][1]) - r.y1) > 2:
                errors.append(f'page {item.page+1}: {item.kind} is off vertical anchor')
        if component.x0<18 or component.y0<18 or component.x1>page.rect.width-18 or component.y1>page.rect.height-18:
            errors.append(f'page {item.page+1}: {item.kind} enters edge band')
        near = component + (-12,-12,12,12)
        for word in base.get_text('words'):
            if word not in caption_words and near.intersects(pymupdf.Rect(word[:4])):
                errors.append(f'page {item.page+1}: {item.kind} is within 12 pt of text {word[4]!r}')
                break
        for link in base.get_links():
            if near.intersects(link['from']):
                errors.append(f'page {item.page+1}: {item.kind} is within 12 pt of a link')
                break
        for drawing in base.get_drawings():
            rect = drawing['rect'] + (-.1,-.1,.1,.1)
            ground = rect.height < 2 and abs(rect.y1-r.y1) < 2 and rect.x0 < r.x1 and rect.x1 > r.x0
            if not ground and near.intersects(rect):
                errors.append(f'page {item.page+1}: {item.kind} is within 12 pt of another drawing')
                break
        item.failures.extend(errors[start:])
    fills = [item for item in art if item.kind in FILL_KINDS]
    if fills:
        dests = dests_by_page(b.resolve_names(), len(b))
        parts = part_plants(b, dests)
        record = art_record()
        on_page = {item.page: item for item in sprigs}
        tails = {item.page: item for item in fills if item.kind == 'vine-tailpiece'}
        for item in fills:
            index, start = item.page, len(errors)
            sprig = on_page.get(index)
            heading = sprig_heading(anchors, a[index], sprig) if sprig else None
            klass = page_class(b[index], index + 1, len(b), dests[index], diagrams.get(index, []))
            errors.extend(f'page {index+1}: {failure}' for failure in fill_failures(
                item, b[index], klass, parts[index], sprig, heading, tails.get(index - 1),
                diagrams.get(index, []), record, engine))
            item.failures.extend(errors[start:])
        for index in sorted({item.page for item in fills}):
            leaf = [item for item in art if item.page == index and item.kind in ('sprig', 'sprig-strong', *FILL_KINDS)]
            on = [item for item in leaf if item.kind in FILL_KINDS]
            if len(on) > 1:  # T-10 and V-9: one fill on a page
                errors.append(f'page {index+1}: page has two fills')
                on[-1].failures.append(errors[-1])
            if len(leaf) > 2:  # a passage page has two Leaf items at most: one sprig and one fill
                errors.append(f'page {index+1}: page has more than two Leaf items')
    for index, (item, component) in enumerate(components):
        for other, other_component in components[index+1:]:
            if item.page == other.page and (component + (-12,-12,12,12)).intersects(other_component):
                errors.append(f'page {item.page+1}: {item.kind} is within 12 pt of {other.kind}')
                # Priority (plan-merged 8.7): the Part plate stays and the sprig goes. A fill goes first.
                filled = [x for x in (item, other) if x.kind in FILL_KINDS]
                loser = filled[0] if filled else other if other.kind == 'sprig' else item
                loser.failures.append(errors[-1])
    return art,errors


def sprig_heading(names, page, item):
    """Return the heading id of a sprig from its ncsprig- destination, or None."""
    height = page.cropbox.height
    candidates = [(abs((height - dest['to'][1]) - item.rect.y1), name[len('ncsprig-'):])
                  for name, dest in names.items()
                  if name.startswith('ncsprig-') and dest['page'] == item.page]
    candidates = [entry for entry in candidates if entry[0] <= 2]
    return min(candidates)[1] if candidates else None


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('full', type=Path, nargs='?')
    parser.add_argument('plain', type=Path, nargs='?')
    parser.add_argument('--source', type=Path, help='write failing Part plate and section sprig ids beside this source')
    parser.add_argument('--engine', choices=('tectonic', 'xelatex', 'lualatex'), default='tectonic',
                        help='the engine of the build. Only Tectonic writes the lists and plans the fills')
    parser.add_argument('--print-fill', type=Path, metavar='RECORD',
                        help='print one line for each entry of a fill record, and stop')
    args=parser.parse_args()
    if args.print_fill:
        for line in fill_lines(json.loads(args.print_fill.read_text())):
            print(line)
        return False
    if not args.full or not args.plain:
        parser.error('the art build and the art-free build are necessary')
    art,errors=measure(args.full,args.plain,args.engine)
    for item in art:
        print(f'page {item.page+1}: {item.kind} {tuple(round(v,1) for v in item.rect)}')
    for error in errors:
        print(error)
    writes = args.source and args.engine == 'tectonic'
    if writes:
        doc = pymupdf.open(args.full)
        names = doc.resolve_names()
        removals = []
        for item in art:
            prefix = f'page {item.page+1}: '
            failures = [failure[len(prefix):] for failure in item.failures]
            if not failures:
                continue
            if item.kind == 'sprig':
                heading = sprig_heading(names, doc[item.page], item)
                if heading is None:
                    errors.append(f'page {item.page+1}: cannot identify section sprig')
                    continue
                removals.append({'id': heading, 'kind': 'sprig', 'rule': failures[0]})
                continue
            if item.kind != 'plate' or (item.rect.x0 + item.rect.x1) / 2 < 400:
                continue
            candidates = [name[len('ncart-'):] for name, dest in names.items()
                          if name.startswith('ncart-') and dest['page'] == item.page]
            if len(candidates) != 1:
                errors.append(f'page {item.page+1}: cannot identify Part plate')
                continue
            removals.append({'id': candidates[0], 'kind': 'plate', 'rule': failures[0].removeprefix('plate ')})
        if removals:
            output = Path(str(args.source) + '.art-removals.json')
            previous = json.loads(output.read_text()).get('removals', []) if output.exists() else []
            by_id = {(entry['kind'], entry['id']): entry for entry in previous}
            by_id.update({(entry['kind'], entry['id']): entry for entry in removals})
            output.write_text(json.dumps({'version': 1, 'removals': list(by_id.values())}, indent=2) + '\n')
            print(f'wrote removals: {output}')
            for entry in removals:
                print(f"Art removal: {entry['kind']} {entry['id']}: {entry['rule']}")
    stale = fill_errors(args, art, writes)
    for error in stale:
        print(error)
    errors += stale
    print(f'{len(art)} art items; {len(errors)} errors')
    return bool(errors)


def fill_errors(args, art, writes):
    """Return the errors of the fill record and of the painted fills. Write the record of a Tectonic build.

    The record is for a source with fill: on. A record that the source, the removal list or the page count
    has left behind is stale. So is a build whose painted fills differ from the plan. A build with no painted
    fill and no record is not an error: the fill is off (fill-by-rule 7.3).
    """
    errors = []
    painted = [item for item in art if item.kind in FILL_KINDS]
    fill_on = bool(args.source) and front_matter_value(args.source, 'fill') == 'on'
    target = Path(str(args.source) + '.art-fill.json') if args.source else None
    with pymupdf.open(args.full) as document:
        pages = len(document)
    if fill_on and target.exists():
        old, now = json.loads(target.read_text()), fill_record({'pages': pages, 'tailpieces': [], 'vines': [], 'not-placed': []}, args.source)
        for key, reason in (('source-sha1', 'the source changed'), ('removals-sha1', 'the removal list changed')):
            if old.get(key) != now[key]:
                errors.append(f'fill record is stale: {reason}')
        if old.get('pages') != pages:
            errors.append(f"fill record is stale: the build has {pages} pages, the record {old.get('pages')}")
    if args.engine != 'tectonic' or not (fill_on or painted):
        return errors
    names = pymupdf.open(args.full).resolve_names()
    document = pymupdf.open(args.full)
    kept = []
    for item in art:
        if item.kind == 'sprig' and not item.failures:
            heading = sprig_heading(names, document[item.page], item)
            if heading is None:
                errors.append(f'page {item.page+1}: cannot identify section sprig')
            else:
                kept.append((item.page, heading, item.rect.y1))
    plan = fill_plan(args.plain, kept)
    for line in ink_lines(plan):
        print(line)
    if painted:
        errors += compare_fills(art, plan)
    if fill_on and writes:
        record = fill_record(plan, args.source)
        if write_fill_record(record, target):
            print(f'wrote fill record: {target}')
            for line in fill_lines(record):
                print(line)
    return errors


if __name__ == '__main__':
    raise SystemExit(main())
