#!/usr/bin/env python3
"""Audit figure semantics, painted text, orthogonal routes, PDF pairs, and report scale."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
from base64 import b64decode
from io import BytesIO
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
from itertools import groupby
from copy import deepcopy
import unicodedata
from xml.etree import ElementTree as ET

import pymupdf as pdf
from pypdf import PdfReader
from PIL import Image, ImageFont

import palette


ROOT = Path(__file__).resolve().parents[1]
SVG = "{http://www.w3.org/2000/svg}"
EPS = 0.18
MINIMUM_STEP = 12.0  # A shorter sideways step reads as a misaligned port.
NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
DIRECTIONS = {"east": (1, 0), "west": (-1, 0), "north": (0, -1), "south": (0, 1)}
# The connector role colors come from tokens/colors.json through scripts/palette.py.
COLORS = {role: palette.DIAGRAM["connector"][role]
          for role in ("primary", "evidence", "handoff", "workflow", "writeback")}
DASHES = {
    "primary": [],
    "evidence": [],
    "handoff": [3.5, 2.2],
    "workflow": [],
    "writeback": [6, 2, 1.1, 2],
}


def numbers(text):
    return [float(s) for s in re.findall(NUMBER, text)]


def normalized(text):
    """Ignore layout punctuation, letter case, wrapping and optional hyphens."""
    return "".join(ch.lower() for ch in text if ch.isalnum())


def source_text(text):
    folded = unicodedata.normalize("NFKC", text).casefold()
    folded = folded.translate(
        str.maketrans({"’": "'", "‘": "'", "–": "-", "—": "-", "‑": "-", "\u00ad": ""})
    )
    return "".join(folded.split())


@contextmanager
def illustrator(root):
    """Measure visible glyph masks from the actual fonts embedded in the SVG."""
    fonts = {}
    for style in root.iter(SVG + "style"):
        for family, weight, encoded in re.findall(
            r"@font-face\s*\{font-family:'([^']+)';font-weight:(\d+);src:url\(data:font/(?:otf|ttf);base64,([^)]+)\)",
            style.text or "",
        ):
            fonts[family, weight] = ImageFont.truetype(BytesIO(b64decode(encoded)), 768)

    def measure(element):
        size = float(element.get("font-size")) / 768
        x = float(element.get("x", 0))
        y = float(element.get("y", 0))
        family = element.get("font-family")
        weight = element.get("font-weight", "400")
        runs = []
        for part in list(element) or [element]:
            name = part.get("font-family", family)
            wanted_weight = part.get("font-weight", weight)
            font = fonts.get((name, wanted_weight))
            if font is None and name == "NextChapter Marks":
                font = fonts.get((name, "400"))
            value = "".join(part.itertext())
            if font is None:
                raise ValueError(f"no embedded font for SVG text: {value}")
            runs.append((font, value, font.getlength(value)))
        advance = sum(run[2] for run in runs)
        width = float(element.get("textLength", advance * size))
        sx = width / advance if advance else size
        if element.get("text-anchor") == "middle":
            x -= width / 2
        if element.get("text-anchor") == "end":
            x -= width
        painted = pdf.Rect()
        for font, value, run_advance in runs:
            mask, offset = font.getmask2(value, mode="L", anchor="ls")
            box = mask.getbbox()
            if box:
                left, top, right, bottom = box
                painted.include_rect(
                    pdf.Rect(
                        x + (left + offset[0]) * sx,
                        y + (top + offset[1]) * size,
                        x + (right + offset[0]) * sx,
                        y + (bottom + offset[1]) * size,
                    )
                )
            x += run_advance * sx
        return painted

    yield measure


def relaxed(rect, pad=EPS):
    return rect + (-pad, -pad, pad, pad)


def has_area(rect):
    return not rect.is_empty and rect.width > EPS and rect.height > EPS


def overlaps(a, b):
    return has_area(a & b)


def points(path):
    """Read an explicitly orthogonal SVG polyline, without assuming the geometry is valid."""
    if path.tag == SVG + "polyline":
        coords = numbers(path.get("points", ""))
    else:
        data = path.get("d", "")
        if re.search(r"[^ML\s,]", re.sub(NUMBER, "", data)):
            raise ValueError("edge path must use absolute M and L commands")
        coords = numbers(data)
    if len(coords) < 4 or len(coords) % 2:
        raise ValueError("incomplete edge path")
    return list(zip(coords[::2], coords[1::2]))


def crosses(segment, rect):
    (x0, y0), (x1, y1) = segment
    if abs(x1 - x0) <= EPS:
        return (
            rect.x0 + EPS < x0 < rect.x1 - EPS
            and min(y0, y1) < rect.y1 - EPS
            and max(y0, y1) > rect.y0 + EPS
        )
    if abs(y1 - y0) <= EPS:
        return (
            rect.y0 + EPS < y0 < rect.y1 - EPS
            and min(x0, x1) < rect.x1 - EPS
            and max(x0, x1) > rect.x0 + EPS
        )
    return False


def anchor(point, neighbor, side, bounds):
    dx, dy = DIRECTIONS[side]
    offset = (
        (point[0] - (bounds.x1 if dx > 0 else bounds.x0)) * dx
        if dx
        else (point[1] - (bounds.y1 if dy > 0 else bounds.y0)) * dy
    )
    along = (
        bounds.y0 + EPS < point[1] < bounds.y1 - EPS
        if dx
        else bounds.x0 + EPS < point[0] < bounds.x1 - EPS
    )
    away = dx * (neighbor[0] - point[0]) + dy * (neighbor[1] - point[1])
    return offset, along and away > EPS


def audit_nodes(root, spec, measure, issues):
    areas, titles, label_areas = {}, {}, {}
    for group in root.iter(SVG + "g"):
        key = group.get("data-node")
        if key is None:
            continue
        if key in areas:
            issues.append(f"duplicate node {key}")
        box = pdf.Rect(numbers(group.get("data-bounds", "")))
        title = pdf.Rect(numbers(group.get("data-title-bounds", "")))
        titles[key] = title
        areas[key] = box
        if not has_area(box) or not relaxed(box).contains(title):
            issues.append(f"{key}: title area outside the node")
        labels = list(group.iter(SVG + "text"))
        seen = []
        for text in labels:
            message = "".join(text.itertext()).strip()
            area = measure(text)
            seen.append((message, area))
            if not relaxed(box, 0.20).contains(area):
                issues.append(f"{key}: label ink outside the node bounds: {message}")
        expected = spec["nodes"].get(key)
        if expected:
            words = source_text(expected["title"] + " ".join(expected["body"]))
            actual = source_text(" ".join(v for v, _ in seen))
            if words != actual:
                issues.append(f"{key}: source title or body differs: {actual}")
            title_ink = pdf.Rect()
            all_ink = pdf.Rect()
            for element, (_, ink) in zip(labels, seen):
                all_ink.include_rect(ink)
                if element.get("font-weight") == "700":
                    title_ink.include_rect(ink)
            if max(abs(a - b) for a, b in zip(title_ink, title)) > 0.20:
                issues.append(
                    f"{key}: declared title differs from painted heading by more than 0.20 points"
                )
            if max(abs(a - b) for a, b in zip(all_ink, box)) > 0.20:
                issues.append(
                    f"{key}: declared group differs from painted label union by more than 0.20 points"
                )
            title_text = source_text(
                " ".join(v for v, r in seen if relaxed(title, 0.20).contains(r))
            )
            if source_text(expected["title"]) != title_text:
                issues.append(
                    f"{key}: title ink or text outside its declared title area"
                )
        label_areas[key] = seen
    if set(areas) != set(spec["nodes"]):
        issues.append(f"node IDs differ: {sorted(set(areas) ^ set(spec['nodes']))}")
    for i, (key, area) in enumerate(areas.items()):
        for other, other_area in list(areas.items())[i + 1 :]:
            if overlaps(area, other_area):
                issues.append(f"node bounds overlap: {key}, {other}")
    return areas, titles, label_areas


def audit_edges(root, spec, areas, titles, label_areas, issues):
    seen, routes = [], []
    offsets = []
    for edge in root.iter(SVG + "g"):
        tail = edge.get("data-from")
        if tail is None:
            continue
        head, kind = edge.get("data-to"), edge.get("data-kind")
        seen.append((tail, head, kind))
        key = f"{tail} -> {head}"
        if tail not in areas or head not in areas:
            issues.append(f"{key}: unknown endpoint")
            continue
        path = edge.find(SVG + "path")
        if path is None:
            issues.append(f"{key}: missing semantic path")
            continue
        if (
            path.get("stroke") != "none"
            or path.get("fill") != "none"
            or path.get("marker-end")
        ):
            issues.append(
                f"{key}: semantic path separately paints shared lines or arrowheads"
            )
        pts = points(path)
        if kind not in COLORS:
            issues.append(f"{key}: unknown edge kind {kind}")
            continue
        for p, q, side, node, offset in [
            (
                pts[0],
                pts[1],
                edge.get("data-start"),
                tail,
                float(edge.get("data-start-offset", 0)),
            ),
            (
                pts[-1],
                pts[-2],
                edge.get("data-end"),
                head,
                float(edge.get("data-end-offset", 0)),
            ),
        ]:
            if side not in DIRECTIONS:
                issues.append(f"{key}: missing cardinal side")
                continue
            reference = titles[node] if side in ("west", "east") else areas[node]
            gap, normal = anchor(p, q, side, reference)
            axis = (
                (titles[node].y0 + titles[node].y1) / 2
                if side in ("east", "west")
                else (titles[node].x0 + titles[node].x1) / 2
            )
            limit = (
                titles[node].height if side in ("east", "west") else titles[node].width
            ) / 2
            if not math.isfinite(offset) or abs(offset) > limit + EPS:
                issues.append(f"{key}: port offset falls outside its heading")
            aligned = (
                abs((p[1] if side in ("east", "west") else p[0]) - axis - offset) <= EPS
            )
            offsets.append(round(gap, 3))
            if not normal or not aligned or abs(gap - 3.5) > EPS:
                issues.append(
                    f"{key}: {side} endpoint off the heading axis or 3.5-point clearance ({gap:.2f})"
                )
        for first, last in zip(pts, pts[1:]):
            if abs(first[0] - last[0]) > EPS and abs(first[1] - last[1]) > EPS:
                issues.append(f"{key}: diagonal segment {first} to {last}")
            for other, rect in areas.items():
                if other not in (tail, head) and crosses((first, last), rect):
                    issues.append(f"{key}: segment enters {other}")
            for node in (tail, head):
                for label, ink in label_areas[node]:
                    if crosses((first, last), ink):
                        issues.append(f"{key}: segment crosses label {label}")
        routes.append((key, pts, kind, COLORS[kind]))
    expected = Counter(tuple(v) for v in spec["edges"])
    if Counter(seen) != expected:
        issues.append(
            f"edge set or kind differs: missing {list((expected - Counter(seen)).elements())}; extra {list((Counter(seen) - expected).elements())}"
        )
    return routes, offsets


def audit_steps(routes, issues):
    """Reject a stair: two parallel runs in one direction joined by a short sideways step.

    Each endpoint of a stair can pass its own port test. Only the route shape shows it.
    """
    for name, path, _, _ in routes:
        for a, b, c, d in zip(path, path[1:], path[2:], path[3:]):
            first = (b[0] - a[0], b[1] - a[1])
            last = (d[0] - c[0], d[1] - c[1])
            same = (
                first[0] * last[0] > 0
                and abs(first[1]) <= EPS
                and abs(last[1]) <= EPS
            ) or (
                first[1] * last[1] > 0
                and abs(first[0]) <= EPS
                and abs(last[0]) <= EPS
            )
            step = abs(c[0] - b[0]) + abs(c[1] - b[1])
            if same and step < MINIMUM_STEP:
                issues.append(
                    f"{name}: short step of {step:.2f} points between parallel runs"
                )


def miniatures(root, expected, measure, bounds, issues):
    labels = [
        ("".join(t.itertext()).strip(), measure(t)) for t in root.iter(SVG + "text")
    ]
    joined = normalized(" ".join(t for t, _ in labels))
    routes = []
    for node in expected["nodes"]:
        if normalized(node) not in joined:
            issues.append(f"miniature label missing: {node}")
    for name, rect in labels:
        if not relaxed(bounds).contains(rect):
            issues.append(f"miniature label falls outside figure: {name}")
    if any(
        overlaps(a, b) for i, (_, a) in enumerate(labels) for _, b in labels[i + 1 :]
    ):
        issues.append("miniature labels overlap")
    node_labels = {
        g.get("data-node"): "".join(t.itertext()).strip()
        for g in root.iter(SVG + "g")
        if g.get("data-node")
        for t in [g.find(SVG + "text")]
        if t is not None
    }
    found = []
    for group in root.iter(SVG + "g"):
        if group.get("data-from") is None:
            continue
        a = node_labels[group.get("data-from")]
        b = node_labels[group.get("data-to")]
        found.append([a, b])
        line = points(group.find(SVG + "path"))
        kind = group.get("data-kind")
        if kind != "primary":
            issues.append("miniature arrow style differs from its source")
        routes.append((f"{a} -> {b}", line, kind, COLORS[kind]))
        if any(
            abs(p[0] - q[0]) > EPS and abs(p[1] - q[1]) > EPS
            for p, q in zip(line, line[1:])
        ):
            issues.append(f"miniature {a} -> {b} has a diagonal segment")
        areas = {normalized(label): rect for label, rect in labels}
        if normalized(a) in areas and normalized(b) in areas:
            src, dst = areas[normalized(a)], areas[normalized(b)]
            sx, sy = (src.x0 + src.x1) / 2, (src.y0 + src.y1) / 2
            tx, ty = (dst.x0 + dst.x1) / 2, (dst.y0 + dst.y1) / 2
            if (line[-1][0] - line[0][0]) * (tx - sx) + (line[-1][1] - line[0][1]) * (
                ty - sy
            ) <= 0:
                issues.append(f"miniature arrow does not point from {a} toward {b}")
            if abs(line[0][0] - sx) > 0.24 or abs(line[-1][0] - tx) > 0.24:
                issues.append(f"miniature {a} -> {b} misses a heading's center")
    if found != expected["edges"]:
        issues.append("miniature arrows do not match the original directed sequence")
    return routes


def line_interval(first, last):
    if abs(first[1] - last[1]) <= 0.02:
        return ("h", round(first[1], 3)), tuple(sorted((first[0], last[0])))
    if abs(first[0] - last[0]) <= 0.02:
        return ("v", round(first[0], 3)), tuple(sorted((first[1], last[1])))
    raise ValueError(f"Diagonal connector: {first} to {last}")


def tip_geometry(path):
    before, tip = path[-2:]
    dx, dy = tip[0] - before[0], tip[1] - before[1]
    length = math.hypot(dx, dy)
    dx, dy = dx / length, dy / length
    base = (tip[0] - 4.5 * dx, tip[1] - 4.5 * dy)
    return (
        tip,
        (base[0] + 1.65 * dy, base[1] - 1.65 * dx),
        (base[0] - 1.65 * dy, base[1] + 1.65 * dx),
    )


def shape_key(kind, points):
    return (kind, tuple(sorted((round(x, 3), round(y, 3)) for x, y in points)))


def paint_check(root, routes, issues):
    # Partition each axis at every endpoint. Each elementary interval can own only
    # one paint style and exactly one visible stroke, however many routes share it.
    expected, visible = defaultdict(list), defaultdict(list)
    expected_tips = set()
    tip_styles = defaultdict(set)
    for name, path, kind, color in routes:
        for first, last in zip(path, path[1:]):
            axis, interval = line_interval(first, last)
            expected[axis].append((kind, *interval))
        triangle = tip_geometry(path)
        expected_tips.add(shape_key(kind, triangle))
        tip_styles[triangle[0]].add(kind)
    for endpoint, styles in tip_styles.items():
        if len(styles) > 1:
            issues.append(
                f"unlike edge kinds share terminal {endpoint}: {sorted(styles)}"
            )
    paint = [g for g in root.iter(SVG + "g") if g.get("data-connector-paint") == "true"]
    if len(paint) != 1:
        raise ValueError("the SVG needs exactly one visible connector-paint group")
    strokes, polygons = [], []
    seen_tips = Counter()
    for part in paint[0]:
        if part.get("data-line-kind"):
            kind = part.get("data-line-kind")
            vertices = points(part)
            if (
                len(vertices) != 2
                or kind not in COLORS
                or part.get("stroke", "").upper() != COLORS[kind]
                or numbers(part.get("stroke-dasharray", "")) != DASHES[kind]
            ):
                issues.append(
                    f"painted connector has incorrect stroke, geometry, or dash: {kind}"
                )
                continue
            first, last = vertices
            axis, interval = line_interval(first, last)
            visible[axis].append((kind, *interval))
            strokes.append((kind, first, last))
        elif part.get("data-arrow-kind"):
            kind = part.get("data-arrow-kind")
            coords = numbers(part.get("points", ""))
            vertices = list(zip(coords[::2], coords[1::2]))
            if (
                len(vertices) != 3
                or kind not in COLORS
                or part.get("fill", "").upper() != COLORS[kind]
            ):
                issues.append(f"incorrect painted arrow polygon: {kind}")
                continue
            seen_tips[shape_key(kind, vertices)] += 1
            polygons.append((kind, vertices))
        else:
            issues.append("unclassified element in visible connector paint")
    for axis in expected.keys() | visible.keys():
        required, painted = expected[axis], visible[axis]
        boundaries = sorted({v for _, a, b in required + painted for v in (a, b)})
        for start, end in zip(boundaries, boundaries[1:]):
            if end - start < 0.015:
                continue
            middle = (start + end) / 2
            want = {kind for kind, a, b in required if a < middle < b}
            placed = Counter(kind for kind, a, b in painted if a < middle < b)
            if len(want) > 1:
                issues.append(
                    f"different connector kinds overlap on {axis} in {start}..{end}: {sorted(want)}"
                )
            if placed != Counter(want):
                issues.append(
                    f"painted line coverage differs on {axis} in {start}..{end}: {placed}"
                )
    if Counter(expected_tips) != seen_tips:
        issues.append(
            "visible arrow tip count, direction, color, or endpoint differs from semantic routes"
        )
    return strokes, polygons


def near_shape(vertices, other):
    return len(vertices) == len(other) and all(
        any(math.dist(p, q) < 0.10 for q in other) for p in vertices
    )


def check_native_paint(
    page, scale_x, scale_y, svg_strokes, svg_arrows, issues, legend_count
):
    segments = []
    triangles = []
    for d in page.get_drawings():
        if d["type"] in ("f", "fs") and d["fill"]:
            vertices = {
                tuple((p.x / scale_x, p.y / scale_y))
                for item in d["items"]
                if item[0] == "l"
                for p in item[1:3]
            }
            if len(vertices) == 3:
                triangles.append((vertices, d["fill"]))
        if d["type"] not in ("s", "fs") or d["color"] is None:
            continue
        pattern = numbers(d["dashes"].split("]")[0])
        for item in d["items"]:
            if item[0] == "l":
                verts = [(p.x / scale_x, p.y / scale_y) for p in item[1:3]]
                segments.append((verts, d["color"], pattern))

    if len(segments) != len(svg_strokes) + legend_count:
        issues.append(
            "Native PDF contains extra or missing visible strokes outside the declared union and legend."
        )
    if len(triangles) != len(svg_arrows) + legend_count:
        issues.append(
            "Native PDF contains extra or missing arrow shapes outside the declared union and legend."
        )

    def ink_matches(kind, color):
        hexvalue = COLORS[kind]
        rgb = [int(hexvalue[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        return max(abs(a - b) for a, b in zip(rgb, color)) < 0.025

    for kind, a, b in svg_strokes:
        axis, (lo, hi) = line_interval(a, b)
        candidates = []
        for verts, col, dashes in segments:
            try:
                actual_axis, (lower, upper) = line_interval(*verts)
            except ValueError:
                continue
            if (
                axis[0] == actual_axis[0]
                and abs(axis[1] - actual_axis[1]) < 0.05
                and min(hi, upper) - max(lo, lower) > 0.04
            ):
                candidates.append((verts, col, dashes))
        # The visible union must produce one actual PDF paint operation. A count of
        # two is a defect even if one of those paints would satisfy a presence test.
        if len(candidates) != 1:
            issues.append(f"PDF paints {len(candidates)} segments at {kind} {a}->{b}")
            continue
        verts, color, dashes = candidates[0]
        if (
            not near_shape((a, b), verts)
            or not ink_matches(kind, color)
            or len(dashes) != len(DASHES[kind])
            or any(abs(v - w) > 0.05 for v, w in zip(dashes, DASHES[kind]))
        ):
            issues.append(f"PDF line geometry, color, or dash differs: {kind} {a}->{b}")
    for kind, triangle in svg_arrows:
        matching = [col for verts, col in triangles if near_shape(triangle, verts)]
        if len(matching) != 1 or not ink_matches(kind, matching[0]):
            issues.append(
                f"PDF must paint one correctly directed arrow tip: {kind} {triangle[0]}"
            )


def dash_scan(image):
    pixels = image.convert("RGB")
    rows = [
        min(pixels.getpixel((x, y))[0] for x in range(pixels.width)) < 140
        for y in range(pixels.height)
    ]
    gaps = [sum(1 for _ in row) / 8 for v, row in groupby(rows) if not v]
    return {
        "gap_count": len(gaps),
        "maximum_gap_pt": max(gaps, default=0),
        "blank_fraction": round(rows.count(False) / len(rows), 3),
    }


def audit_shared_trunk(name, root, page, issues):
    if name not in {f"main-component-{s}" for s in "abdef"}:
        return None
    # The 85 pt common trunk is well separated from labels and arrow tips.
    # Render the same narrow strip from the complete SVG and native PDF.
    clip = pdf.Rect(233.5, 186, 238.5, 269)
    px = page.get_pixmap(matrix=pdf.Matrix(8, 8), clip=clip, alpha=False)
    report = {
        "pdf": dash_scan(Image.frombytes("RGB", (px.width, px.height), px.samples))
    }
    source = deepcopy(root)
    source.attrib.update({"width": "40", "height": "664", "viewBox": "233.5 186 5 83"})
    png = subprocess.run(
        ["rsvg-convert", "-b", "white", "-f", "png"],
        input=ET.tostring(source),
        stdout=subprocess.PIPE,
        check=True,
    ).stdout
    report["svg"] = dash_scan(Image.open(BytesIO(png)))
    for format_, stats in report.items():
        if (
            stats["gap_count"] < 8
            or stats["maximum_gap_pt"] < 1
            or stats["blank_fraction"] < 0.12
        ):
            issues.append(
                f"{format_}: shared dashed trunk near x=236 is visually solid: {stats}"
            )
    return report


def pdf_geometry(page, bounds, paint, labels, issues, legend_count=0):
    """Check the native PDF's actual label text and its line geometry against the SVG."""
    scale_x = page.rect.width / bounds.width
    scale_y = page.rect.height / bounds.height
    if abs(scale_x - scale_y) > 0.008 * max(scale_x, scale_y):
        issues.append("SVG and PDF disagree in aspect ratio")
    spans = [
        s
        for b in page.get_text("dict")["blocks"]
        for line in b.get("lines", [])
        for s in line["spans"]
    ]
    # Parse page characters once; PDF "word" boundaries can cross an SVG line.
    characters = [
        c
        for block in page.get_text("rawdict")["blocks"]
        for line in block.get("lines", [])
        for span in line["spans"]
        for c in span["chars"]
    ]
    # TikZ emits one or more PDF words on each line; TeX may combine nearby labels.
    # Check the full text for each label within its own region, not elsewhere on the page.
    for label, rect in labels:
        clip = pdf.Rect(
            rect.x0 * scale_x, rect.y0 * scale_y, rect.x1 * scale_x, rect.y1 * scale_y
        )
        # PDF text clipping includes glyph ascent and descent, not just painted ink.
        # Select character centers horizontally, with a small baseline allowance.
        clip = clip + (-2, -3, 2, 3)
        hits = []
        for ch in characters:
            box = pdf.Rect(ch["bbox"])
            if clip.contains((box.tl + box.br) / 2):
                hits.append(ch["c"])
        if source_text(label) and source_text(label) not in source_text("".join(hits)):
            issues.append(f"PDF label absent from its SVG position: {label}")
    check_native_paint(page, scale_x, scale_y, *paint, issues, legend_count)
    return {
        "native_pdf_size_pt": [round(page.rect.width, 2), round(page.rect.height, 2)],
        "native_text_spans": len(spans),
        "native_min_type_pt": round(min((s["size"] for s in spans), default=0), 2),
    }


