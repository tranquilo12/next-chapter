#!/usr/bin/env python3
"""Shared editorial diagram kit for the next-chapter reports.

Both diagram generators (`generate_main_diagrams.py`,
`generate_precursor_diagrams.py`) build fixed-layout vector figures by hand and
convert them to PDF via rsvg-convert, then flatten text to paths so the report
embeds only its real body fonts (see `flatten-pdf.sh`). This module holds the
one visual language they share so the figures look like they belong inside the
document rather than like generic web flowcharts:

- a warm CREAM canvas that matches the document ground (not stark white);
- a categorical PALETTE re-warmed to sit on cream, keeping the document's
  semantic lane hues (`pdf-header.tex` laneCommercial…laneEvidence);
- serif display titles (Libertinus) in the document's chili, echoing section
  headings; humanist-sans body labels;
- one card system with a consistent stroke/radius, a category colour spine, and
  a *vector* offset-shadow for depth (no blur filter — cairo would rasterise it
  and Ghostscript's -dNoOutputFonts flatten would muddy it);
- clean orthogonal connectors that anchor on card edges, so a line never runs
  through a box.

Run this module directly to emit `docs/diagram-assets/_kit-swatches.(svg|pdf)`,
a reference sheet of every palette card, the shadow, a legend, and sample
connectors — the fastest way to judge the language on a real render.
"""

from __future__ import annotations

import html
import subprocess
from pathlib import Path

from text_metrics import advance, wrap_to_width, max_advance
from palette import LANES, PALETTES

OUT = Path("docs/diagram-assets")

# --- Typography -------------------------------------------------------------
# Text is flattened to vector paths after conversion, so naming the document's
# real families here is free: a provisioned machine renders diagram titles in
# the same Libertinus faces as the body, and the report embeds none of them.
# Helvetica/Arial are the portable fallbacks on an unprovisioned box.
FONT_SANS = "Libertinus Sans, TeX Gyre Heros, Helvetica Neue, Helvetica, Arial, sans-serif"
FONT_SERIF = "Libertinus Serif, Libertinus Display, TeX Gyre Pagella, Palatino, Georgia, serif"

# --- Document colours (mirror pandoc/pdf-header.tex nc* palette) ----------
CREAM = "#FBF7F0"        # warm document ground (canvas)
CARD = "#FFFDF9"         # warm near-white card face (lifts off cream)
CHILI = PALETTES["default"]["chrome"]["dark"]        # deep chili — diagram titles (matches ncDark headings)
PAPRIKA = PALETTES["default"]["chrome"]["primary"]      # paprika red (ncPrimary)
SAFFRON = PALETTES["default"]["chrome"]["accent"]      # saffron / turmeric (ncAccent)
INK = PALETTES["default"]["chrome"]["ink"]          # neutral-cool charcoal (body text)
MUTED = PALETTES["default"]["chrome"]["muted"]        # muted brown (asides, subtitles, captions)
RULE = PALETTES["default"]["chrome"]["rule"]         # neutral taupe rule
RAIL = "#8A7A66"         # dashed evidence-handoff rail (warm taupe)

# --- Categorical palette: (fill, stroke, ink) per semantic role --------------
# Strokes keep the document's lane identity (pdf-header.tex:196-202); fills are
# warm, low-chroma tints chosen to read on the cream canvas; inks are dark,
# warm-leaning label colours for title text on a tinted fill.
PALETTE = {
    "commercial":  ("#DEE4F0", "#2B5CC4", "#233A63"),  # blue — promise / money
    "regulatory":  ("#DDE8D6", "#3F7A3A", "#2B4726"),  # green — permission
    "execution":   ("#F6E6C6", LANES["execution"], "#6E3D12"),  # amber — operational truth
    "logistics":   ("#E7DEEE", "#6D4AA8", "#3E2E62"),  # plum — movement
    "asset":       ("#F3DAD2", "#B23A2A", CHILI),  # red — asset / support
    "procurement": ("#D9E6EA", "#2C6E88", "#234C5C"),  # teal — settlement
    "evidence":    ("#ECE6DB", MUTED, "#3A3128"),  # taupe — evidence / neutral
    "agent":       ("#DDE8D6", "#3F7A3A", "#2B4726"),  # green — agent plane
    "record":      ("#F3DAD2", "#B23A2A", CHILI),  # red — systems of record
    "muted":       ("#F1ECE2", "#A2937E", MUTED),  # neutral taupe
    "workflow":    ("#F6E6C6", LANES["execution"], "#6E3D12"),  # amber — human workflow
    "decision":    ("#DDE8D6", "#3F7A3A", "#2B4726"),  # green — decision packet
}


