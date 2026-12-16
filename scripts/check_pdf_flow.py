#!/usr/bin/env python3
"""Compare what a Markdown source promises with what its PDF shows on each page.

The source list comes from Pandoc before any layout filter runs, so a filter cannot
hide its own omission. The finished PDF supplies all placement evidence. The script
checks that:

- every table row appears once, in source order, inside the body area;
- each page with table rows also shows the column labels above those rows;
- each heading has its first body lines, or its next block, on the same page;
- a heading and short introduction do not sit alone on a page before their figure;
- an ordered story list keeps its numbers in one gutter across pages;
- each internal link in the source opens the page that holds its target;
- no body page contains only running matter, and no text leaves the page.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import subprocess
import unicodedata

import pymupdf as pdf

ROOT = Path(__file__).resolve().parents[1]
SHORT_INTRO_CHARS = 460
# From \ncsetpapergeometry and nclandscapepage in pandoc/pdf-header.tex.
BOTTOM_MARGIN = {"portrait": 79.2, "landscape": 57.6}
BODY_TOLERANCE = 3.0
LABEL_REACH = 64.0
GUTTER_TOLERANCE = 0.5
# A justified word space stays below this. The gap before a margin note is wider.
COLUMN_GAP = 12.0
# The portrait live area starts at 72 bp. Its head band ends 12 bp above it.
# Landscape pages use a 57.6 bp top margin.
HEAD_BAND_BOTTOM = {"portrait": 60.0, "landscape": 45.6}
TEXT_FLAGS = pdf.TEXTFLAGS_WORDS & ~pdf.TEXT_MEDIABOX_CLIP


def normalized(text):
    """Keep letters and digits. Ignore case, wrapping, and typographic punctuation."""
    folded = unicodedata.normalize("NFKC", text).casefold()
    return "".join(ch for ch in folded if ch.isalnum())


def inline_text(value):
    if isinstance(value, dict):
        kind = value.get("t")
        if kind == "Str":
            return value["c"]
        if kind in ("Space", "SoftBreak", "LineBreak"):
            return " "
        if kind == "Code":
            return value["c"][1]
        if kind == "Math":
            return value["c"][1]
        if kind in ("Note", "RawInline", "RawBlock"):
            return ""
        return inline_text(value.get("c", []))
    if isinstance(value, list):
        return "".join(inline_text(item) for item in value)
    return ""


def cell_text(cell):
    return inline_text(cell[4]).strip()


def is_aside(inline):
    return (
        isinstance(inline, dict)
        and inline.get("t") == "Span"
        and "aside" in inline["c"][0][1]
    )


def visible_text(block):
    """Return the text of a block without a leading margin note."""
    content = block.get("c", [])
    if block["t"] in ("Para", "Plain"):
        content = [i for i in content if not is_aside(i)]
    return inline_text(content).strip()


def links_in(value, found):
    if isinstance(value, dict):
        if value.get("t") == "Link":
            target = value["c"][2][0]
            if target.startswith("#"):
                found.append((inline_text(value["c"][1]), target[1:]))
            return
        links_in(value.get("c", []), found)
    elif isinstance(value, list):
        for item in value:
            links_in(item, found)


@dataclass
class Word:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    norm: str
    font: str = ""
    size: float = 0.0


@dataclass
class Page:
    index: int
    label: str
    width: float
    height: float
    landscape: bool
    words: list = field(default_factory=list)
    lines: list = field(default_factory=list)
    links: list = field(default_factory=list)
    marks: list = field(default_factory=list)
    chapter_footer: set = field(default_factory=set)

    @property
    def body_limit(self):
        side = "landscape" if self.landscape else "portrait"
        return self.height - BOTTOM_MARGIN[side]

    @property
    def number(self):
        return self.index + 1


def read_pages(path):
    pages = []
    with pdf.open(path) as doc:
        names = doc.resolve_names()
        chapter_titles = set()
        for depth, title, _ in doc.get_toc():
            if depth == 1:
                norm = normalized(title)
                chapter_titles.add(norm)
                chapter_titles.add(norm.lstrip("0123456789"))
        for index, page in enumerate(doc):
            shown = page.rect
            item = Page(
                index,
                page.get_label() or str(index + 1),
                shown.width,
                shown.height,
                page.rotation in (90, 270),
            )
            matrix = page.rotation_matrix
            styles = []
            for block in page.get_text("dict", flags=TEXT_FLAGS)["blocks"]:
                for line in block.get("lines", []):
                    for span in line["spans"]:
                        if "contents" in normalized(span["text"]):
                            styles.append((pdf.Rect(span["bbox"]), span["font"], span["size"]))
            for raw in page.get_text("words", flags=TEXT_FLAGS):
                source_box = pdf.Rect(raw[:4])
                box = source_box * matrix
                norm = normalized(raw[4])
                if norm:
                    font, size = "", 0.0
                    if norm == "contents":
                        for span_box, span_font, span_size in styles:
                            if span_box.intersects(source_box):
                                font, size = span_font, span_size
                                break
                    item.words.append(
                        Word(box.x0, box.y0, box.x1, box.y1, raw[4], norm, font, size)
                    )
            item.words.sort(key=lambda w: ((w.y0 + w.y1) / 2, w.x0))
            item.lines = visual_lines(item.words)
            for link in page.get_links():
                box = pdf.Rect(link["from"]) * matrix
                target = link.get("page")
                name = link.get("nameddest")
                if target is None and name in names:
                    target = names[name]["page"]
                item.links.append((box, target, name, link.get("uri")))
            # The reader footer combines a chapter title, the return link, and a folio.
            # All three must match before any words can be removed from the body check.
            for box, target, name, _ in item.links:
                if name != "nccontents" or target != 0 or box.y0 <= item.body_limit:
                    continue
                row = sorted((w for w in item.words if abs((w.y0 + w.y1) / 2
                             - (box.y0 + box.y1) / 2) < 3), key=lambda w: w.x0)
                title = "".join(w.norm for w in row if w.x1 <= box.x0 + 1).lstrip("0123456789")
                if title in chapter_titles and row and row[-1].norm == item.label:
                    item.chapter_footer.update(id(w) for w in row)
            for drawing in page.get_drawings():
                item.marks.append(pdf.Rect(drawing["rect"]) * matrix)
            for info in page.get_images(full=True):
                item.marks.extend(
                    pdf.Rect(r) * matrix for r in page.get_image_rects(info[0])
                )
            pages.append(item)
    return pages


def visual_lines(words):
    lines = []
    for word in words:
        middle = (word.y0 + word.y1) / 2
        if lines:
            top, bottom = lines[-1]["top"], lines[-1]["bottom"]
            if top <= middle <= bottom:
                lines[-1]["words"].append(word)
                lines[-1]["top"] = min(top, word.y0)
                lines[-1]["bottom"] = max(bottom, word.y1)
                continue
        lines.append({"top": word.y0, "bottom": word.y1, "words": [word]})
    for line in lines:
        line["words"].sort(key=lambda w: w.x0)
        line["norm"] = "".join(w.norm for w in line["words"])
    return lines


def read_source(path):
    defaults = (ROOT / "defaults/next-chapter.yaml").read_text()
    reader = re.search(r"(?m)^from:\s*(\S+)", defaults).group(1)
    document = json.loads(
        subprocess.check_output(["pandoc", "-f", reader, "-t", "json", str(path)])
    )
    blocks = []

    def walk(items):
        for block in items:
            kind = block["t"]
            if kind == "Div":
                attrs = block["c"][0]
                if "story-sequence" in attrs[1]:
                    blocks.append(block)
                    continue
                if "pagebreak" in attrs[1]:
                    blocks.append(block)
                    continue
                walk(block["c"][1])
            else:
                blocks.append(block)

    walk(document["blocks"])
    meta = document.get("meta", {})
    footer = inline_text(meta.get("footer", meta.get("title", {})).get("c", []))
    return blocks, normalized(footer), document


def table_parts(block):
    attr, _caption, _spec, head, bodies, foot = block["c"]
    labels = [cell_text(c) for row in head[1] for c in row[1]]
    rows = []
    spans = []
    for row in [r for body in bodies for r in body[2] + body[3]] + foot[1]:
        rows.append([cell_text(c) for c in row[1]])
        spans.append(max((c[2] for c in row[1]), default=1))
    return attr[0], attr[2], labels, rows, spans


class Reader:
    """Walk the source and the pages together. Both are in reading order."""

    def __init__(self, pages, footer):
        self.pages = pages
        self.footer = footer
        self.issues = []
        self.anchors = {}
        # The visual lines that a table row has taken as its first line.
        self.matched = set()
        self.page = self.first_body_page()
        self.y = -1.0

    def first_body_page(self):
        for page in self.pages:
            if page.label == "1":
                return page.index
        return 1 if len(self.pages) > 1 else 0

    def is_footer(self, page, word):
        if word.y1 <= page.body_limit + BODY_TOLERANCE:
            return False
        if id(word) in page.chapter_footer:
            return True
        if word.norm == "contents":
            center = pdf.Point((word.x0 + word.x1) / 2, (word.y0 + word.y1) / 2)
            linked = any(name == "nccontents" and target is not None and center in box
                         for box, target, name, _uri in page.links)
            ledger_style = "LibertinusSans" in word.font and abs(word.size - 8.5) < 0.15
            if not (linked or ledger_style):
                return False
            row = [w for w in page.words if abs(w.y1 - word.y1) < 3]
            before = sorted((w for w in row if w is not word and w.x1 <= word.x0 + 1),
                            key=lambda w: w.x0)
            has_title = (bool(before) and 0 <= word.x0 - before[-1].x1 < 10
                         and "".join(w.norm for w in before).endswith(self.footer))
            has_number = any(
                (w.norm.isdigit() or w.norm in {"i", "ii", "iii", "iv", "v", "vi"})
                and w.x0 > word.x1 for w in row if w is not word
            )
            if has_title and has_number:
                return True
        return word.norm in self.footer or word.norm.isdigit()

    def body_lines(self, page):
        return [
            line
            for line in page.lines
            if not all(self.is_footer(page, w) for w in line["words"])
        ]

    def scan(self, limit_pages=None):
        """Yield visual lines from the current position forward."""
        last = len(self.pages)
        if limit_pages is not None:
            last = min(last, self.page + limit_pages + 1)
        for index in range(self.page, last):
            page = self.pages[index]
            for number, line in enumerate(self.body_lines(page)):
                if index == self.page and line["top"] < self.y - 0.5:
                    continue
                yield page, number, line

    def find_heading(self, text):
        want = normalized(text)
        for page, number, line in self.scan():
            lines = self.body_lines(page)
            side = "landscape" if page.landscape else "portrait"
            if line["bottom"] <= HEAD_BAND_BOTTOM[side]:
                continue
            for span in (1, 2, 3):
                part = lines[number : number + span]
                got = "".join(item["norm"] for item in part)
                if re.fullmatch(r"\d*" + re.escape(want), got):
                    return page, part
        return None, None

    def advance(self, page, y):
        self.page, self.y = page.index, y

    def check_heading(self, block, following, order):
        level, attr, inlines = block["c"]
        text = inline_text(inlines).strip()
        page, part = self.find_heading(text)
        if page is None:
            self.issues.append(f"heading not found in order: {text}")
            return None
        bottom = part[-1]["bottom"]
        self.anchors[attr[0]] = page.index
        self.advance(page, bottom + 0.1)
        if following is None:
            return {"text": text, "level": level, "page": page.number}
        below = [
            line for line in self.body_lines(page) if line["top"] > bottom - 0.5
        ]
        above = [
            line for line in self.body_lines(page)
            if HEAD_BAND_BOTTOM["landscape" if page.landscape else "portrait"] < line["bottom"] < part[0]["top"] + 0.5
        ]
        chars = len(visible_text(following)) if following["t"] in ("Para", "Plain") else 0
        need = 2 if following["t"] in ("Para", "Plain") and chars >= 100 else 1
        if following["t"] == "Div" and "pagebreak" in following["c"][0][1]:
            need = 0
        record = {
            "text": text,
            "level": level,
            "page": page.number,
            "lines_below": len(below),
            "position": round(bottom / page.height, 3),
            "first_on_page": not above,
        }
        if len(below) < need:
            self.issues.append(
                f"heading on page {page.number} has {len(below)} body lines after it "
                f"(needs {need}): {text}"
            )
        order.append(record)
        return record

    def match_cell(self, lines, number, word_index, key):
        """Read a cell from one start word, across wrapped lines in its own column."""
        start = lines[number]["words"][word_index]
        built = ""
        for offset in range(number, min(number + 80, len(lines))):
            words = lines[offset]["words"]
            if offset == number:
                row = words[word_index:]
            else:
                row = [w for w in words if w.x0 >= start.x0 - 1.0]
            progressed = False
            for word in row:
                if key.startswith(built + word.norm):
                    built += word.norm
                    progressed = True
                    if built == key:
                        return True
                else:
                    break
            if not progressed:
                return False
        return False

    def find_row(self, key, reach):
        """Find a row where its first cell begins a visual line."""
        for page, number, line in self.scan(reach):
            # One visual line is the first line of one row. Two rows can share the start of
            # their key, and the words of the second column then read as a continuation
            # of the first cell, so a row would match the line of the row above it.
            if id(line) in self.matched:
                continue
            lines = self.body_lines(page)
            first = line["words"][0]
            if key.startswith(first.norm) and self.match_cell(lines, number, 0, key):
                return page, line
        return None, None

    def locate_labels(self, labels):
        wanted = [normalized(label.split()[0]) for label in labels if label.split()]
        if not wanted:
            return None
        for page, _number, line in self.scan(4):
            cursor = 0
            found = True
            for word in wanted:
                cursor = line["norm"].find(word, cursor)
                if cursor < 0:
                    found = False
                    break
                cursor += len(word)
            if found:
                return page, line
        return None

    def check_table(self, block, order):
        identifier, attrs, labels, rows, spans = table_parts(block)
        name = identifier or (labels[0] if labels else "(unnamed table)")
        start = self.locate_labels(labels)
        if start:
            self.advance(start[0], start[1]["bottom"] + 0.1)
        found = []
        missing = []
        for index, row in enumerate(rows):
            first = next((c for c in row if normalized(c)), "")
            key = normalized(first)
            if not key:
                continue
            page, line = self.find_row(key, 3)
            if page is None:
                missing.append(index + 1)
                self.issues.append(f"{name}: row {index + 1} missing or out of order: {first[:40]}")
                continue
            found.append({"index": index, "page": page, "top": line["top"],
                          "bottom": line["bottom"], "key": key})
            self.matched.add(id(line))
            # The next row may start above the bottom of this line. A merged first cell
            # prints between the rows that it spans, so only the line itself is excluded.
            self.advance(page, line["top"] + 0.1)
        self.check_rows(name, rows, labels, found, spans)
        if identifier and found:
            self.anchors[identifier] = found[0]["page"].index
        pages = sorted({item["page"].number for item in found})
        record = {
            "table": name,
            "layout": attrs_value(attrs, "layout"),
            "rows": len(rows),
            "rows_found": len(found),
            "pages": pages,
            "continuation_pages": pages[1:],
        }
        order.append(record)
        if found:
            last = found[-1]
            self.advance(last["page"], last["bottom"])
        return record

    def check_rows(self, name, rows, labels, found, spans):
        for position, item in enumerate(found):
            page = item["page"]
            # A merged cell prints between the rows that it spans.
            reach = spans[item["index"]]
            at = position + reach
            next_item = found[at] if at < len(found) else None
            if next_item and next_item["page"] is page:
                bottom = next_item["top"] - 0.1
            else:
                bottom = page.height + 4000
            span = [
                w
                for w in page.words
                # A merged first cell sits between the rows that it spans.
                if item["top"] - 0.5 - 12.0 * (reach - 1) <= (w.y0 + w.y1) / 2 <= bottom
                and not self.is_footer(page, w)
            ]
            want = Counter(normalized(" ".join(rows[item["index"]])))
            have = Counter("".join(w.norm for w in span))
            lost = want - have
            if lost:
                self.issues.append(
                    f"{name}: row {item['index'] + 1} on page {page.number} lacks "
                    f"{sum(lost.values())} characters from its source cells"
                )
            last_row = next_item is None or next_item["page"] is not page
            if last_row:
                # The body limit applies to words in this row only.
                need = Counter(want)
                own = []
                for word in sorted(span, key=lambda w: (w.y0, w.x0)):
                    chars = Counter(word.norm)
                    if not chars - need:
                        need -= chars
                        own.append(word)
                span = own
            over = [w for w in span if w.y1 > page.body_limit + BODY_TOLERANCE]
            if over:
                self.issues.append(
                    f"{name}: row {item['index'] + 1} on page {page.number} ends at "
                    f"{max(w.y1 for w in over):.1f} pt, below the body limit "
                    f"{page.body_limit:.1f} pt"
                )
        repeated = self.repeated_keys(found, rows)
        for key in repeated:
            self.issues.append(f"{name}: a row key appears more than once: {key}")
        wanted = Counter(normalized(" ".join(labels)))
        if not wanted:
            return
        tops = {}
        for item in found:
            tops.setdefault(item["page"].index, item)
        for item in tops.values():
            page = item["page"]
            above = [
                w
                for w in page.words
                if item["top"] - LABEL_REACH <= (w.y0 + w.y1) / 2 < item["top"] - 0.5
            ]
            lost = wanted - Counter("".join(w.norm for w in above))
            if lost:
                self.issues.append(
                    f"{name}: page {page.number} has rows without column labels"
                )
            # The labels print once above the first row on each page.
            # A label can wrap, so use the first label and the first word of the next.
            start = normalized(labels[0]) + (
                normalized(labels[1].split()[0]) if len(labels) > 1 and labels[1].split() else ""
            )
            # Only the labels above this first row count. An earlier table on the page
            # prints its own labels higher up, outside the reach of these labels.
            copies = [
                line
                for line in page.lines
                if line["bottom"] <= item["top"] + 0.5
                and line["top"] >= item["top"] - LABEL_REACH
                and start and line["norm"].startswith(start)
            ]
            if len(copies) > 1:
                self.issues.append(
                    f"{name}: page {page.number} prints its column labels {len(copies)} times"
                )

    def repeated_keys(self, found, rows):
        if not found:
            return []
        expected = Counter(item["key"] for item in found)
        first, last = found[0], found[-1]
        seen = Counter()
        for index in range(first["page"].index, last["page"].index + 1):
            page = self.pages[index]
            for line in self.body_lines(page):
                if index == first["page"].index and line["top"] < first["top"] - 0.5:
                    continue
                if index == last["page"].index and line["top"] > last["top"] + 0.5:
                    continue
                word = line["words"][0].norm
                if word in expected:
                    seen[word] += 1
        return sorted(k for k, v in seen.items() if v > expected[k])

    def check_figure(self, block, lead, order):
        attr, caption, _content = block["c"]
        text = inline_text(caption[1]).strip()
        wanted = normalized(text)[:48]
        where = None
        for page, _number, line in self.scan(4):
            if wanted[:24] and line["norm"].startswith(wanted[:24]):
                where = page
                self.advance(page, line["bottom"] + 0.1)
                break
        record = {"figure": attr[0], "page": where.number if where else None}
        if lead is not None:
            record["lead_page"] = lead["page"]
        if where is None:
            self.issues.append(f"figure caption not found in order: {attr[0] or text[:40]}")
        else:
            if attr[0]:
                self.anchors[attr[0]] = where.index
            # A heading and introduction may end a full page. They may not sit alone.
            if (
                lead is not None
                and lead["page"] != where.number
                and lead.get("first_on_page")
            ):
                self.issues.append(
                    f"heading and short introduction sit alone on page {lead['page']}; "
                    f"figure {attr[0] or text[:30]} is on page {where.number}"
                )
        order.append(record)

    def check_story(self, block, order):
        items = next(b for b in block["c"][1] if b["t"] == "OrderedList")["c"][1]
        rows = []
        start_number = next(
            b for b in block["c"][1] if b["t"] == "OrderedList"
        )["c"][0][0]
        for offset, item in enumerate(items):
            para = item[0]
            strong = next(
                (i for i in para["c"] if i.get("t") == "Strong"), None
            )
            if strong is None:
                self.issues.append(f"story item {offset + 1} has no bold lead-in")
                continue
            lead = normalized(inline_text(strong))
            number = str(start_number + offset)
            located = None
            for page, _n, line in self.scan(4):
                words = line["words"]
                if len(words) > 1 and words[0].norm == number:
                    rest = "".join(w.norm for w in words[1:])
                    if rest.startswith(lead) or lead.startswith(rest):
                        located = (page, line, words[0], words[1])
                        break
            if located is None:
                self.issues.append(f"story item {number} not found in order")
                continue
            page, line, label, first = located
            # The first line of a long point reaches the right edge of its column.
            # A margin note starts after a wider gap. The tagged profile has no
            # margin column, so its lines are wider than 340 pt.
            right = first.x1
            for before, after in zip(line["words"], line["words"][1:]):
                if after.x0 < first.x0:
                    continue
                if after.x0 - before.x1 > COLUMN_GAP:
                    break
                right = after.x1
            rows.append(
                {
                    "number": int(number),
                    "page": page.number,
                    "page_index": page.index,
                    "top": line["top"],
                    "number_right": round(label.x1, 2),
                    "text_left": round(first.x0, 2),
                    "column_right": max(first.x0 + 340, right + 2),
                    "source": normalized(inline_text(item)),
                }
            )
            self.advance(page, line["top"] + 0.1)
        for field_name in ("number_right", "text_left"):
            values = [row[field_name] for row in rows]
            if values and max(values) - min(values) > GUTTER_TOLERANCE:
                self.issues.append(f"story list {field_name} varies: {sorted(set(values))}")
        for position, row in enumerate(rows):
            next_row = rows[position + 1] if position + 1 < len(rows) else None
            text = ""
            lefts = []
            end_index = next_row["page_index"] if next_row else row["page_index"]
            for index in range(row["page_index"], end_index + 1):
                page = self.pages[index]
                for line in self.body_lines(page):
                    if index == row["page_index"] and line["top"] < row["top"] - 0.5:
                        continue
                    if next_row and index == next_row["page_index"] and line["top"] >= next_row["top"] - 0.5:
                        continue
                    words = [w for w in line["words"] if w.x0 < row["column_right"]]
                    text += "".join(w.norm for w in words)
                    if words and index != row["page_index"] or (
                        words and line["top"] > row["top"] + 0.5
                    ):
                        lefts.append(words[0].x0)
            lost = Counter(row["source"]) - Counter(text)
            if lost:
                self.issues.append(
                    f"story item {row['number']} lacks {sum(lost.values())} source characters"
                )
            stray = [x for x in lefts if abs(x - row["text_left"]) > GUTTER_TOLERANCE]
            if stray and next_row:
                self.issues.append(
                    f"story item {row['number']} has continuation lines outside its column: "
                    f"{sorted({round(x, 1) for x in stray})[:3]}"
                )
            del row["source"]
        if rows:
            last = rows[-1]
            self.advance(self.pages[last["page_index"]], last["top"] + 0.1)
        order.append({"story": rows})

    def check_page_faults(self):
        """Check each page without reference to the source."""
        counted = 0
        for page in self.pages:
            for word in page.words:
                if word.x1 < 0 or word.x0 > page.width or word.y1 < 0 or word.y0 > page.height:
                    self.issues.append(
                        f"page {page.number}: text outside the paper: {word.text[:30]}"
                    )
                    break
            if page.index < self.first_body_page():
                continue
            counted += 1
            body = self.body_lines(page)
            top = page.height * 0.06
            marks = [
                box
                for box in page.marks
                if box.y1 < page.body_limit and box.y0 > top and box.width * box.height > 4
            ]
            if not body and not marks:
                self.issues.append(f"page {page.number}: contains only running matter")
            for line in body:
                words = [w for w in line["words"] if not self.is_footer(page, w)]
                worst = max((w.y1 for w in words), default=0)
                if worst > page.body_limit + BODY_TOLERANCE:
                    self.issues.append(
                        f"page {page.number}: text ends at {worst:.1f} pt, below the body "
                        f"limit {page.body_limit:.1f} pt: {words[0].text[:24]}"
                    )
                    break
        return counted

    def check_links(self, wanted):
        """Open each source link in the PDF. Compare its page with the target's page."""
        available = []
        for page in self.pages:
            for box, target, name, uri in page.links:
                if uri:
                    continue
                inside = "".join(
                    w.norm
                    for w in page.words
                    if pdf.Rect(w.x0, w.y0, w.x1, w.y1).intersects(box + (0, 2, 0, -2))
                )
                available.append(
                    {"page": page, "text": inside, "target": target, "name": name, "used": False}
                )
        checked = wrong = dangling = unresolved = 0
        for label, identifier in wanted:
            key = normalized(label)
            match = next(
                (
                    item
                    for item in available
                    if not item["used"]
                    and item["text"]
                    and (item["text"] == key or key.startswith(item["text"]))
                ),
                None,
            )
            if match is None:
                unresolved += 1
                self.issues.append(f"no link annotation carries the label: {label[:50]}")
                continue
            match["used"] = True
            checked += 1
            if match["target"] is None:
                dangling += 1
                self.issues.append(f"link has no destination: {label[:50]}")
                continue
            expected = self.anchors.get(identifier)
            if expected is not None and match["target"] != expected:
                wrong += 1
                self.issues.append(
                    f"link '{label[:40]}' on page {match['page'].number} opens page "
                    f"{match['target'] + 1}; its target {identifier} is on page {expected + 1}"
                )
        return {"source_links": len(wanted), "checked": checked, "wrong_page": wrong,
                "no_destination": dangling, "no_annotation": unresolved}


