"""Explicit report figure geometry shared by the selectable PDF and HTML SVG."""

from __future__ import annotations

from base64 import b64encode
from dataclasses import dataclass, field
from functools import lru_cache
import heapq
import itertools
import math
import os
from pathlib import Path
import subprocess
import tempfile
from xml.etree import ElementTree as ET

from PIL import ImageFont

from diagram_graph import PALETTE
import palette

# Colors come from tokens/colors.json through scripts/palette.py (group "diagram").
CONNECTOR = palette.DIAGRAM["connector"]
INK = palette.DIAGRAM["ink"]["text"]
MUTED = palette.DIAGRAM["ink"]["muted"]
COPPER = palette.DIAGRAM["ink"]["accent"]
RULE = palette.DIAGRAM["ink"]["rule"]
FONT_FILES = {
    "regular": "LibertinusSans-Regular.otf",
    "bold": "LibertinusSans-Bold.otf",
    "display": "LibertinusSerif-Regular.otf",
}
DASHES = {
    "primary": (),
    "evidence": (),
    "handoff": (3.5, 2.2),
    "workflow": (),
    "writeback": (6, 2, 1.1, 2),
}
# Each connector role (edge kind) maps to its token color and its dash pattern.
STYLES = {role: (CONNECTOR[role], dash) for role, dash in DASHES.items()}
# A source graph marks an edge or a legend entry with a diagram_kit category stroke.
# These category roles give the connector role.
CATEGORY_ROLES = {
    PALETTE["workflow"][1]: "workflow",
    PALETTE["procurement"][1]: "evidence",
}
SCALE = 1024
GAP = 3.5
DIR = {"west": (-1, 0), "east": (1, 0), "north": (0, -1), "south": (0, 1)}


@dataclass(frozen=True)
class Place:
    x: float
    y: float
    width: float
    align: str = "center"


@dataclass(frozen=True)
class Route:
    start: str = "east"
    end: str = "west"
    via: tuple = ()
    start_offset: float = 0.0
    end_offset: float = 0.0


@dataclass(frozen=True)
class Layout:
    width: float
    height: float
    nodes: dict[str, Place]
    routes: dict[tuple[str, str], Route] = field(default_factory=dict)
    headers: list = field(default_factory=list)
    notes: list = field(default_factory=list)


@dataclass(frozen=True)
class Box:
    left: float
    top: float
    right: float
    bottom: float

    def pad(self, space):
        return Box(
            self.left - space, self.top - space, self.right + space, self.bottom + space
        )

    @property
    def cx(self):
        return (self.left + self.right) / 2

    @property
    def cy(self):
        return (self.top + self.bottom) / 2

    def __iter__(self):
        return iter((self.left, self.top, self.right, self.bottom))


def union(boxes):
    return Box(
        min(b.left for b in boxes),
        min(b.top for b in boxes),
        max(b.right for b in boxes),
        max(b.bottom for b in boxes),
    )


@lru_cache(None)
def font_path(face):
    if face == "symbols":
        return (
            Path(__file__).with_name("diagram-fonts") / "NotoSansSymbols2-Regular.ttf"
        )
    if os.environ.get("NC_PALETTE") == "ledger-leaf":
        return Path(__file__).resolve().parents[1] / "pandoc" / "fonts" / FONT_FILES[face]
    result = subprocess.check_output(["kpsewhich", FONT_FILES[face]], text=True).strip()
    if not result:
        raise RuntimeError(f"Missing font: {FONT_FILES[face]}")
    return Path(result)


@lru_cache(None)
def font(face):
    return ImageFont.truetype(str(font_path(face)), SCALE)


def face_runs(value, face):
    """Keep the ordinary word in its own typeface when a status mark needs another font."""
    runs = []
    for ch in value:
        name = "symbols" if ch in "✓✗" else face
        if runs and runs[-1][0] == name:
            runs[-1] = (name, runs[-1][1] + ch)
        else:
            runs.append((name, ch))
    return runs


