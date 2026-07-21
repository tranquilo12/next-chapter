#!/usr/bin/env python3
"""Graphviz-backed layout for the graph-shaped report diagrams.

Some figures are genuinely graphs — many nodes converging on one packet, layered
architecture planes, swim-lane source maps — where hand-placing every box and
hand-routing every elbow is brittle: edges tangle, gaps drift, a new node forces
a manual reflow. For those, we let Graphviz's `dot` engine do what it is good at
(rank assignment, crossing minimisation, orthogonal edge routing) and then render
the result with the *same warm editorial kit* as every other figure, so nothing
about the document's look changes — only how positions and routes are computed.

Pipeline:
    build a `Graph` (nodes with our card sizes + palettes, typed edges)
      -> emit a `dot` program (fixedsize nodes, splines=ortho)
      -> `dot -Tjson` gives node centres (points) + edge polylines
      -> transform to SVG space (points are 1:1 with our px; y flips bottom-up)
      -> render cards/packets/terminals + orthogonal connectors via diagram_kit

`dot` reports node `pos` as the CENTRE, widths/heights in inches (×72 = px), and
a bottom-up y axis, so svg_y = bb_h - dot_y. Ortho edge splines already start and
end on the node boundary, which is exactly the "a line never runs through a box"
guarantee we want.
"""

from __future__ import annotations

import json
import subprocess
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

from diagram_kit import (  # noqa: F401
    SVG, PALETTE, INK, MUTED, RAIL, CHILI, SAFFRON, PAPRIKA, CREAM, CARD, RULE,
    FONT_SERIF, FONT_SANS, convert, OUT, _n, natural_size,
)


# --- graph spec -------------------------------------------------------------
@dataclass
class GNode:
    id: str
    title: str
    body: list[str] = field(default_factory=list)
    palette: str = "muted"
    kind: str = "card"          # card | packet | terminal | solid | plain
    w: float | None = None      # None => size to content via natural_size()
    h: float | None = None
    rank: str | None = None     # nodes sharing a rank sit on one level
    title_size: int = 16
    body_size: int = 12
    min_w: float = 150
    max_w: float = 340

    def sized(self) -> "GNode":
        """Fill in w/h from content when not given explicitly."""
        if self.w is None or self.h is None:
            w, h, _ = natural_size(
                self.title, self.body, self.title_size, self.body_size,
                self.kind, min_w=self.min_w, max_w=self.max_w,
            )
            if self.w is None:
                self.w = w
            if self.h is None:
                self.h = h
        return self


@dataclass
class GEdge:
    tail: str
    head: str
    kind: str = "solid"         # solid | dash
    color: str | None = None
    marker: str | None = None   # override arrowhead id
    tailport: str | None = None
    headport: str | None = None
    constraint: bool = True


@dataclass
class GLane:
    """A band drawn behind a set of ranks, hugging their bounding box.

    `emphasis` gives the band a heavier stroke, a warmer fill, and a serif
    chili title (used for the evidence / data plane), echoing the document's
    section headings; a plain lane uses the muted swim-lane treatment.
    """
    ranks: list[str]
    label: str
    palette: str
    emphasis: bool = False
    span: str = "hug"     # "hug" = box of own members; "row" = shared full width