def _n(v: float) -> str:
    """Format a coordinate: drop the trailing .0 so integers stay clean."""
    return f"{v:.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


# --- content-driven box sizing ----------------------------------------------
# Per-kind text insets: (pad_left+right, title baseline, gap title->body, pad
# below body). These mirror the offsets each draw method uses so the computed
# box exactly contains its text with balanced margins — no more hand-guessed
# w/h constants that leave one box gaping and another cramped.
_KIND_INSET = {
    #          side  top   gap   bottom  centred?
    "card":     (44,  30,   1.55, 20,    False),
    "solid":    (30,  28,   1.50, 18,    True),
    "packet":   (34,  26,   1.00, 24,    True),   # body sits below a 38px band
    "terminal": (36,  34,   1.40, 22,    True),
    "plain":    (30,  28,   1.50, 18,    True),
}


def natural_size(title, body=None, title_size=16, body_size=12, kind="card",
                 min_w=150, max_w=340, min_h=56):
    """Size a box to its content: wrap the body to fit within max_w, then take
    the box width from the widest of (title, wrapped body lines) plus insets,
    and the height from the real line count. Returns (w, h, wrapped_lines).

    This is the single source of truth for box dimensions — the generators pass
    text and get a box that is neither too wide (Connectivity's old 210px of air)
    nor too narrow (a title clipped to two lines). Tufte: boxes earn their ink.
    """
    side, top, gap, bottom, centred = _KIND_INSET.get(kind, _KIND_INSET["card"])
    tfont = FONT_SERIF if kind == "packet" else FONT_SANS
    tw = advance(title, title_size, tfont, 700)
    # First pass: wrap body to the max content width, then shrink the box to the
    # widest line actually produced (so short bodies don't inflate the box).
    body = body or []
    content_max = max_w - side
    wrapped: list[str] = []
    for line in body:
        wrapped.extend(wrap_to_width(line, body_size, content_max, FONT_SANS, 500))
    bw = max_advance(wrapped, body_size, FONT_SANS, 500) if wrapped else 0.0
    w = max(min_w, min(max_w, max(tw, bw) + side))
    # height: title block + one line per wrapped body line + bottom pad
    body_lh = int(body_size * 1.34)
    band = 38 if kind == "packet" else 0
    text_h = top + band + (int(title_size * gap) if wrapped else 0) \
        + max(0, len(wrapped) - 1) * body_lh + bottom
    h = max(min_h, text_h)
    return round(w), round(h), wrapped