@lru_cache(None)
def ink_bounds(face, value):
    # getbbox includes side bearings. Use visible pixels to anchor arrows to the letters.
    mask, (x, y) = font(face).getmask2(value, mode="L", anchor="ls")
    box = mask.getbbox()
    if not box:
        return (0, 0, 0, 0)
    return (x + box[0], y + box[1], x + box[2], y + box[3])


def advance(value, face, size):
    return sum(
        font(name).getlength(part) * size / SCALE
        for name, part in face_runs(value, face)
    )


def wrap(value, w, face, size):
    output = []
    for word in value.split():
        if output and advance(output[-1] + " " + word, face, size) <= w:
            output[-1] += " " + word
        else:
            output.append(word)
        if advance(word, face, size) > w + 0.1:
            raise ValueError(f"Label '{word}' exceeds {w} pt.")
    return output


@dataclass(frozen=True)
class Text:
    x: float
    y: float
    value: str
    face: str
    size: float
    ink: str = INK

    @property
    def box(self):
        boxes = []
        x = self.x
        scale = self.size / SCALE
        for name, part in face_runs(self.value, self.face):
            x0, y0, x1, y1 = ink_bounds(name, part)
            boxes.append(
                Box(
                    x + x0 * scale,
                    self.y + y0 * scale,
                    x + x1 * scale,
                    self.y + y1 * scale,
                )
            )
            x += font(name).getlength(part) * scale
        return union(boxes)


@dataclass(frozen=True)
class Node:
    id: str
    lines: tuple
    title: Box
    bounds: Box

    def port(self, side, offset=0.0):
        # Horizontal links enter the visible title, even when a long note extends beyond it.
        # Vertical links clear every line of the group.
        limit = (
            (self.title.bottom - self.title.top)
            if side in ("west", "east")
            else (self.title.right - self.title.left)
        ) / 2
        if not math.isfinite(offset) or abs(offset) > limit:
            raise ValueError(f"{self.id}: port offset outside the title.")
        return {
            "west": (self.title.left - GAP, self.title.cy + offset),
            "east": (self.title.right + GAP, self.title.cy + offset),
            "north": (self.title.cx + offset, self.bounds.top - GAP),
            "south": (self.title.cx + offset, self.bounds.bottom + GAP),
        }[side]


def typeset(spec, place, dense):
    hs = 12 if dense else 13.1
    if spec.kind == "packet":
        hs = 13.2 if dense else 15.0
    bs = 10.2 if dense else 10.8

    def texts(values, face, size, first, leading, ink):
        rows = []
        for index, value in enumerate(values):
            baseline = first + index * leading
            ink_box = Text(0, baseline, value, face, size, ink).box
            x = (
                place.x - ink_box.cx
                if place.align == "center"
                else place.x - place.width / 2 - ink_box.left
            )
            rows.append(Text(x, baseline, value, face, size, ink))
        return rows

    head = texts(wrap(spec.title, place.width, "bold", hs), "bold", hs, 0, hs + 2, INK)
    head = texts(
        [line.value for line in head],
        "bold",
        hs,
        place.y - union([t.box for t in head]).cy,
        hs + 2,
        INK,
    )
    head = [
        Text(
            t.x,
            t.y,
            t.value,
            t.face,
            t.size,
            PALETTE.get(spec.palette, PALETTE["muted"])[2],
        )
        for t in head
    ]
    title = union([t.box for t in head])
    detail = []
    for part in spec.body:
        detail.extend(wrap(part, place.width, "regular", bs))
    ascent = -font("regular").getbbox("Ag", anchor="ls")[1] * bs / SCALE
    body = texts(detail, "regular", bs, title.bottom + 4 + ascent, bs + 2, MUTED)
    all_lines = tuple(head + body)
    return Node(spec.id, all_lines, title, union([t.box for t in all_lines]))


def compact(points):
    result = []
    for pt in points:
        x, y = pt
        p = (round(x, 3), round(y, 3))
        if result and result[-1] == p:
            continue
        if len(result) > 1:
            a, b = result[-2:]
            if (
                a[0] == b[0] == p[0]
                and (b[1] - a[1]) * (p[1] - b[1]) >= 0
                or a[1] == b[1] == p[1]
                and (b[0] - a[0]) * (p[0] - b[0]) >= 0
            ):
                result.pop()
        result.append(p)
    return result