class Graph:
    """A dot-laid-out figure rendered with the editorial kit."""

    def __init__(self, rankdir="LR", nodesep=0.5, ranksep=0.9):
        self.rankdir = rankdir
        self.nodesep = nodesep
        self.ranksep = ranksep
        self.nodes: dict[str, GNode] = {}
        self.edges: list[GEdge] = []
        self.lanes: list[GLane] = []
        self.heads: list[tuple[str, str, bool]] = []   # (rank, label, emphasis)

    # -- authoring -------------------------------------------------------
    def node(self, node: GNode) -> GNode:
        self.nodes[node.id] = node.sized()
        return node

    def edge(self, tail, head, **kw) -> None:
        self.edges.append(GEdge(tail, head, **kw))

    def lane(self, ranks, label, palette, emphasis=False, span="hug") -> None:
        self.lanes.append(GLane(ranks, label, palette, emphasis, span))

    def col_head(self, rank, label, emphasis=False) -> None:
        """A column heading chip above a rank's bounding box (no band). Used for
        multi-column plane diagrams where a full lane box fights the ranker."""
        self.heads.append((rank, label, emphasis))

    def order_lanes(self, rep_ids) -> None:
        """Pin swim-lane stacking order via invisible constraint edges between
        one representative node of each consecutive lane (top -> bottom in TB)."""
        for a, b in zip(rep_ids, rep_ids[1:]):
            self.edges.append(GEdge(a, b, kind="invis"))

    def _equalize_ranks(self) -> None:
        """Give every node in a rank the same width and height (the max natural
        size in that rank). A rank is a row/column of visual peers, so uniform
        sizing reads as a tidy grid — each group sized to its own content, but
        no ragged within-group widths. Nodes with no rank are left as-is."""
        ranks: dict[str, list[GNode]] = {}
        for nd in self.nodes.values():
            if nd.rank:
                ranks.setdefault(nd.rank, []).append(nd)
        for members in ranks.values():
            if len(members) < 2:
                continue
            w = max(m.w for m in members)
            h = max(m.h for m in members)
            for m in members:
                m.w, m.h = w, h

    # -- dot emission ----------------------------------------------------
    def _dot(self) -> str:
        # We use dot ONLY for node placement (rank assignment + crossing
        # minimisation + x/y). Edge routing is done by our own port-aware
        # orthogonal router (see _route_edges), because dot's splines=ortho
        # ignores ports and picks poor entry sides — the source of the "weird
        # arrow" and "hidden boundary arrow" defects. splines=line keeps dot's
        # own routing cheap and out of the way; we discard it.
        lines = [
            "digraph G {",
            f'  graph [rankdir={self.rankdir}, nodesep={self.nodesep}, '
            f'ranksep={self.ranksep}, splines=line];',
            '  node  [shape=box, fixedsize=true];',
            '  edge  [arrowhead=none];',
        ]
        for nid, nd in self.nodes.items():
            lines.append(
                f'  "{nid}" [width={nd.w / 72:.4f}, height={nd.h / 72:.4f}];'
            )
        # rank groups
        ranks: dict[str, list[str]] = {}
        for nid, nd in self.nodes.items():
            if nd.rank:
                ranks.setdefault(nd.rank, []).append(nid)
        for members in ranks.values():
            inner = "; ".join(f'"{m}"' for m in members)
            lines.append(f'  {{ rank=same; {inner}; }}')
        for e in self.edges:
            attrs = []
            if e.kind == "invis":
                attrs.append('style=invis')
            if e.tailport:
                attrs.append(f'tailport={e.tailport}')
            if e.headport:
                attrs.append(f'headport={e.headport}')
            if not e.constraint:
                attrs.append('constraint=false')
            a = f' [{", ".join(attrs)}]' if attrs else ""
            lines.append(f'  "{e.tail}" -> "{e.head}"{a};')
        lines.append("}")
        return "\n".join(lines)

    def _layout(self) -> dict:
        self._equalize_ranks()
        proc = subprocess.run(["dot", "-Tjson"], input=self._dot(),
                              capture_output=True, text=True, check=True)
        return json.loads(proc.stdout)

    # -- rendering -------------------------------------------------------
    def render(self, name, title, subtitle=None, legend=None, caption=None,
               pad_x=46, pad_top=118, pad_bottom=64, legend_pos="auto",
               legend_title="How to read") -> SVG:
        data = self._layout()
        bb = [float(v) for v in data["bb"].split(",")]
        bb_w, bb_h = bb[2], bb[3]

        # A top-anchored legend gets its own horizontal band between the title
        # and the graph, so it never sits over the (possibly long) serif title.
        top_legend = legend and legend_pos in ("auto", "tr", "tl")
        if top_legend:
            # Reserve a band tall enough for the whole legend box (see
            # _legend_slot: top offset 96 + box height 62 + len*26) plus a gap,
            # so the first row of nodes clears it.
            pad_top = max(pad_top, 96 + (62 + len(legend) * 26) + 18)

        # place the graph block below the title, centred horizontally in pad_x
        off_x = pad_x
        off_y = pad_top

        def tx(px):
            return off_x + px

        def ty(py):
            return off_y + (bb_h - py)   # flip bottom-up -> top-down

        width = int(bb_w + pad_x * 2)
        height = int(bb_h + pad_top + pad_bottom)
        svg = SVG(width, height)
        svg.title_block(pad_x, title, subtitle)

        # index nodes by name
        gv = {}
        for o in data.get("objects", []):
            if "pos" in o and o.get("name") in self.nodes:
                cx, cy = (float(v) for v in o["pos"].split(","))
                nd = self.nodes[o["name"]]
                gv[o["name"]] = dict(
                    node=nd,
                    cx=tx(cx), cy=ty(cy),
                    x=tx(cx) - nd.w / 2, y=ty(cy) - nd.h / 2,
                )

        # Shared full width for swim-lane (span="row") bands: every row lane
        # spans the same left/right, so they stack into clean parallel bands.
        row_members = [g for g in gv.values()
                       if any(lane.span == "row" and g["node"].rank in lane.ranks
                              for lane in self.lanes)]
        if row_members:
            rxs = [m["x"] for m in row_members] + \
                  [m["x"] + m["node"].w for m in row_members]
            row_lx, row_rx = min(rxs) - 20, max(rxs) + 20

        # Which lanes are entered by edges from the left/right? A category-spine
        # bar or a wide band pad on an entered side sits directly in the path of
        # the incoming arrows and jams their heads against the boxes, so we hug
        # tightly there and never draw the spine bar on an entered side.
        entered = self._lane_entry_sides(gv)

        # 1) lane bands (behind everything) — each hugs its members' bounding
        # box (plus room for a top-set title), so a band never runs under an
        # unrelated legend or the neighbouring lane's heading.
        for lane in self.lanes:
            members = [g for g in gv.values() if g["node"].rank in lane.ranks]
            if not members:
                continue
            xs = [m["x"] for m in members] + [m["x"] + m["node"].w for m in members]
            ys = [m["y"] for m in members] + [m["y"] + m["node"].h for m in members]
            sides = entered.get(id(lane), set())
            # tight pad on an entered side so arrowheads reach the boxes cleanly
            padl = 6 if "l" in sides else 20
            padr = 6 if "r" in sides else 20
            padx = 20
            if lane.span == "row":
                lx, lw = row_lx, row_rx - row_lx
            else:
                lx = min(xs) - padl
                lw = (max(xs) - min(xs)) + padl + padr
            fill, stroke, _ = PALETTE[lane.palette]
            if lane.emphasis:
                head = 44          # single serif title line, generous clearance
                ly = min(ys) - head
                lh = (max(ys) - min(ys)) + head + padx
                svg.shadow(lx, ly, lw, lh, radius=12)
                svg.rrect(lx, ly, lw, lh, "#F5EFE3", stroke, radius=12, sw=2.4)
                # Category-spine bar only on a side that arrows do NOT enter from,
                # so it never blocks an incoming arrowhead.
                if "l" not in sides:
                    svg.parts.append(
                        f'<rect x="{_n(lx)}" y="{_n(ly)}" width="10" height="{_n(lh)}" '
                        f'rx="6" fill="{stroke}"/>')
                if lane.label:
                    svg.text(lx + 26, ly + 28, [lane.label], size=17, weight=700,
                             color=CHILI, anchor="start", font=FONT_SERIF)
            else:
                # One-line label on a small solid chip pinned to the band's top-
                # left, so it stays legible and never collides with a member box
                # or a neighbouring lane regardless of how dot packs the ranks.
                head = 40
                ly = min(ys) - head
                lh = (max(ys) - min(ys)) + head + padx
                svg.rrect(lx, ly, lw, lh, fill, stroke, radius=12, sw=1.3, opacity=0.30)
                if lane.label:
                    label = lane.label
                    chip_w = 12 + len(label) * 8.2 + 12
                    svg.rrect(lx + 12, ly + 8, chip_w, 26, CREAM, stroke,
                              radius=7, sw=1.2)
                    svg.text(lx + 20, ly + 26, [label], size=14, weight=700,
                             color=stroke, anchor="start")

        # 1b) column heads — a heading chip (and, for emphasis columns, a soft
        # backing band) hugging one rank's bounding box, for multi-column plane
        # diagrams where a full swim-lane box fights dot's ranker.
        for rank, label, emph in self.heads:
            members = [g for g in gv.values() if g["node"].rank == rank]
            if not members:
                continue
            xs = [m["x"] for m in members] + [m["x"] + m["node"].w for m in members]
            ys = [m["y"] for m in members] + [m["y"] + m["node"].h for m in members]
            cx0, cx1 = min(xs), max(xs)
            cw = cx1 - cx0
            top = min(ys)
            _, stroke, _ = PALETTE["evidence" if emph else "muted"]
            if emph:
                pad = 14
                by = top - 44
                bh = (max(ys) - min(ys)) + 44 + pad
                svg.shadow(cx0 - pad, by, cw + pad * 2, bh, radius=12)
                svg.rrect(cx0 - pad, by, cw + pad * 2, bh, "#F5EFE3", stroke,
                          radius=12, sw=2.2)
            # heading chip centred over the column
            chip_w = 16 + len(label) * 8.2 + 16
            chip_x = cx0 + (cw - chip_w) / 2
            svg.rrect(chip_x, top - 40, chip_w, 28, CREAM, stroke, radius=8, sw=1.3)
            svg.text(chip_x + chip_w / 2, top - 21, [label], size=14, weight=700,
                     color=CHILI if emph else stroke)

        # 2) edges — routed by our own port-aware orthogonal router (NOT dot's
        # splines), so each arrow leaves and enters a chosen side and turns with
        # clean horizontal-then-vertical elbows, never merging into a box border.
        for pts, spec in self._route_edges(gv):
            dashed = spec.kind == "dash"
            col = spec.color or (RAIL if dashed else MUTED)
            marker = spec.marker or ("arrow-rail" if dashed else "arrow")
            svg.polyline(pts, dashed=dashed, color=col, marker=marker, width=1.9)

        # 3) nodes
        for g in gv.values():
            _draw_node(svg, g)

        # 4) legend + caption
        if legend:
            lx, ly = _legend_slot(legend_pos, svg, gv, legend, pad_top)
            svg.legend(lx, ly, legend, title=legend_title)
        if caption:
            svg.caption(caption, x=pad_x)

        convert(svg.save(name))
        return svg

    def _lane_entry_sides(self, gv: dict) -> dict[int, set]:
        """For each lane, the set of sides {'l','r'} that edges enter from — i.e.
        an edge whose head is a lane member and whose tail sits to the left (or
        right) of that member. Used to keep the band from blocking those arrows."""
        out: dict[int, set] = {}
        member_of: dict[str, list] = {}
        for lane in self.lanes:
            for nid, g in gv.items():
                if g["node"].rank in lane.ranks:
                    member_of.setdefault(nid, []).append(lane)
        for e in self.edges:
            if e.kind == "invis":
                continue
            a, b = gv.get(e.tail), gv.get(e.head)
            if not a or not b:
                continue
            for lane in member_of.get(e.head, []):
                if e.tail in [n for n, gg in gv.items()
                              if gg["node"].rank in lane.ranks]:
                    continue  # intra-lane edge, ignore
                side = "l" if a["cx"] <= b["cx"] else "r"
                out.setdefault(id(lane), set()).add(side)
        return out

    # -- orthogonal edge routing ----------------------------------------
    def _route_edges(self, gv: dict) -> list[tuple[list[tuple[float, float]], GEdge]]:
        """Route every visible edge as a clean orthogonal polyline.

        For each edge we choose a tail side and a head side from the two boxes'
        relative positions and the layout direction, then build an L or Z route
        (horizontal-first for LR graphs, vertical-first for TB) that turns in the
        gutter between the boxes. Parallel edges sharing a side are fanned out
        along that side so they never overlap — the fix for the tangled fan-in
        into a packet and the "all arrows hidden on one border" defect.
        """
        # group edges by the (tail-side, head-side) they will use, so we can
        # distribute their attach points evenly along each shared side.
        routed: list[tuple[list[tuple[float, float]], GEdge]] = []
        # First decide sides for every drawable edge.
        plans: list[tuple[GEdge, dict, dict, str, str]] = []
        for e in self.edges:
            if e.kind == "invis":
                continue
            a, b = gv.get(e.tail), gv.get(e.head)
            if not a or not b:
                continue
            sa, sb = self._pick_sides(a, b, e)
            plans.append((e, a, b, sa, sb))

        # Fan-out: for each node+side, spread the attach fractions of all edges
        # touching it so multiple lines enter/leave at distinct points.
        tail_groups: dict[tuple[str, str], list[int]] = {}
        head_groups: dict[tuple[str, str], list[int]] = {}
        for i, (e, a, b, sa, sb) in enumerate(plans):
            tail_groups.setdefault((e.tail, sa), []).append(i)
            head_groups.setdefault((e.head, sb), []).append(i)
        tail_frac: dict[int, float] = {}
        head_frac: dict[int, float] = {}
        for (nid, side), idxs in tail_groups.items():
            self._spread(idxs, plans, gv, side, tail_frac, is_tail=True)
        for (nid, side), idxs in head_groups.items():
            self._spread(idxs, plans, gv, side, head_frac, is_tail=False)

        # Bus staggering: when several edges share a turn line (a fan-in to one
        # packet, a fan-out from one box), give each its own nested turn lane so
        # the perpendicular risers don't stack into a single floating line — the
        # Component-D "rails that stop in mid-air" defect.
        bus = self._assign_buses(plans, gv, head_groups, tail_groups,
                                 tail_frac, head_frac)

        for i, (e, a, b, sa, sb) in enumerate(plans):
            p1 = _edge_pt(a, sa, tail_frac.get(i, 0.5))
            p2 = _edge_pt(b, sb, head_frac.get(i, 0.5))
            pts = _ortho_route(p1, sa, p2, sb, a, b, bus.get(i))
            routed.append((pts, e))
        return routed

    def _assign_buses(self, plans, gv, head_groups, tail_groups,
                      tail_frac, head_frac) -> dict[int, float]:
        """Give each edge in a shared fan its own turn-lane coordinate, nested
        across the gutter between the two boxes and ordered so the L-routes don't
        cross. Fan-in (many edges into one head) is staggered by head; a fan-out
        that isn't also a fan-in is staggered by tail."""
        bus: dict[int, float] = {}

        def stagger(idxs, anchor_frac, is_head):
            # keep only same-orientation horizontal or vertical routes
            hz = [i for i in idxs if plans[i][3] in "lr" and plans[i][4] in "lr"]
            vt = [i for i in idxs if plans[i][3] in "tb" and plans[i][4] in "tb"]
            for group, axis in ((hz, "x"), (vt, "y")):
                if len(group) < 2:
                    continue
                order = sorted(group, key=lambda i: anchor_frac.get(i, 0.5))
                n = len(order)
                for rank, i in enumerate(order):
                    e, a, b, sa, sb = plans[i]
                    if axis == "x":
                        p1 = a["x"] + a["node"].w if sa == "r" else a["x"]
                        p2 = b["x"] if sb == "l" else b["x"] + b["node"].w
                    else:
                        p1 = a["y"] + a["node"].h if sa == "b" else a["y"]
                        p2 = b["y"] if sb == "t" else b["y"] + b["node"].h
                    lo, hi = sorted((p1, p2))
                    lo, hi = lo + 14, hi - 14
                    if hi <= lo:
                        continue
                    f = 0.5 if n == 1 else rank / (n - 1)
                    bus[i] = lo + (hi - lo) * (0.30 + 0.40 * f)

        for (nid, side), idxs in head_groups.items():
            if len(idxs) > 1:
                stagger(idxs, tail_frac, is_head=True)
        for (nid, side), idxs in tail_groups.items():
            # only stagger fan-outs whose edges weren't already bussed by head
            todo = [i for i in idxs if i not in bus]
            if len(todo) > 1:
                stagger(todo, head_frac, is_head=False)
        return bus

    def _spread(self, idxs, plans, gv, side, out, is_tail):
        """Assign evenly-spaced fractions along a shared side, ordered so lines
        don't cross: sort by the position of the *other* endpoint along the axis
        parallel to the side."""
        def key(i):
            e, a, b, sa, sb = plans[i]
            other = b if is_tail else a
            return other["cy"] if side in ("l", "r") else other["cx"]
        order = sorted(idxs, key=key)
        n = len(order)
        # keep attach points inside the middle 70% of the side
        for rank, i in enumerate(order):
            frac = 0.5 if n == 1 else 0.15 + 0.70 * rank / (n - 1)
            out[i] = frac

    def _pick_sides(self, a, b, e: GEdge) -> tuple[str, str]:
        """Choose (tail_side, head_side) from geometry and layout direction.

        Honour explicit ports when given; otherwise prefer the primary flow
        direction (L->R for LR graphs, T->B for TB), and fall back to a vertical
        hop for same-rank or backward edges so the elbow turns in open space.
        """
        if e.tailport or e.headport:
            return (e.tailport or "r", e.headport or "l")
        dx = b["cx"] - a["cx"]
        dy = b["cy"] - a["cy"]
        horizontal = self.rankdir in ("LR", "RL")
        if horizontal:
            if abs(dx) >= a["node"].w * 0.35:      # clearly to one side
                return ("r", "l") if dx > 0 else ("l", "r")
            # nearly stacked vertically (same rank / feeder): go top<->bottom
            return ("b", "t") if dy > 0 else ("t", "b")
        else:  # TB / BT
            if abs(dy) >= a["node"].h * 0.35:
                return ("b", "t") if dy > 0 else ("t", "b")
            return ("r", "l") if dx > 0 else ("l", "r")


