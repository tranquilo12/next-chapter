#!/usr/bin/env python3
"""Graph data and semantic palette for explicit-layout report diagrams.

Authors declare nodes, directed edges, and optional swim-lane groupings here,
then pass an explicit `Layout` from `diagram_layout.py` to `Graph.render()`.
The shared renderer measures real Libertinus glyph boxes and emits identical
geometry to TikZ/PDF and SVG (see docs/DIAGRAM-LAYOUT.md).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from palette import LANES, PALETTES

OUT = Path("fixtures/diagram-assets")

CHILI = PALETTES["default"]["chrome"]["dark"]
MUTED = PALETTES["default"]["chrome"]["muted"]
RAIL = "#8A7A66"

# Semantic category palette: (unused_fill, stroke, ink) per role.
# diagram_layout.py reads the ink entry for category headings and maps stroke
# entries for workflow / procurement edges to diagram connector roles.
PALETTE = {
    "commercial":  (None, "#2B5CC4", "#233A63"),
    "regulatory":  (None, "#3F7A3A", "#2B4726"),
    "execution":   (None, LANES["execution"], "#6E3D12"),
    "logistics":   (None, "#6D4AA8", "#3E2E62"),
    "asset":       (None, "#B23A2A", CHILI),
    "procurement": (None, "#2C6E88", "#234C5C"),
    "evidence":    (None, MUTED, "#3A3128"),
    "agent":       (None, "#3F7A3A", "#2B4726"),
    "record":      (None, "#B23A2A", CHILI),
    "muted":       (None, "#A2937E", MUTED),
    "workflow":    (None, LANES["execution"], "#6E3D12"),
    "decision":    (None, "#3F7A3A", "#2B4726"),
}


@dataclass
class GNode:
    id: str
    title: str
    body: list[str] = field(default_factory=list)
    palette: str = "muted"
    kind: str = "card"          # card | packet | terminal | solid | plain
    w: float | None = None
    h: float | None = None
    rank: str | None = None
    title_size: int = 16
    body_size: int = 12
    min_w: float = 150
    max_w: float = 340


@dataclass
class GEdge:
    tail: str
    head: str
    kind: str = "solid"         # solid | dash | invis
    color: str | None = None
    marker: str | None = None
    tailport: str | None = None
    headport: str | None = None
    constraint: bool = True


@dataclass
class GLane:
    ranks: list[str]
    label: str
    palette: str
    emphasis: bool = False
    span: str = "hug"


class Graph:
    """Directed graph specification rendered through `diagram_layout.render_fixed`."""

    def __init__(self, rankdir="LR", nodesep=0.5, ranksep=0.9):
        self.rankdir = rankdir
        self.nodesep = nodesep
        self.ranksep = ranksep
        self.nodes: dict[str, GNode] = {}
        self.edges: list[GEdge] = []
        self.lanes: list[GLane] = []
        self.heads: list[tuple[str, str, bool]] = []

    def node(self, node: GNode) -> GNode:
        self.nodes[node.id] = node
        return node

    def edge(self, tail, head, **kw) -> None:
        self.edges.append(GEdge(tail, head, **kw))

    def lane(self, ranks, label, palette, emphasis=False, span="hug") -> None:
        self.lanes.append(GLane(ranks, label, palette, emphasis, span))

    def col_head(self, rank, label, emphasis=False) -> None:
        self.heads.append((rank, label, emphasis))

    def order_lanes(self, rep_ids) -> None:
        for a, b in zip(rep_ids, rep_ids[1:]):
            self.edges.append(GEdge(a, b, kind="invis"))

    def render(self, name, title, subtitle=None, legend=None, caption=None,
               pad_x=46, pad_top=118, pad_bottom=64, legend_pos="auto",
               legend_title="How to read", layout=None, output_dir=None):
        if layout is None:
            raise ValueError(
                f"Graph.render({name!r}) requires an explicit Layout; "
                "the legacy Graphviz dot fallback has been retired (see docs/DIAGRAM-LAYOUT.md)."
            )
        from diagram_layout import render_fixed
        return render_fixed(self, name, title, subtitle, caption, layout, output_dir or OUT, legend)