def intersects(p, q, b):
    # Travel along the boundary of a clearance rectangle is safe.
    if p[0] == q[0]:
        return b.left < p[0] < b.right and max(min(p[1], q[1]), b.top) < min(
            max(p[1], q[1]), b.bottom
        )
    if p[1] == q[1]:
        return b.top < p[1] < b.bottom and max(min(p[0], q[0]), b.left) < min(
            max(p[0], q[0]), b.right
        )
    raise ValueError(f"Diagonal segment: {p}, {q}")


def clear(points, obstacles):
    return all(
        not any(intersects(a, b, r) for r in obstacles)
        for a, b in zip(points, points[1:])
    )


def cross(p, q, a, b):
    if p[0] == q[0] and a[1] == b[1]:
        return min(a[0], b[0]) < p[0] < max(a[0], b[0]) and min(p[1], q[1]) < a[
            1
        ] < max(p[1], q[1])
    if p[1] == q[1] and a[0] == b[0]:
        return min(p[0], q[0]) < a[0] < max(p[0], q[0]) and min(a[1], b[1]) < p[
            1
        ] < max(a[1], b[1])
    return False


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def route_leg(start, end, obs, previous, size):
    start = tuple(round(v, 3) for v in start)
    end = tuple(round(v, 3) for v in end)
    if start == end:
        return [start]
    x, y = start
    u, v = end
    candidates = [
        compact(plan)
        for plan in [
            [start, (u, y), end],
            [start, (x, v), end],
            [start, ((x + u) / 2, y), ((x + u) / 2, v), end],
            [start, (x, (y + v) / 2), (u, (y + v) / 2), end],
        ]
    ]

    def crossing(a, b):
        return sum(cross(a, b, p, q) for p, q in previous)

    legal = [p for p in candidates if clear(p, obs)]
    if legal:
        return min(
            legal,
            key=lambda p: len(p) * 7
            + sum(45 * crossing(a, b) for a, b in zip(p, p[1:])),
        )
    # Visibility grid around occupied text. Coordinates are fixed by the drawing.
    xs = sorted(
        {
            x,
            u,
            3,
            size[0] - 3,
            *[c for r in obs for c in (math.floor(r.left) - 1, math.ceil(r.right) + 1)],
        }
    )
    ys = sorted(
        {
            y,
            v,
            3,
            size[1] - 3,
            *[c for r in obs for c in (math.floor(r.top) - 1, math.ceil(r.bottom) + 1)],
        }
    )
    ix, iy = xs.index(x), ys.index(y)
    target = (xs.index(u), ys.index(v))
    initial = (ix, iy, 0)
    back = {}
    cost = {initial: 0}
    todo = [(distance(start, end), 0, initial)]
    counter = itertools.count(1)
    while todo:
        _, _, key = heapq.heappop(todo)
        i, j, d = key
        if (i, j) == target:
            result = []
            while True:
                result.append((xs[key[0]], ys[key[1]]))
                if key == initial:
                    return compact(reversed(result))
                key = back[key]
        for di, dj, axis in ((1, 0, 1), (-1, 0, 1), (0, 1, 2), (0, -1, 2)):
            a, b = i + di, j + dj
            if not (0 <= a < len(xs) and 0 <= b < len(ys)):
                continue
            p, q = (xs[i], ys[j]), (xs[a], ys[b])
            if not clear([p, q], obs):
                continue
            nc = (
                cost[key]
                + distance(p, q)
                + (10 if d and d != axis else 0)
                + 45 * crossing(p, q)
            )
            nk = (a, b, axis)
            if nc >= cost.get(nk, float("inf")):
                continue
            cost[nk] = nc
            back[nk] = key
            heapq.heappush(todo, (nc + distance(q, end), next(counter), nk))
    raise ValueError(f"No clear path between {start} and {end}.")