# --- helpers ----------------------------------------------------------------
def _edge_pt(g: dict, side: str, frac: float) -> tuple[float, float]:
    """A point on box `g`'s edge: side in {t,b,l,r}, frac along it (0..1)."""
    x, y, w, h = g["x"], g["y"], g["node"].w, g["node"].h
    if side == "t":
        return (x + w * frac, y)
    if side == "b":
        return (x + w * frac, y + h)
    if side == "l":
        return (x, y + h * frac)
    return (x + w, y + h * frac)   # r


def _ortho_route(p1, sa, p2, sb, a, b, bus=None):
    """Build an orthogonal polyline from p1 (leaving side sa) to p2 (entering
    side sb). The line first steps a short stub straight out of each box along
    its side normal, then turns once (L) or twice (Z) in the gutter between the
    boxes — so it always leaves/enters perpendicular to the border and never
    grazes it. This is the "horizontal first, then vertical" behaviour the
    annotations asked for. `bus` pins the shared turn coordinate (x for
    horizontal routes, y for vertical) so fanned edges nest in distinct lanes."""
    x1, y1 = p1
    x2, y2 = p2
    hz = {"l": (-1, 0), "r": (1, 0), "t": (0, -1), "b": (0, 1)}
    ax, ay = hz[sa]
    bx, by = hz[sb]
    # stub endpoints just outside each box
    STUB = 16
    s1 = (x1 + ax * STUB, y1 + ay * STUB)
    s2 = (x2 + bx * STUB, y2 + by * STUB)

    pts = [p1, s1]
    if sa in "lr" and sb in "lr":
        # both horizontal: meet at a vertical bus, single vertical run
        mx = bus if bus is not None else (s1[0] + s2[0]) / 2
        pts += [(mx, s1[1]), (mx, s2[1])]
    elif sa in "tb" and sb in "tb":
        my = bus if bus is not None else (s1[1] + s2[1]) / 2
        pts += [(s1[0], my), (s2[0], my)]
    else:
        # perpendicular sides: one corner. Corner takes the horizontal from the
        # side that leaves horizontally and the vertical from the other.
        if sa in "lr":
            pts.append((s2[0], s1[1]))
        else:
            pts.append((s1[0], s2[1]))
    pts += [s2, p2]
    return _dedupe_collinear(pts)