def connectivity_sample(root, measure):
    """Record the reported fault with ink bounds independent of the exported attributes."""
    nodes = [g for g in root.iter(SVG + "g") if g.get("data-node") == "conn"]
    if not nodes:
        return None
    titles = [t for t in nodes[0].iter(SVG + "text") if t.get("font-weight") == "700"]
    ink = pdf.Rect()
    for title in titles:
        ink.include_rect(measure(title))
    cy = (ink.y0 + ink.y1) / 2
    records = []
    for group in root.iter(SVG + "g"):
        head, tail = group.get("data-to"), group.get("data-from")
        if "conn" not in (head, tail):
            continue
        path = group.find(SVG + "path")
        sequence = points(path)
        incoming = head == "conn"
        target = sequence[-1] if incoming else sequence[0]
        side = group.get("data-end" if incoming else "data-start")
        if side not in ("west", "east"):
            continue
        gap = ink.x0 - target[0] if side == "west" else target[0] - ink.x1
        records.append(
            {
                "from": tail,
                "to": head,
                "edge_x": target[0],
                "edge_y": target[1],
                "ink_gap": round(gap, 3),
                "offset_from_ink_center_y": round(target[1] - cy, 3),
            }
        )
    return {
        "heading": "Connectivity",
        "measured_heading_ink": [round(v, 3) for v in ink],
        "measured_heading_center_y": round(cy, 3),
        "connections": records,
    }