def stub(node, side, offset=0.0, length=6):
    px, py = node.port(side, offset)
    dx, dy = DIR[side]
    # The first segment stays on the measured title axis until it clears its node.
    if dx > 0:
        px = max(px, node.bounds.right + GAP)
    if dx < 0:
        px = min(px, node.bounds.left - GAP)
    return (px + dx * length, py + dy * length)


def inferred(a, b):
    dx, dy = b.title.cx - a.title.cx, b.title.cy - a.title.cy
    if abs(dx) > abs(dy):
        return Route("east", "west") if dx > 0 else Route("west", "east")
    return Route("south", "north") if dy > 0 else Route("north", "south")


def edge_style(edge):
    """Return the connector role of a source edge."""
    if CATEGORY_ROLES.get(edge.color) == "workflow":
        return "writeback" if edge.kind == "dash" else "workflow"
    if edge.kind == "dash":
        return "handoff"
    return "evidence" if edge.color else "primary"


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    start: str
    end: str
    kind: str
    points: list
    start_offset: float = 0.0
    end_offset: float = 0.0


def connections(graph, layout, nodes, extra):
    previous = []
    edges = []
    size = (layout.width, layout.height)
    for spec in graph.edges:
        if spec.kind == "invis":
            continue
        a, b = nodes[spec.tail], nodes[spec.head]
        plan = layout.routes.get((spec.tail, spec.head), inferred(a, b))
        obs = [n.bounds.pad(2.6) for n in nodes.values() if n.id not in (a.id, b.id)]
        obs.extend(t.box.pad(2.6) for t in extra)
        start, end = (
            a.port(plan.start, plan.start_offset),
            b.port(plan.end, plan.end_offset),
        )
        dx, dy = DIR[plan.start]
        direct = (
            not plan.via
            and DIR[plan.end] == (-dx, -dy)
            and (abs(start[1] - end[1]) < 1e-5 if dx else abs(start[0] - end[0]) < 1e-5)
            and (end[0] - start[0]) * dx + (end[1] - start[1]) * dy > 0
        )
        if direct and clear(compact([start, end]), obs):
            points = compact([start, end])
            previous.extend(zip(points, points[1:]))
            edges.append(
                Edge(
                    a.id,
                    b.id,
                    plan.start,
                    plan.end,
                    edge_style(spec),
                    points,
                    plan.start_offset,
                    plan.end_offset,
                )
            )
            continue
        first, last = (
            stub(a, plan.start, plan.start_offset),
            stub(b, plan.end, plan.end_offset),
        )
        # Include source and target as obstacles between the stubs. An elbow may
        # otherwise turn back across its own caption on the way to a distant node.
        inner = obs + [a.bounds.pad(1), b.bounds.pad(1)]
        way = [first, *plan.via, last]
        try:
            points = [start, first]
            for p, q in zip(way, way[1:]):
                points.extend(route_leg(p, q, inner, previous, size)[1:])
            points = compact([*points, end])
            if not clear(points, obs):
                raise ValueError("Endpoint segment enters another label.")
        except ValueError as err:
            raise ValueError(f"{a.id} to {b.id}: {err}") from err
        previous.extend(zip(points, points[1:]))
        edges.append(
            Edge(
                a.id,
                b.id,
                plan.start,
                plan.end,
                edge_style(spec),
                points,
                plan.start_offset,
                plan.end_offset,
            )
        )
    return edges