def _dedupe_collinear(pts):
    """Drop duplicate and collinear interior points for a crisp polyline."""
    out = []
    for p in pts:
        if out and abs(p[0] - out[-1][0]) < 0.5 and abs(p[1] - out[-1][1]) < 0.5:
            continue
        out.append(p)
    clean = []
    for p in out:
        if len(clean) >= 2:
            u, v = clean[-2], clean[-1]
            if (abs(u[0] - v[0]) < 0.5 and abs(v[0] - p[0]) < 0.5) or \
               (abs(u[1] - v[1]) < 0.5 and abs(v[1] - p[1]) < 0.5):
                clean[-1] = p
                continue
        clean.append(p)
    return clean
def _edge_points(e: dict) -> list[tuple[float, float]]:
    """Flatten dot's ortho spline control points into a clean polyline."""
    raw: list[tuple[float, float]] = []
    for op in e.get("_draw_", []):
        if op.get("op") == "b":
            raw.extend((float(p[0]), float(p[1])) for p in op["points"])
    # dedupe consecutive near-identical points, then drop collinear midpoints
    dedup: list[tuple[float, float]] = []
    for p in raw:
        if not dedup or abs(p[0] - dedup[-1][0]) > 0.4 or abs(p[1] - dedup[-1][1]) > 0.4:
            dedup.append(p)
    out: list[tuple[float, float]] = []
    for p in dedup:
        if len(out) >= 2:
            a, b = out[-2], out[-1]
            # collinear if the turn is negligible on both axes
            if (abs(a[0] - b[0]) < 0.4 and abs(b[0] - p[0]) < 0.4) or \
               (abs(a[1] - b[1]) < 0.4 and abs(b[1] - p[1]) < 0.4):
                out[-1] = p
                continue
        out.append(p)
    return out