def stream_hash(data):
    return hashlib.sha256(data).hexdigest()


def placements(name_map, report_path):
    """Use stream identity and actual PDF graphics-state transforms, including page rotation."""
    reader = PdfReader(report_path)
    output = {}
    for number, page in enumerate(reader.pages, 1):
        forms = page["/Resources"].get("/XObject", {})
        if hasattr(forms, "get_object"):
            forms = forms.get_object()
        matched = {}
        for key, value in forms.items():
            obj = value.get_object()
            if obj.get("/Subtype") == "/Form":
                name = name_map.get(stream_hash(obj.get_data()))
                if name:
                    matched[key] = (name, obj)
        if not matched:
            continue
        matrix = pdf.Identity
        stack = []
        for args, op in page.get_contents().operations:
            if op == b"q":
                stack.append(matrix)
            elif op == b"Q":
                matrix = stack.pop()
            elif op == b"cm":
                matrix = pdf.Matrix(*(float(x) for x in args)) * matrix
            elif op == b"Do" and args[0] in matched:
                name, form = matched[args[0]]
                inner = (
                    pdf.Matrix(
                        *(float(x) for x in form.get("/Matrix", [1, 0, 0, 1, 0, 0]))
                    )
                    * matrix
                )
                # All art is PDF-native. Physical scale is independent of viewer orientation.
                sx, sy = math.hypot(inner.a, inner.b), math.hypot(inner.c, inner.d)
                native = pdf.Rect([float(v) for v in form["/BBox"]])
                output.setdefault(name, []).append(
                    {
                        "physical_page": number,
                        "rotation": page.rotation,
                        "scale": [round(sx, 5), round(sy, 5)],
                        "printed_width_pt": round(native.width * sx, 2),
                        "printed_height_pt": round(native.height * sy, 2),
                    }
                )
    return output