def furniture(layout, title, subtitle, caption, styles, legend):
    text = []
    width = layout.width
    # A single type hierarchy and a compact key replace the old boxed legend band.
    ts = 19
    title_rows = wrap(title, width - 28, "display", ts)
    for i, line in enumerate(title_rows):
        text.append(Text(14, 22 + i * 21, line, "display", ts))
    if subtitle:
        for i, line in enumerate(wrap(subtitle, width - 28, "regular", 10.4)):
            text.append(
                Text(
                    14,
                    22 + (len(title_rows) - 1) * 21 + 15 + i * 12,
                    line,
                    "regular",
                    10.4,
                    MUTED,
                )
            )
    for x, y, s in layout.headers:
        text.append(Text(x, y, s, "bold", 11, COPPER))
    for x, y, s in layout.notes:
        text.append(Text(x, y, s, "regular", 9.8, COPPER))
    caption_lines = wrap(caption, width - 28, "regular", 10) if caption else []
    base = layout.height - 10 - (len(caption_lines) - 1) * 12
    for n, line in enumerate(caption_lines):
        text.append(Text(14, base + n * 12, line, "regular", 10, MUTED))
    labels = {
        "primary": "Primary path",
        "evidence": "Supporting record",
        "handoff": "Evidence handoff",
        "workflow": "Workflow",
        "writeback": "Approved write-back",
    }
    for shape, ink, label in legend or []:
        role = CATEGORY_ROLES.get(ink)
        if role == "workflow":
            style = "writeback" if "writeback" in styles else "workflow"
        elif role == "evidence":
            style = "evidence"
        elif shape == "dash":
            style = "handoff"
        elif shape == "line":
            style = "primary"
        else:
            continue
        labels[style] = label
    key = []
    x = 14
    if len(styles) > 1:
        y = (base - 19) if caption else layout.height - 13
        for style in STYLES:
            if style not in styles:
                continue
            s = labels[style]
            key.append((style, [(x, y - 3), (x + 15, y - 3)]))
            text.append(Text(x + 19, y, s, "regular", 10, MUTED))
            x += 19 + advance(s, "regular", 10) + 17
    return text, key


def numbers(values):
    return ",".join(f"{v:.3f}" for v in values)


def connector_paint(edges):
    """Union shared collinear strokes before painting so dashed branches stay dashed."""
    groups = {}
    tips = {}
    for edge in edges:
        for a, b in zip(edge.points, edge.points[1:]):
            horizontal = a[1] == b[1]
            if not horizontal and a[0] != b[0]:
                raise ValueError(f"Diagonal connector: {a} to {b}.")
            line = (edge.kind, horizontal, a[1] if horizontal else a[0])
            groups.setdefault(line, []).append(
                tuple(sorted((a[0], b[0]) if horizontal else (a[1], b[1])))
            )
        triangle = arrowhead(edge.points)
        tips[(edge.kind, tuple(triangle))] = None
    strokes = []
    for (style, horizontal, axis), spans in sorted(groups.items()):
        merged = []
        for start, end in sorted(spans):
            if merged and start <= merged[-1][1] + 0.001:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end])
        for start, end in merged:
            points = (
                [(start, axis), (end, axis)]
                if horizontal
                else [(axis, start), (axis, end)]
            )
            strokes.append((style, points))
    return strokes, list(tips)


def arrowhead(points):
    a, b = points[-2:]
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    dx, dy = dx / length, dy / length
    return [
        b,
        (b[0] - 4.5 * dx + 1.65 * dy, b[1] - 4.5 * dy - 1.65 * dx),
        (b[0] - 4.5 * dx - 1.65 * dy, b[1] - 4.5 * dy + 1.65 * dx),
    ]


def svg_text(parent, t):
    attr = {
        "x": f"{t.x:.3f}",
        "y": f"{t.y:.3f}",
        "fill": t.ink,
        "font-family": "NextChapter Serif" if t.face == "display" else "NextChapter Sans",
        "font-size": str(t.size),
        "font-weight": "700" if t.face == "bold" else "400",
        "textLength": f"{advance(t.value, t.face, t.size):.3f}",
        "lengthAdjust": "spacingAndGlyphs",
    }
    tag = ET.SubElement(parent, "text", attr)
    if any(ch in "✓✗" for ch in t.value):
        for face, part in face_runs(t.value, t.face):
            run = ET.SubElement(
                tag,
                "tspan",
                {
                    "font-family": "NextChapter Marks"
                    if face == "symbols"
                    else attr["font-family"]
                },
            )
            if face == "symbols":
                run.set("font-weight", "400")
            run.text = part
    else:
        tag.text = t.value


@lru_cache(None)
def font_css(face):
    family = {"display": "NextChapter Serif", "symbols": "NextChapter Marks"}.get(
        face, "NextChapter Sans"
    )
    data = b64encode(font_path(face).read_bytes()).decode("ascii")
    return f"@font-face{{font-family:'{family}';font-weight:{700 if face == 'bold' else 400};src:url(data:font/{'ttf' if face == 'symbols' else 'otf'};base64,{data})}}"


