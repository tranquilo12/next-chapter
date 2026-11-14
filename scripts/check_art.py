#!/usr/bin/env python3
"""Measure authored art in a full PDF against its art-free counterpart."""
import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path
import pymupdf
from PIL import Image
from pypdf import PdfReader
from pypdf.generic import ContentStream
from check_tagged_art import is_art

# Frame lines of the ledger-leaf look (tokens/layout, Letter, pt).
TEXT_END, MARGIN_START = 435.6, 457.2
LIVE_START, LIVE_END = 72.0, 712.8


@dataclass
class Item:
    page: int
    kind: str
    rect: pymupdf.Rect
    failures: list = field(default_factory=list)


def horizontal(drawing):
    """Return the box of a thin horizontal stroke or fill, or None."""
    rect = drawing['rect']
    return rect if rect.height < 2 and rect.width > 0 else None


def touches(rect, y):
    """Is y within 2 pt of the line or bar in rect?"""
    return rect.y0 - 2 <= y <= rect.y1 + 2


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
    # Plan-merged D-d: no art on a full-measure table page. A table rule that
    # runs from the text column into the margin column marks one. Full-width
    # prose (a figure explanation) and ink inside a diagram form do not count.
    wide = [rect for rect in rules if rect.x0 < TEXT_END and rect.x1 > MARGIN_START
            and LIVE_START <= rect.y0 <= LIVE_END
            and not any(box.contains(rect) for box in diagrams)]
    if wide:
        failures.append('sprig is on a full-measure table page')
    # Plan-merged 7.2.12: when two section headings share a page, the first one gets the sprig.
    if any(other.page == item.page and other.rect.y1 < r.y1 for other in others):
        failures.append('sprig is not the first on its page')
    return failures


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


def items(path):
    result = []
    for index, rect, form in placements(path):
        if not is_art(form):
            continue
        x0,y0,x1,y1 = map(float, form.get_object()['/BBox'])
        width, height = x1-x0, y1-y0
        kind = ('cover' if height > 900 else 'plate' if height == 288 else 'tailpiece' if width == 216
                else 'mark' if width == 9 else 'sprig' if abs(height-36.8) < .1 else 'sprig-strong')
        result.append(Item(index,kind,rect))
    return result


def figures(path):
    """Return the boxes of the forms that are not authored art (diagrams), by page."""
    boxes = {}
    for index, rect, form in placements(path):
        if not is_art(form):
            boxes.setdefault(index, []).append(rect)
    return boxes


def ink_centre(page, rect):
    """Measure artwork ink without its thin ground rule."""
    clip = pymupdf.Rect(rect.x0, rect.y0, rect.x1, rect.y1 - 3)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(4, 4), clip=clip,
                          colorspace=pymupdf.csRGB, alpha=False)
    bitmap = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    bounds = bitmap.convert('L').point(lambda value: 255 if value < 235 else 0).getbbox()
    if not bounds:
        return None
    return clip.x0 + (bounds[0] + bounds[2]) / 8


def measure(full, plain):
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
        actual = ink_centre(page, r) if threshold else middle
        if threshold:
            expected = page.rect.width / 2
        if item.kind not in ('sprig', 'sprig-strong', 'mark') and (actual is None or abs(actual-expected)>2):
            errors.append(f'page {item.page+1}: {item.kind} is off anchor')
        if item.kind == 'sprig':
            errors.extend(f'page {item.page+1}: {failure}'
                          for failure in sprig_page_rules(page, base, item, sprigs,
                                                          [box + (-1,-1,1,1) for box in diagrams.get(item.page, [])]))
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
    for index, (item, component) in enumerate(components):
        for other, other_component in components[index+1:]:
            if item.page == other.page and (component + (-12,-12,12,12)).intersects(other_component):
                errors.append(f'page {item.page+1}: {item.kind} is within 12 pt of {other.kind}')
                # Priority (plan-merged 8.7): the Part plate stays and the sprig goes.
                loser = other if other.kind == 'sprig' else item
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
    parser.add_argument('full', type=Path)
    parser.add_argument('plain', type=Path)
    parser.add_argument('--source', type=Path, help='write failing Part plate and section sprig ids beside this source')
    args=parser.parse_args()
    art,errors=measure(args.full,args.plain)
    for item in art:
        print(f'page {item.page+1}: {item.kind} {tuple(round(v,1) for v in item.rect)}')
    for error in errors:
        print(error)
    if args.source:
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
    print(f'{len(art)} art items; {len(errors)} errors')
    return bool(errors)

if __name__ == '__main__':
    raise SystemExit(main())
