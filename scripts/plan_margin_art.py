#!/usr/bin/env python3
"""Plan and draw the reader-edition margin art for one document.

The reader edition sets text in a 358 pt column beside a 132 pt margin column.
Asides use only part of that column, so most pages leave tall empty gaps in it.
This script measures those gaps in a build made without margin art, draws one
botanical specimen to the exact size of each gap (scripts/make_reader_art.py),
and writes the record that the build reads:

    <source>.margin-art.json       version, source SHA-1, page count, one item per gap
    <stem>-margin-art/pNN-K-<plant>.pdf   the drawn specimens

The plant follows the document: a numbered section takes the plant of its Part
(`plant="pepper"` or `plant="saffron"` on the Part heading); unnumbered sections
(front matter, evidence register) rotate cardamom, pepper and saffron.

Workflow (the art moves no word, so a build with art has the same pages):

    NC_MARGIN_ART=off ./build-pdf.sh --profile digital doc.md /tmp/plain.pdf
    scripts/plan_margin_art.py doc.md --pdf /tmp/plain.pdf
    ./build-pdf.sh --profile digital doc.md doc.pdf
    scripts/plan_margin_art.py doc.md --check doc.pdf

Set `margin-art: on` in the front matter. A changed source makes the record
stale: the build paints no margin art and warns until the plan runs again.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_reader_art as R  # noqa: E402

VERSION = 1
TEXT_W, SEP, COLUMN = 358.0, 20.0, R.COLUMN   # reader layout (pandoc/reader-edition.tex)
TOP, FOOT = 72.0, 728.0          # usable column: below the top margin, above the footer
ABOVE, BELOW = 16.0, 12.0        # clearance under the item above a gap, over the item below it
MIN_H = 100.0                    # a smaller gap stays empty
ROTATION = ("cardamom", "pepper", "saffron")


NOTE_SHIFT = 7.1                 # measured: marginnote boxes (asides, sprigs, cover) start 7.1 pt past \marginparsep


def column_x(page_w):
    """Left edge of the margin column, where the asides and the sprigs start: the 510 pt
    measure is centred on the paper, and marginnote sets its boxes NOTE_SHIFT further right."""
    return (page_w - (TEXT_W + SEP + COLUMN)) / 2 + TEXT_W + SEP + NOTE_SHIFT


def sections(source):
    """Return [(number or None, title, plant)] for each level-2 heading, in order."""
    out, number, plant = [], 0, None
    for line in Path(source).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^##\s+(.+?)\s*(\{[^}]*\})?\s*$", line)
        if not m or line.startswith("###"):
            continue
        title, attrs = m.group(1).strip(), m.group(2) or ""
        p = re.search(r'plant="(\w+)"', attrs)
        if re.search(r'\bpart="', attrs):
            plant = p.group(1) if p else None
        if ".unnumbered" in attrs:
            out.append((None, title, None))
        else:
            number += 1
            out.append((number, title, plant))
    return out


def footer_text(page):
    """The running footer on the left of the foot line (empty on the opening page)."""
    words = [w for w in page.get_text("words") if w[1] > FOOT + 4 and w[0] < page.rect.width * .6]
    words.sort(key=lambda w: w[0])
    return " ".join(w[4] for w in words).replace("Contents", "").strip()


def occupied(page, x0):
    """Vertical intervals of the margin column that hold text, a drawing or a picture."""
    spans = []
    for b in page.get_text("blocks"):
        if b[3] < FOOT + 2 and b[2] > x0 - 4:
            spans.append((b[1], b[3]))
    for info in page.get_image_info():
        r = info["bbox"]
        if r[2] > x0 - 4 and r[1] < FOOT:
            spans.append((r[1], r[3]))
    for d in page.get_drawings():
        r = d["rect"]
        if r.x1 > x0 - 4 and r.y0 < FOOT and r.height < page.rect.height * .9 and r.width < page.rect.width * .9:
            spans.append((r.y0, r.y1))
    return sorted(spans)


def gaps(page, x0):
    """Empty stretches of the margin column, with clearance, at least MIN_H tall."""
    out, cur, first = [], TOP, True
    for y0, y1 in occupied(page, x0) + [(FOOT + BELOW, FOOT + BELOW)]:
        top = cur if first else cur + ABOVE
        bottom = y0 - BELOW
        if bottom - top >= MIN_H:
            out.append((top, bottom))
        if y1 > cur:
            cur, first = y1, False
    return out


def plan(source, pdf):
    import fitz
    doc = fitz.open(pdf)
    secs = sections(source)
    by_number = {n: plant for n, _, plant in secs if n}
    titles = {t for n, t, _ in secs if n is None}
    stem = Path(source).stem
    items, rotation = [], 0
    for index, page in enumerate(doc):
        number = index + 1
        foot = footer_text(page)
        if number == 1 or not foot:
            continue                       # the cover has its own plate
        m = re.match(r"^(\d+)\s", foot)
        if m:
            plant = by_number.get(int(m.group(1))) or "cardamom"
            unnumbered = False
        else:
            plant, unnumbered = None, any(foot.startswith(t) for t in titles)
        x0 = column_x(page.rect.width)
        page_plants: set[str] = set()
        for k, (top, bottom) in enumerate(gaps(page, x0), 1):
            h = round(bottom - top, 1)
            preferred = plant if (plant is not None and not unnumbered) else None
            # Never repeat the same plant twice on the same page; cardamom needs h >= 180 pt.
            candidates = []
            if preferred and preferred not in page_plants and (preferred != "cardamom" or h >= 180):
                candidates.append(preferred)
            for offset in range(len(ROTATION)):
                cand = ROTATION[(rotation + offset) % len(ROTATION)]
                if cand not in page_plants and cand not in candidates and (cand != "cardamom" or h >= 180):
                    candidates.append(cand)
            if not candidates:
                continue
            kind = candidates[0]
            if kind != preferred:
                rotation = (ROTATION.index(kind) + 1) % len(ROTATION)
            page_plants.add(kind)
            items.append({"page": number, "x": round(x0, 1), "y": round(top, 1), "w": COLUMN, "h": h,
                          "plant": kind, "seed": number * 7 + k, "file": f"{stem}-margin-art/p{number:02d}-{k}-{kind}.pdf"})
    return items, doc.page_count


def draw(source, items):
    folder = Path(source).parent / f"{Path(source).stem}-margin-art"
    folder.mkdir(exist_ok=True)
    for old in folder.glob("p*.pdf"):
        old.unlink()
    for it in items:
        art = R.margin_specimen(it["plant"], Path(it["file"]).stem, it["w"], it["h"], it["seed"])
        R.write_pdf(art, folder)


def write_record(source, items, pages):
    record = {"version": VERSION, "source-sha1": hashlib.sha1(Path(source).read_bytes()).hexdigest(),
              "pages": pages, "items": items}
    target = Path(str(source) + ".margin-art.json")
    target.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    return target


def check(source, pdf):
    """Return the errors of a build with margin art: a stale record, a changed page
    count, or a specimen box that touches text."""
    import fitz
    record = json.loads(Path(str(source) + ".margin-art.json").read_text(encoding="utf-8"))
    errors = []
    if record["source-sha1"] != hashlib.sha1(Path(source).read_bytes()).hexdigest():
        errors.append("margin-art record is stale: the source changed")
    doc = fitz.open(pdf)
    if doc.page_count != record["pages"]:
        errors.append(f"the build has {doc.page_count} pages, the record {record['pages']}")
    for it in record["items"]:
        if it["page"] > doc.page_count:
            continue
        page = doc[it["page"] - 1]
        box = fitz.Rect(it["x"], it["y"], it["x"] + it["w"], it["y"] + it["h"])
        for b in page.get_text("blocks"):
            if fitz.Rect(b[:4]).intersects(box + (1, 1, -1, -1)):
                errors.append(f"page {it['page']}: {it['file']} touches text {b[4][:40]!r}")
        if not (Path(source).parent / it["file"]).is_file():
            errors.append(f"missing specimen {it['file']}")
    return errors, record


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("source", type=Path)
    ap.add_argument("--pdf", type=Path, help="a build of the source made with NC_MARGIN_ART=off")
    ap.add_argument("--check", type=Path, metavar="PDF", help="test a build with margin art and exit")
    args = ap.parse_args()
    if args.check:
        errors, record = check(args.source, args.check)
        for e in errors:
            print(f"FAIL  {e}")
        print(f"margin art: {len(record['items'])} specimens, {len(errors)} error(s)")
        sys.exit(1 if errors else 0)
    if not args.pdf:
        ap.error("--pdf is required to plan")
    items, pages = plan(args.source, args.pdf)
    draw(args.source, items)
    target = write_record(args.source, items, pages)
    for it in items:
        print(f"page {it['page']:2d}: {it['plant']:8s} {it['w']:g} x {it['h']:g} pt at y {it['y']:g}")
    print(f"{len(items)} specimens on {len({i['page'] for i in items})} pages -> {target}")


if __name__ == "__main__":
    main()