def draw_svg(parent, points, kind):
    ink, dash = STYLES[kind]
    path = "M " + " L ".join(" ".join(f"{n:.3f}" for n in p) for p in points)
    attrs = {
        "d": path,
        "stroke": ink,
        "stroke-width": "0.95",
        "fill": "none",
        "marker-end": f"url(#arrow-{kind})",
    }
    if dash:
        attrs["stroke-dasharray"] = " ".join(str(v) for v in dash)
    ET.SubElement(parent, "path", attrs)


def uses_marks(nodes, extra):
    return any(
        "✓" in row.value or "✗" in row.value
        for row in itertools.chain(extra, *(n.lines for n in nodes.values()))
    )


def svg_bytes(name, title, layout, nodes, edges, extra, key):
    root = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "width": str(layout.width) + "pt",
            "height": str(layout.height) + "pt",
            "viewBox": f"0 0 {layout.width} {layout.height}",
            "role": "img",
            "aria-labelledby": "figure-title figure-desc",
        },
    )
    ET.SubElement(root, "title", {"id": "figure-title"}).text = title
    ET.SubElement(root, "desc", {"id": "figure-desc"}).text = "; ".join(
        f"{e.source} to {e.target} ({e.kind})" for e in edges
    )
    has_marks = uses_marks(nodes, extra)
    license_text = (
        Path(__file__).resolve().parents[1] / "pandoc/fonts/OFL.txt"
    ).read_text()
    if has_marks:
        license_text += (
            "\n" + font_path("symbols").with_name("Noto-OFL.txt").read_text()
        )
    ET.SubElement(root, "metadata").text = "\n".join(
        line.rstrip() for line in license_text.splitlines()
    )
    defs = ET.SubElement(root, "defs")
    ET.SubElement(defs, "style").text = "\n".join(
        font_css(face) for face in [*FONT_FILES, *(["symbols"] if has_marks else [])]
    )
    for kind, (ink, _) in STYLES.items():
        marker = ET.SubElement(
            defs,
            "marker",
            {
                "id": "arrow-" + kind,
                "markerUnits": "userSpaceOnUse",
                "markerWidth": "5",
                "markerHeight": "4",
                "viewBox": "0 0 5 4",
                "refX": "4.5",
                "refY": "2",
                "orient": "auto",
            },
        )
        ET.SubElement(marker, "path", {"d": "M4.5 2 L0 0.35 L0 3.65 Z", "fill": ink})
    # A white canvas keeps dashed paths and text legible when embedded in other themes.
    ET.SubElement(
        root,
        "rect",
        {"width": str(layout.width), "height": str(layout.height), "fill": "white"},
    )
    for e in edges:
        g = ET.SubElement(
            root,
            "g",
            {
                "data-from": e.source,
                "data-to": e.target,
                "data-start": e.start,
                "data-end": e.end,
                "data-kind": e.kind,
                "data-start-offset": str(e.start_offset),
                "data-end-offset": str(e.end_offset),
            },
        )
        # Keep the directed path available for inspection and assistive descriptions.
        ET.SubElement(
            g,
            "path",
            {
                "d": "M "
                + " L ".join(" ".join(f"{v:.3f}" for v in pt) for pt in e.points),
                "stroke": "none",
                "fill": "none",
            },
        )
    paint = ET.SubElement(
        root, "g", {"data-connector-paint": "true", "aria-hidden": "true"}
    )
    strokes, tips = connector_paint(edges)
    for kind, points in strokes:
        ink, dash = STYLES[kind]
        attr = {
            "data-line-kind": kind,
            "d": "M " + " L ".join(" ".join(f"{v:.3f}" for v in pt) for pt in points),
            "stroke": ink,
            "stroke-width": ".95",
            "fill": "none",
        }
        if dash:
            attr["stroke-dasharray"] = " ".join(str(v) for v in dash)
        ET.SubElement(paint, "path", attr)
    for kind, triangle in tips:
        ET.SubElement(
            paint,
            "polygon",
            {
                "data-arrow-kind": kind,
                "points": " ".join(numbers(pt) for pt in triangle),
                "fill": STYLES[kind][0],
            },
        )
    for n in nodes.values():
        g = ET.SubElement(
            root,
            "g",
            {
                "data-node": n.id,
                "data-bounds": numbers(n.bounds),
                "data-title-bounds": numbers(n.title),
            },
        )
        for t in n.lines:
            svg_text(g, t)
    for t in extra:
        svg_text(root, t)
    for style, line in key:
        draw_svg(root, line, style)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def tex_escape(value):
    chars = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "_": r"\_",
        "#": r"\#",
        "$": r"\$",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(chars.get(c, c) for c in value)


