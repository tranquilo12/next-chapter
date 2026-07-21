#!/usr/bin/env python3
"""Static glyph-advance metrics for sizing diagram boxes to their content.

Diagram text is flattened to vector paths after conversion (see flatten-pdf.sh),
so the report embeds none of these fonts — which means we only need advance
widths *accurate enough* to size a box, not the actual outlines. The render
machine resolves the label cascade to Helvetica / TeX Gyre Heros (sans) and
Palatino (serif); both are metric-compatible with the Adobe base-35 AFM tables
baked in below, so these widths hold on any machine with zero runtime font
dependency (no fontconfig, no fonttools at generate time).

Widths are in 1/1000 em (the AFM unit); `advance(text, size)` returns points.
Tables cover printable ASCII 32..126; anything outside falls back to the width
of a lowercase 'n' so an exotic glyph never under-sizes a box.
"""

from __future__ import annotations

# Adobe AFM advance widths, chr 32..126, in 1/1000 em.
# Extracted from matplotlib's bundled phvr8a/phvb8a/pplb8a (Helvetica R/B,
# Palatino Bold) — Helvetica is metric-compatible with TeX Gyre Heros / Arial.
_HELV_R = [278, 278, 355, 556, 556, 889, 667, 222, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 222, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]
_HELV_B = [278, 333, 474, 556, 556, 889, 722, 278, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611, 975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556, 278, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611, 611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584]
_PPL_B = [250, 278, 402, 500, 500, 889, 833, 278, 333, 333, 444, 606, 250, 333, 250, 296, 500, 500, 500, 500, 500, 500, 500, 500, 500, 500, 250, 250, 606, 606, 606, 444, 747, 778, 667, 722, 833, 611, 556, 833, 833, 389, 389, 778, 611, 1000, 833, 833, 611, 833, 722, 611, 667, 778, 778, 1000, 667, 667, 667, 333, 606, 333, 606, 500, 278, 500, 611, 444, 611, 500, 389, 556, 611, 333, 333, 611, 333, 889, 611, 556, 611, 611, 389, 444, 333, 611, 556, 833, 500, 556, 500, 310, 606, 310, 606]

_N_IDX = ord("n") - 32   # fallback advance for out-of-range glyphs


def _table(font: str, weight: int) -> list[int]:
    if "serif" in font.lower() or "palatino" in font.lower() or "pagella" in font.lower():
        return _PPL_B          # serif is only ever used bold (titles / chips)
    return _HELV_B if weight >= 600 else _HELV_R


def advance(text: str, size: float, font: str = "sans", weight: int = 400) -> float:
    """Width of `text` at `size` pt, in points."""
    tbl = _table(font, weight)
    total = 0
    for ch in text:
        c = ord(ch)
        total += tbl[c - 32] if 32 <= c <= 126 else tbl[_N_IDX]
    return total * size / 1000.0


def wrap_to_width(text: str, size: float, max_w: float, font: str = "sans",
                  weight: int = 400) -> list[str]:
    """Greedy word-wrap so each line's measured advance fits `max_w` points.

    Unlike textwrap (which counts characters), this measures real advances, so a
    line of wide caps wraps sooner than a line of narrow lowercase — the box no
    longer has to guess a character budget from an arbitrary width.
    """
    words = text.split()
    if not words:
        return [""]
    lines, cur = [], words[0]
    for w in words[1:]:
        trial = f"{cur} {w}"
        if advance(trial, size, font, weight) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def max_advance(lines: list[str], size: float, font: str = "sans",
                weight: int = 400) -> float:
    """Widest measured line among `lines`, in points."""
    return max((advance(ln, size, font, weight) for ln in lines), default=0.0)