def extract_svg_routes(root):
    routes = []
    for g in root.findall(SVG + "g"):
        src = g.get("data-from")
        dst = g.get("data-to")
        if not src or not dst:
            continue
        path_el = g.find(SVG + "path")
        if path_el is None:
            continue
        nums = numbers(path_el.get("d", ""))
        coords = [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
        routes.append((f"{src} -> {dst}", coords, g.get("data-kind", "primary"), None))
    return routes


def check_directory(args):
    svgs = sorted(args.assets.glob("*.svg"))
    if not svgs:
        return {
            "minimum_placed_type_pt": args.min_size,
            "assets": {},
            "issues": {"inventory": [f"No SVG diagram assets found in {args.assets}"]},
            "passed": False,
        }
    issue_map = {p.stem: [] for p in svgs}
    output, hashes = {}, {}
    for path in svgs:
        name = path.stem
        pdf_path = path.with_suffix(".pdf")
        issues = issue_map[name]
        try:
            if not pdf_path.is_file():
                raise ValueError(f"missing matching PDF pair: {pdf_path.name}")
            root = ET.parse(path).getroot()
            x, y, w, h = numbers(root.get("viewBox", ""))
            bounds = pdf.Rect(x, y, x + w, y + h)
            if x != 0 or y != 0:
                raise ValueError("nonzero SVG origin requires explicit page conversion")
            with illustrator(root) as measure:
                labels = [
                    ("".join(t.itertext()).strip(), measure(t))
                    for t in root.iter(SVG + "text")
                ]
                for label, rect in labels:
                    if not relaxed(bounds).contains(rect):
                        issues.append(f"SVG label outside the frame: {label}")
                for i, (label, box) in enumerate(labels):
                    for other, other_box in labels[i + 1 :]:
                        if overlaps(box, other_box):
                            issues.append(f"SVG labels overlap: {label} / {other}")
                routes = extract_svg_routes(root)
                audit_steps(routes, issues)
                for edge_name, coordinates, _, _ in routes:
                    for line in zip(coordinates, coordinates[1:]):
                        for text, box in labels:
                            if crosses(line, box):
                                issues.append(
                                    f"{edge_name}: stroke crosses visible text: {text}"
                                )
            paint = paint_check(root, routes, issues)
            with pdf.open(pdf_path) as doc:
                if len(doc) != 1:
                    raise ValueError("standalone asset must have one page")
                legend_count = sum(
                    element.get("marker-end") is not None for element in root
                )
                pair = pdf_geometry(doc[0], bounds, paint, labels, issues, legend_count)
            native_reader = PdfReader(pdf_path)
            hashes[stream_hash(native_reader.pages[0].get_contents().get_data())] = name
            output[name] = {
                **pair,
                "viewBox": [x, y, w, h],
                "visible_svg_labels": len(labels),
                "routes": len(routes),
                "visible_union_strokes": len(paint[0]),
                "unique_arrow_tips": len(paint[1]),
                "svg_sha256": stream_hash(path.read_bytes()),
                "pdf_sha256": stream_hash(pdf_path.read_bytes()),
            }
        except (ValueError, TypeError, OSError, KeyError, IndexError) as err:
            issues.append(f"cannot audit asset: {err}")

    if args.report:
        found = placements(hashes, args.report)
        for name, items in found.items():
            record = output.get(name)
            if record is None:
                continue
            record["placements"] = items
            for where in items:
                placed = record["native_min_type_pt"] * min(where["scale"])
                where["min_placed_type_pt"] = round(placed, 2)
                if placed < args.min_size - 0.03:
                    issue_map[name].append(
                        f"placed labels as small as {placed:.2f} pt (minimum {args.min_size:g})"
                    )

    errors = {n: e for n, e in issue_map.items() if e}
    return {
        "minimum_placed_type_pt": args.min_size,
        "assets": output,
        "issues": errors,
        "passed": not errors,
    }


def check_all(args):
    if args.source is None:
        return check_directory(args)
    baseline = json.loads(args.source.read_text())
    expected = {**baseline["full"], **baseline["miniatures"]}
    issue_map = {name: [] for name in expected}
    output, hashes = {}, {}
    reports = {}
    observed = {
        f.stem
        for pattern in (
            "main-*.svg",
            "precursor-*.svg",
            "main-*.pdf",
            "precursor-*.pdf",
        )
        for f in args.assets.glob(pattern)
    }
    extras = observed - set(expected)
    if extras:
        issue_map["inventory"] = [
            f"Assets outside the recorded scope: {sorted(extras)}"
        ]
    for name, spec in expected.items():
        path = args.assets / (name + ".svg")
        pdf_path = path.with_suffix(".pdf")
        issues = issue_map[name]
        try:
            root = ET.parse(path).getroot()
            x, y, w, h = numbers(root.get("viewBox", ""))
            bounds = pdf.Rect(x, y, x + w, y + h)
            if x != 0 or y != 0:
                raise ValueError("nonzero SVG origin requires explicit page conversion")
            with illustrator(root) as measure:
                sample = connectivity_sample(root, measure)
                labels = [
                    ("".join(t.itertext()).strip(), measure(t))
                    for t in root.iter(SVG + "text")
                ]
                for label, rect in labels:
                    if not relaxed(bounds).contains(rect):
                        issues.append(f"SVG label outside the frame: {label}")
                for i, (label, box) in enumerate(labels):
                    for other, other_box in labels[i + 1 :]:
                        if overlaps(box, other_box):
                            issues.append(f"SVG labels overlap: {label} / {other}")
                if name in baseline["full"]:
                    areas, titles, label_areas = audit_nodes(
                        root, spec, measure, issues
                    )
                    routes, gaps = audit_edges(
                        root, spec, areas, titles, label_areas, issues
                    )
                else:
                    routes = miniatures(root, spec, measure, bounds, issues)
                    gaps = []
                audit_steps(routes, issues)
                for edge_name, coordinates, _, _ in routes:
                    for line in zip(coordinates, coordinates[1:]):
                        for text, box in labels:
                            if crosses(line, box):
                                issues.append(
                                    f"{edge_name}: stroke crosses visible text: {text}"
                                )
            paint = paint_check(root, routes, issues)
            with pdf.open(pdf_path) as doc:
                if len(doc) != 1:
                    raise ValueError("standalone asset must have one page")
                legend_count = sum(
                    element.get("marker-end") is not None for element in root
                )
                pair = pdf_geometry(doc[0], bounds, paint, labels, issues, legend_count)
                dash = audit_shared_trunk(name, root, doc[0], issues)
            native_reader = PdfReader(pdf_path)
            hashes[stream_hash(native_reader.pages[0].get_contents().get_data())] = name
            output[name] = {
                **pair,
                "viewBox": [x, y, w, h],
                **({"connectivity": sample} if sample else {}),
                "visible_svg_labels": len(labels),
                "routes": len(routes),
                "visible_union_strokes": len(paint[0]),
                "unique_arrow_tips": len(paint[1]),
                **({"rendered_dash_gap": dash} if dash else {}),
                "anchor_gap_range": [min(gaps), max(gaps)] if gaps else [],
                "svg_sha256": stream_hash(path.read_bytes()),
                "pdf_sha256": stream_hash(pdf_path.read_bytes()),
            }
        except (ValueError, TypeError, OSError, KeyError, IndexError) as err:
            issues.append(f"cannot audit asset: {err}")
    for role, source, report in [
        ("main", args.main_source, args.main_report),
        ("precursor", args.precursor_source, args.precursor_report),
    ]:
        if report is None:
            continue
        needed = re.findall(
            r"(?:^|[/\(])((?:main|precursor)-[a-z-]+)\.pdf", source.read_text(), re.M
        )
        reports[role] = {
            "sha256": stream_hash(report.read_bytes()),
            "source_sha256": stream_hash(source.read_bytes()),
            "expected_figures": needed,
        }
        if needed != baseline["reports"][role]:
            issue_map.setdefault("inventory", []).append(
                f"{role} report changed the original figure list or order"
            )
        found = placements(hashes, report)
        for name in sorted(needed):
            record = output.get(name)
            if record is None:
                continue
            items = found.get(name, [])
            record["placements"] = items
            if len(items) != 1:
                issue_map[name].append(
                    f"{report.name}: expected one use of this exact asset PDF, found {len(items)}"
                )
            for where in items:
                placed = record["native_min_type_pt"] * min(where["scale"])
                where["min_placed_type_pt"] = round(placed, 2)
                if placed < args.min_size - 0.03:
                    issue_map[name].append(
                        f"placed labels as small as {placed:.2f} pt (minimum {args.min_size:g})"
                    )
    errors = {n: e for n, e in issue_map.items() if e}
    return {
        "source_commit": baseline["source_commit"],
        "minimum_placed_type_pt": args.min_size,
        "assets": output,
        "reports": reports,
        "issues": errors,
        "passed": not errors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=None, help="Optional baseline audit JSON.")
    parser.add_argument("--assets", type=Path, default=ROOT / "fixtures/diagram-assets")
    parser.add_argument("--report", type=Path, default=None, help="Optional compiled PDF to verify placed figure scales.")
    parser.add_argument("--main-source", type=Path, default=None)
    parser.add_argument("--precursor-source", type=Path, default=None)
    parser.add_argument("--main-report", type=Path)
    parser.add_argument("--precursor-report", type=Path)
    parser.add_argument("--min-size", type=float, default=8.0)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    report = check_all(args)
    if args.json:
        args.json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    for name, problems in report["issues"].items():
        print(f"{name}: {len(problems)} issues. {problems[0]}")
    print(
        f"{len(report['assets'])} assets checked. {len(report['issues'])} assets with issues."
    )
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