def tikz_stroke(points, kind):
    ink, dash = STYLES[kind]
    style = f"color=c{ink[1:]},line width=.95bp"
    if dash:
        style += ",dash pattern=" + " ".join(
            ("on" if i % 2 == 0 else "off") + " " + str(v) + "bp"
            for i, v in enumerate(dash)
        )
    pts = " -- ".join("(" + numbers(p) + ")" for p in points)
    return rf"\draw[{style}] {pts};"


def tikz_tip(triangle, kind):
    path = " -- ".join("(" + numbers(p) + ")" for p in triangle)
    return rf"\fill[c{STYLES[kind][0][1:]}] {path} -- cycle;"


def tikz_text(t):
    value = "".join(
        (
            r"{\markface " + tex_escape(part) + "}"
            if face == "symbols"
            else tex_escape(part)
        )
        for face, part in face_runs(t.value, t.face)
    )
    face = {
        "display": r"\displayface",
        "regular": r"\sffamily",
        "bold": r"\sffamily\bfseries",
    }[t.face]
    return (
        rf"\node[inner sep=0pt,outer sep=0pt,anchor=base west,text=c{t.ink[1:]},"
        + rf"font={{{face}\fontsize{{{t.size}bp}}{{{t.size + 2}bp}}\selectfont}}] at ({t.x:.3f},{t.y:.3f}) {{{value}}};"
    )