class SVG:
    """A canvas of hand-placed editorial primitives over the cream ground."""

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.parts: list[str] = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">',
            "<defs>",
            # Arrowheads: warm ink for the primary path, teal for evidence edges.
            self._marker("arrow", MUTED),
            self._marker("arrow-ink", INK),
            self._marker("arrow-ev", "#2C6E88"),
            self._marker("arrow-rail", RAIL),
            "</defs>",
            # Warm document ground, with a hairline frame so the figure reads as
            # a deliberate plate rather than floating art.
            f'<rect x="0" y="0" width="{width}" height="{height}" fill="{CREAM}"/>',
            f'<rect x="1.5" y="1.5" width="{width - 3}" height="{height - 3}" rx="10" '
            f'fill="none" stroke="{RULE}" stroke-width="1.4" opacity="0.6"/>',
        ]

    @staticmethod
    def _marker(mid: str, color: str) -> str:
        return (
            f'<marker id="{mid}" markerWidth="9" markerHeight="9" refX="7.4" refY="3" '
            f'orient="auto" markerUnits="strokeWidth">'
            f'<path d="M0,0 L0,6 L8,3 z" fill="{color}"/></marker>'
        )

    # ---- geometry primitives ----------------------------------------------
    def rrect(self, x, y, w, h, fill, stroke, radius=8, sw=2.0, opacity=1.0, dash=None):
        op = f' opacity="{opacity}"' if opacity != 1.0 else ""
        da = f' stroke-dasharray="{dash}"' if dash else ""
        st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ' stroke="none"'
        self.parts.append(
            f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}" rx="{radius}" '
            f'fill="{fill}"{st}{da}{op}/>'
        )

    def shadow(self, x, y, w, h, radius=8):
        """Vector soft shadow: stacked translucent offset rects, light-from-top.

        No SVG blur filter — cairo would rasterise it and the gs flatten would
        smear it. Three decreasing-opacity layers fake a penumbra and survive
        text->path flattening as clean vector fills.
        """
        for dy, op in ((5.0, 0.05), (3.0, 0.07), (1.5, 0.09)):
            self.rrect(x + 0.5, y + dy, w, h, INK, None, radius=radius, opacity=op)

    def line(self, x1, y1, x2, y2, dashed=False, color=MUTED, width=2.2, arrow=True,
             marker="arrow"):
        dash = ' stroke-dasharray="6 6"' if dashed else ""
        mk = f' marker-end="url(#{marker})"' if arrow else ""
        self.parts.append(
            f'<path d="M{_n(x1)},{_n(y1)} L{_n(x2)},{_n(y2)}" fill="none" '
            f'stroke="{color}" stroke-width="{width}" stroke-linecap="round"{mk}{dash}/>'
        )

    def polyline(self, points, dashed=False, color=MUTED, width=2.2, arrow=True,
                 marker="arrow"):
        dash = ' stroke-dasharray="6 6"' if dashed else ""
        mk = f' marker-end="url(#{marker})"' if arrow else ""
        coords = " ".join(f"{_n(x)},{_n(y)}" for x, y in points)
        self.parts.append(
            f'<polyline points="{coords}" fill="none" stroke="{color}" '
            f'stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"{mk}{dash}/>'
        )

    def curve(self, x1, y1, x2, y2, lift=0, dashed=False, color=MUTED, width=2.1, arrow=True):
        mx = (x1 + x2) / 2
        dash = ' stroke-dasharray="6 6"' if dashed else ""
        mk = ' marker-end="url(#arrow)"' if arrow else ""
        self.parts.append(
            f'<path d="M{_n(x1)},{_n(y1)} C{_n(mx)},{_n(y1 + lift)} {_n(mx)},{_n(y2 + lift)} '
            f'{_n(x2)},{_n(y2)}" fill="none" stroke="{color}" stroke-width="{width}"{mk}{dash}/>'
        )

    def text(self, x, y, lines, size=17, weight=600, color=INK, anchor="middle",
             line_height=None, italic=False, font=FONT_SANS, spacing=None):
        lh = line_height or int(size * 1.32)
        style = "font-style:italic;" if italic else ""
        if spacing:
            style += f"letter-spacing:{spacing}px;"
        self.parts.append(
            f'<text x="{_n(x)}" y="{_n(y)}" text-anchor="{anchor}" font-family="{font}" '
            f'font-size="{size}" font-weight="{weight}" fill="{color}" style="{style}">'
        )
        for i, line in enumerate(lines):
            dy = 0 if i == 0 else lh
            self.parts.append(f'<tspan x="{_n(x)}" dy="{dy}">{html.escape(line)}</tspan>')
        self.parts.append("</text>")

    # ---- composite editorial components -----------------------------------
    def title_block(self, x, title, subtitle=None, y1=54, y2=88):
        """Serif chili display title + muted italic subtitle — echoes headings."""
        self.text(x, y1, [title], size=30, weight=700, anchor="start", color=CHILI,
                  font=FONT_SERIF, spacing=0.2)
        # A short saffron rule under the title ties it to the document's accents.
        self.parts.append(
            f'<rect x="{_n(x)}" y="{_n(y1 + 12)}" width="54" height="3" rx="1.5" fill="{SAFFRON}"/>'
        )
        if subtitle:
            self.text(x, y2, [subtitle], size=17, weight=500, anchor="start",
                      color=MUTED, italic=True)

    def card(self, x, y, w, h, title, lines=None, palette="muted", title_size=18,
             body_size=14, radius=7, wrapdiv=9, shadow=True):
        """Warm card: shadow, near-white face, category spine, title + body."""
        fill, stroke, tink = PALETTE[palette]
        if shadow:
            self.shadow(x, y, w, h, radius=radius)
        self.rrect(x, y, w, h, CARD, stroke, radius=radius, sw=2.0)
        # Category colour spine on the left, clipped to the rounded corner.
        self.parts.append(
            f'<path d="M{_n(x + radius)},{_n(y)} L{_n(x + radius)},{_n(y + h)} '
            f'L{_n(x + 8)},{_n(y + h)} Q{_n(x)},{_n(y + h)} {_n(x)},{_n(y + h - radius)} '
            f'L{_n(x)},{_n(y + radius)} Q{_n(x)},{_n(y)} {_n(x + 8)},{_n(y)} Z" '
            f'fill="{stroke}" opacity="0.95"/>'
        )
        self.text(x + 22, y + 30, [title], size=title_size, weight=700, color=tink,
                  anchor="start")
        if lines:
            wrapped: list[str] = []
            for line in lines:
                wrapped.extend(wrap_to_width(line, body_size, w - 42, FONT_SANS, 500))
            self.text(x + 22, y + 30 + int(title_size * 1.55), wrapped,
                      size=body_size, weight=500, color=MUTED, anchor="start")
        return self._node(x, y, w, h)

    def solidbox(self, x, y, w, h, title, lines=None, palette="muted", title_size=17,
                 body_size=13, radius=7, wrapdiv=10, shadow=True):
        """Tinted-fill box (centred title) for lane chips and compact nodes."""
        fill, stroke, tink = PALETTE[palette]
        if shadow:
            self.shadow(x, y, w, h, radius=radius)
        self.rrect(x, y, w, h, fill, stroke, radius=radius, sw=2.0)
        self.text(x + w / 2, y + 28, [title], size=title_size, weight=700, color=tink)
        if lines:
            wrapped: list[str] = []
            for line in lines:
                wrapped.extend(wrap_to_width(line, body_size, w - 28, FONT_SANS, 500))
            self.text(x + w / 2, y + 28 + int(title_size * 1.5), wrapped,
                      size=body_size, weight=500, color=MUTED)
        return self._node(x, y, w, h)

    def terminal(self, x, y, w, h, title, lines=None, palette="evidence",
                 title_size=19, body_size=14, radius=10):
        """A prominent convergence node — heavier stroke, tinted fill, shadow."""
        fill, stroke, tink = PALETTE[palette]
        self.shadow(x, y, w, h, radius=radius)
        self.rrect(x, y, w, h, fill, stroke, radius=radius, sw=3.0)
        self.text(x + w / 2, y + 34, [title], size=title_size, weight=700, color=tink)
        if lines:
            self.text(x + w / 2, y + 34 + int(title_size * 1.4), lines, size=body_size,
                      weight=500, color=MUTED, line_height=int(body_size * 1.35))
        return self._node(x, y, w, h)

    def packet(self, x, y, w, h, title, lines, palette="decision", title_size=17,
               body_size=13):
        """The header-banded packet box (decision packet / event ledger)."""
        fill, stroke, tink = PALETTE[palette]
        radius = 11
        band = 38
        self.shadow(x, y, w, h, radius=radius)
        self.rrect(x, y, w, h, CARD, stroke, radius=radius, sw=3.0)
        # Coloured header band with a flat bottom edge.
        self.parts.append(
            f'<path d="M{_n(x)},{_n(y + radius)} Q{_n(x)},{_n(y)} {_n(x + radius)},{_n(y)} '
            f'L{_n(x + w - radius)},{_n(y)} Q{_n(x + w)},{_n(y)} {_n(x + w)},{_n(y + radius)} '
            f'L{_n(x + w)},{_n(y + band)} L{_n(x)},{_n(y + band)} Z" fill="{fill}"/>'
        )
        self.parts.append(
            f'<line x1="{_n(x)}" y1="{_n(y + band)}" x2="{_n(x + w)}" y2="{_n(y + band)}" '
            f'stroke="{stroke}" stroke-width="1.6"/>'
        )
        self.text(x + w / 2, y + 26, [title], size=title_size, weight=700, color=tink,
                  spacing=0.4)
        self.text(x + w / 2, y + band + 26, lines, size=body_size, weight=550,
                  color=INK, line_height=int(body_size * 1.42))
        return self._node(x, y, w, h)

    def pill(self, x, y, w, h, text, palette="muted"):
        fill, stroke, tink = PALETTE[palette]
        self.rrect(x, y, w, h, fill, stroke, radius=h // 2, sw=1.8)
        self.text(x + w / 2, y + h / 2 + 5, [text], size=14, weight=700, color=tink)
        return self._node(x, y, w, h)

    def lane(self, x, y, w, h, label, palette, label_lines=None):
        """A translucent lane band with an optional single left-gutter label.

        Pass an empty label (and no label_lines) to draw just the band — used
        when the caller places its own label in a dedicated gutter.
        """
        fill, stroke, tink = PALETTE[palette]
        self.rrect(x, y, w, h, fill, stroke, radius=10, sw=1.3, opacity=0.35)
        if label or label_lines:
            self.text(x + 18, y + 34, label_lines or [label], size=16, weight=700,
                      color=stroke, anchor="start", line_height=19)

    def legend(self, x, y, items, title="Legend", cols=1):
        """Small reference block: line-style rows + optional category swatches.

        `items` = list of ('line'|'dash'|'swatch', color, label). Encodes what
        the marks mean once, so captions don't have to repeat it.
        """
        pad = 14
        row_h = 26
        rows = (len(items) + cols - 1) // cols
        w = 250 if cols == 1 else 250 * cols
        h = pad * 2 + 20 + rows * row_h
        self.shadow(x, y, w, h, radius=8)
        self.rrect(x, y, w, h, CARD, RULE, radius=8, sw=1.3)
        self.text(x + pad, y + pad + 12, [title], size=13, weight=700, color=MUTED,
                  anchor="start", spacing=0.6)
        for i, (kind, color, label) in enumerate(items):
            ry = y + pad + 20 + 16 + (i % rows) * row_h
            rx = x + pad + (i // rows) * 250
            if kind == "swatch":
                self.rrect(rx, ry - 11, 26, 16, color, color, radius=4, sw=0)
            elif kind == "dash":
                self.line(rx, ry - 3, rx + 30, ry - 3, dashed=True, color=color,
                          width=2.2, arrow=False)
            else:  # solid line
                self.line(rx, ry - 3, rx + 30, ry - 3, color=color, width=2.4,
                          arrow=False)
            self.text(rx + 38, ry + 1, [label], size=13, weight=600, color=INK,
                      anchor="start")
        return self._node(x, y, w, h)

    def caption(self, text, x=46):
        """One interpretive sentence, bottom-left, muted italic."""
        self.text(x, self.height - 26, [text], size=15, weight=500, anchor="start",
                  color=MUTED, italic=True)

    # ---- node helpers / connector anchors ---------------------------------
    @staticmethod
    def _node(x, y, w, h):
        return dict(x=x, y=y, w=w, h=h, cx=x + w / 2, cy=y + h / 2,
                    top=y, bot=y + h, left=x, right=x + w, midy=y + h / 2)

    @staticmethod
    def anchor(node, side, frac=0.5):
        """A point on a card edge: side in {'t','b','l','r'}, frac along it."""
        if side == "t":
            return (node["left"] + node["w"] * frac, node["top"])
        if side == "b":
            return (node["left"] + node["w"] * frac, node["bot"])
        if side == "l":
            return (node["left"], node["top"] + node["h"] * frac)
        return (node["right"], node["top"] + node["h"] * frac)

    def connect(self, a, sa, b, sb, kind="solid", color=None, frac_a=0.5, frac_b=0.5,
                bus=None):
        """Orthogonal edge anchored on both card edges — never through a box.

        kind: 'solid' (primary path) or 'dash' (evidence handoff). `bus` pins the
        elbow's shared coordinate (x for vertical routes, y for horizontal).
        """
        dashed = kind == "dash"
        col = color or (RAIL if dashed else MUTED)
        marker = "arrow-rail" if dashed else "arrow"
        p1 = self.anchor(a, sa, frac_a)
        p2 = self.anchor(b, sb, frac_b)
        pts = [p1]
        if sa in "lr" and sb in "lr":                 # horizontal-to-horizontal
            mx = bus if bus is not None else (p1[0] + p2[0]) / 2
            pts += [(mx, p1[1]), (mx, p2[1])]
        elif sa in "tb" and sb in "tb":               # vertical-to-vertical
            my = bus if bus is not None else (p1[1] + p2[1]) / 2
            pts += [(p1[0], my), (p2[0], my)]
        else:                                          # L-shaped
            if sa in "tb":
                pts.append((p1[0], p2[1]))
            else:
                pts.append((p2[0], p1[1]))
        pts.append(p2)
        self.polyline(pts, dashed=dashed, color=col, marker=marker, width=2.2)

    def save(self, name: str) -> Path:
        self.parts.append("</svg>")
        OUT.mkdir(parents=True, exist_ok=True)
        path = OUT / f"{name}.svg"
        path.write_text("\n".join(self.parts), encoding="utf-8")
        return path


_FLATTEN = Path(__file__).resolve().parent / "flatten-pdf.sh"


def convert(svg_path: Path) -> None:
    """SVG -> PDF (rsvg-convert), then flatten text to vector paths.

    Flattening means the report embeds only its real body fonts, not one Arial
    subset + one empty Type 3 space glyph per asset; the diagram's label text
    lives in the figure's alt text. No-op if Ghostscript is absent.
    """
    pdf_path = svg_path.with_suffix(".pdf")
    subprocess.run(["rsvg-convert", "-f", "pdf", "-o", str(pdf_path), str(svg_path)], check=True)
    subprocess.run(["bash", str(_FLATTEN), str(pdf_path)], check=True)


# ---------------------------------------------------------------------------
# Reference swatch sheet — run this module directly to eyeball the language.
# ---------------------------------------------------------------------------
def _swatch_sheet() -> None:
    svg = SVG(1180, 760)
    svg.title_block(46, "Diagram design language",
                    "Warm editorial kit — palette, depth, connectors, and legend on the cream ground.")
    order = ["commercial", "regulatory", "execution", "logistics", "asset",
             "procurement", "evidence", "workflow"]
    x0, y0, cw, ch, gx, gy = 46, 130, 250, 96, 24, 24
    nodes = []
    for i, key in enumerate(order):
        col, row = i % 4, i // 4
        x = x0 + col * (cw + gx)
        y = y0 + row * (ch + gy)
        nodes.append(svg.card(x, y, cw, ch, key.capitalize(),
                              ["sample body label for legibility"], key))
    # A packet + terminal to show the elevated variants.
    svg.packet(46, 372, 360, 130, "DECISION PACKET",
               ["recommendation, confidence, effect,", "authority route"], "decision")
    svg.terminal(440, 372, 360, 130, "Operational event ledger",
                 ["milestone facts, not screenshots"], "evidence")
    # Sample connectors between two cards.
    svg.connect(nodes[0], "b", nodes[4], "t", kind="solid")
    svg.connect(nodes[1], "b", nodes[5], "t", kind="dash")
    # Legend.
    svg.legend(834, 372, [
        ("line", MUTED, "Primary path"),
        ("dash", RAIL, "Evidence handoff"),
        ("swatch", PALETTE["evidence"][1], "Category = colour"),
    ], title="How to read")
    svg.caption("If this sheet reads as warm, layered, and legible, the language is right.")
    convert(svg.save("_kit-swatches"))
    print("Wrote docs/diagram-assets/_kit-swatches.{svg,pdf}")


if __name__ == "__main__":
    _swatch_sheet()