def attrs_value(attrs, key):
    return next((v for k, v in attrs if k == key), None)


def check(source, output):
    blocks, footer, document = read_source(source)
    pages = read_pages(output)
    reader = Reader(pages, footer)
    headings, tables, figures, stories = [], [], [], []
    wanted_links = []
    links_in(document["blocks"], wanted_links)
    last_heading = None
    intro_since_heading = 0
    for position, block in enumerate(blocks):
        kind = block["t"]
        following = blocks[position + 1] if position + 1 < len(blocks) else None
        if kind == "Header":
            last_heading = reader.check_heading(block, following, headings)
            intro_since_heading = 0
        elif kind == "Table":
            reader.check_table(block, tables)
            last_heading = None
        elif kind == "Figure":
            lead = last_heading if intro_since_heading else None
            reader.check_figure(block, lead, figures)
            last_heading = None
        elif kind == "Div" and "story-sequence" in block["c"][0][1]:
            reader.check_story(block, stories)
            last_heading = None
        elif kind in ("Para", "Plain") and last_heading is not None:
            short = len(visible_text(block)) <= SHORT_INTRO_CHARS
            if intro_since_heading or not short:
                last_heading = None
            intro_since_heading += 1
        elif kind not in ("RawBlock", "HorizontalRule"):
            last_heading = None
    body_pages = reader.check_page_faults()
    links = reader.check_links(wanted_links)
    size = pages[0] if pages else None
    return {
        "source": str(source),
        "pdf": str(output),
        "pages": len(pages),
        "body_pages": body_pages,
        "first_page_size_pt": [round(size.width, 2), round(size.height, 2)] if size else None,
        "headings": headings,
        "tables": tables,
        "figures": figures,
        "stories": stories,
        "links": links,
        "issues": reader.issues,
        "passed": not reader.issues,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    report = check(args.source, args.pdf)
    if args.json:
        args.json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    for issue in report["issues"]:
        print(issue)
    print(
        f"{args.pdf.name}: {report['pages']} pages, {len(report['headings'])} headings, "
        f"{sum(t['rows_found'] for t in report['tables'])}/"
        f"{sum(t['rows'] for t in report['tables'])} rows, "
        f"{report['links']['checked']}/{report['links']['source_links']} links, "
        f"{len(report['issues'])} issues."
    )
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