def pdf_bytes(layout, nodes, edges, extra, key):
    font_directory = ""
    if os.environ.get("NC_PALETTE") == "ledger-leaf":
        font_directory = r"Path={\detokenize{" + str(font_path("regular").parent) + "/}},"
    src = [
        r"\documentclass{article}",
        rf"\usepackage[paperwidth={layout.width}bp,paperheight={layout.height}bp,margin=0bp]{{geometry}}",
        r"\usepackage{fontspec,tikz}\pagestyle{empty}\AtBeginDvi{\special{pdf:minorversion 5}}",
        r"\setsansfont{LibertinusSans-Regular.otf}[" + font_directory + r"BoldFont=LibertinusSans-Bold.otf]",
        r"\newfontfamily\displayface{LibertinusSerif-Regular.otf}" + ("[" + font_directory[:-1] + "]" if font_directory else ""),
    ]
    if uses_marks(nodes, extra):
        src.append(
            r"\newfontfamily\markface{NotoSansSymbols2-Regular.ttf}[Path={"
            + str(font_path("symbols").parent)
            + "/}]"
        )
    for ink in sorted(
        {INK, MUTED, COPPER, RULE}
        | {ink for ink, _ in STYLES.values()}
        | {t.ink for n in nodes.values() for t in n.lines}
        | {t.ink for t in extra}
    ):
        src.append(rf"\definecolor{{c{ink[1:]}}}{{HTML}}{{{ink[1:]}}}")
    src.extend(
        [
            r"\begin{document}\noindent\begin{tikzpicture}[remember picture,overlay]",
            r"\begin{scope}[shift={(current page.north west)},x=1bp,y=-1bp]",
        ]
    )
    strokes, tips = connector_paint(edges)
    src.extend(tikz_stroke(points, kind) for kind, points in strokes)
    src.extend(tikz_tip(triangle, kind) for kind, triangle in tips)
    for n in nodes.values():
        src.extend(tikz_text(t) for t in n.lines)
    src.extend(tikz_text(t) for t in extra)
    for style, points in key:
        src.append(tikz_stroke(points, style))
        src.append(tikz_tip(arrowhead(points), style))
    src.append(r"\end{scope}\end{tikzpicture}\end{document}")
    with tempfile.TemporaryDirectory(prefix="nc-figure-") as tmp:
        work = Path(tmp)
        (work / "figure.tex").write_text("\n".join(src))
        env = {
            **os.environ,
            "SOURCE_DATE_EPOCH": "1783382400",
            "FORCE_SOURCE_DATE": "1",
        }
        for _ in range(2):
            result = subprocess.run(
                ["xelatex", "-interaction=batchmode", "-halt-on-error", "figure.tex"],
                cwd=work,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            if result.returncode:
                raise ValueError(
                    (work / "figure.log").read_text(errors="replace")[-3200:]
                )
        return (work / "figure.pdf").read_bytes()


def validate_positions(name, layout, graph):
    if not all(math.isfinite(v) and v > 0 for v in (layout.width, layout.height)):
        raise ValueError(f"{name}: invalid page dimensions")
    if set(layout.nodes) != set(graph.nodes):
        raise ValueError(f"{name}: incorrect node inventory")
    directed = {(e.tail, e.head) for e in graph.edges if e.kind != "invis"}
    if not set(layout.routes).issubset(directed):
        raise ValueError(f"{name}: a route does not match a directed source edge")
    for id, place in layout.nodes.items():
        if (
            place.align not in ("center", "left")
            or place.width <= 0
            or not all(math.isfinite(v) for v in (place.x, place.y, place.width))
        ):
            raise ValueError(f"{name}: invalid placement for {id}")
    for edge, route in layout.routes.items():
        if route.start not in DIR or route.end not in DIR:
            raise ValueError(f"{name}: invalid connector side for {edge}")


def check_text_clearance(name, nodes, extra):
    records = [(n.id, t.box) for n in nodes.values() for t in n.lines]
    records.extend((f"caption or key: {t.value}", t.box) for t in extra)
    for i, (label, a) in enumerate(records):
        for other, b in records[i + 1 :]:
            if (
                min(a.right, b.right) - max(a.left, b.left) > 0.15
                and min(a.bottom, b.bottom) - max(a.top, b.top) > 0.15
            ):
                raise ValueError(
                    f"{name}: text overlaps between '{label}' and '{other}'"
                )


def render_fixed(graph, name, title, subtitle, caption, layout, out, legend=None):
    validate_positions(name, layout, graph)
    nodes = {
        id: typeset(graph.nodes[id], place, len(graph.nodes) > 13)
        for id, place in layout.nodes.items()
    }
    styles = {edge_style(e) for e in graph.edges if e.kind != "invis"}
    extra, key = furniture(layout, title, subtitle, caption, styles, legend)
    nodes_and_labels = [(n.id, n.bounds) for n in nodes.values()] + [
        (t.value, t.box) for t in extra
    ]
    for id, b in nodes_and_labels:
        if min(b.left, b.top, layout.width - b.right, layout.height - b.bottom) < -0.04:
            raise ValueError(f"{name}: {id} exceeds the page at {b}")
    check_text_clearance(name, nodes, extra)
    edges = connections(graph, layout, nodes, extra)
    output = Path(out)
    output.mkdir(parents=True, exist_ok=True)
    svg = svg_bytes(name, title, layout, nodes, edges, extra, key)
    pdf = pdf_bytes(layout, nodes, edges, extra, key)
    # Compile both before publishing either artifact. Each replacement is atomic.
    with tempfile.TemporaryDirectory(dir=output, prefix=".diagram-") as tmp:
        temp = Path(tmp)
        for ext, data in [("svg", svg), ("pdf", pdf)]:
            (temp / f"{name}.{ext}").write_bytes(data)
        for ext in ("svg", "pdf"):
            os.replace(temp / f"{name}.{ext}", output / f"{name}.{ext}")
    return output / f"{name}.svg"