def _draw_node(svg: SVG, g: dict) -> None:
    nd, x, y = g["node"], g["x"], g["y"]
    if nd.kind == "packet":
        svg.packet(x, y, nd.w, nd.h, nd.title, nd.body, nd.palette,
                   title_size=nd.title_size, body_size=nd.body_size)
    elif nd.kind == "terminal":
        svg.terminal(x, y, nd.w, nd.h, nd.title, nd.body or None, nd.palette,
                     title_size=nd.title_size + 3, body_size=nd.body_size + 2)
    elif nd.kind == "solid":
        svg.solidbox(x, y, nd.w, nd.h, nd.title, nd.body or None, nd.palette,
                     title_size=nd.title_size, body_size=nd.body_size)
    else:  # card
        svg.card(x, y, nd.w, nd.h, nd.title, nd.body or None, nd.palette,
                 title_size=nd.title_size, body_size=nd.body_size, wrapdiv=8)


def _legend_slot(pos, svg, gv, items, top):
    """Pick a legend origin. Top-anchored slots sit in the reserved band below
    the title band and above the graph (`top`), so the legend never overlaps
    the serif title nor the first row of nodes."""
    lw = 250
    lh = 28 + 34 + len(items) * 26
    ty = max(96, top - lh - 16)
    if isinstance(pos, tuple):
        return pos
    if pos == "tr" or pos == "auto":
        return (svg.width - lw - 40, ty)
    if pos == "tl":
        return (40, ty)
    if pos == "br":
        return (svg.width - lw - 40, svg.height - lh - 40)
    return (40, svg.height - lh - 40)
