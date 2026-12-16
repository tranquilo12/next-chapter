#!/usr/bin/env python3
"""Draw the reader-edition botanical art: the tall cover plate, the chapter head
sprigs, and margin specimens drawn to the exact size of an empty margin gap.

The reader edition puts a 132 pt margin column beside a 358 pt text column. The
Ledger & Leaf sprigs (122 x 37 pt, one ink line) left most of that column empty.
This module draws art that fills the column instead:

* ``plate-cardamom-tall``: a full-height cardamom specimen sheet for the cover
  (132 x 648 pt): a leafy shoot, fruiting panicles, and a row of fruit studies.
* ``head-<plant>-<form>``: chapter head sprigs, 132 x 56 pt, in natural colour.
  They rise from the heading baseline into the empty top margin.
* ``margin_specimen(plant, w, h, seed)``: one parametric specimen that fills a
  margin gap of any height from 100 pt up (pepper vine, saffron clump or
  hanging harvest, cardamom shoot). ``scripts/plan_margin_art.py`` calls it
  once for each gap that a document's margin leaves empty.

The drawing parts come from ``make_art.py`` (leaf, stem, spike, crocus, blade,
corm, pod) and ``design-overhaul/plates/make_cardamom.py`` (the cardamom leaf,
sheath, panicle and fruit studies, ported here to the shared ``Art`` canvas).
Every colour is a colour of ``make_art.C``; this module adds no colour. One
drawing unit is one point. The output is deterministic (seeded choices only).

Usage:
    make_reader_art.py [--out DIR]   draw the fixed items into DIR (default pandoc/art/reader)
    make_reader_art.py --sheet PNG   also write a contact sheet of the items and sample specimens
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from math import cos, pi, sin
from pathlib import Path
from random import Random

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_art as M  # noqa: E402
from make_art import (  # noqa: E402
    AWAY, C, CROCUS_A, NAT_PEPPER, NAT_SAFFRON, Art, Mix, arclen, berry, blade, bud, corm, crocus,
    f2, lerp, pepper_draw, pod, poly, ribbon_d, rule_line, seed_pod, shoot_tip, spline, stem, taper, threads,
)

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "pandoc" / "art" / "reader"
EPOCH = "1767225600"
COLUMN = 132.0          # the reader margin column (\marginparwidth), pt
HEAD_H = 56.0           # head sprig height: heading baseline up into the top margin
COVER_H = 648.0         # cover plate height on letter paper (eyebrow to the foot of the column)


def ripening(a, b):
    return lambda t: 0 if t < a else (1 if t < b else 2)


class Mirror:
    """Draw a part mirrored left to right. The light then falls from the upper right,
    so the shaded half of each leaf turns with the drawing."""

    def __init__(self, art, on):
        self.art, self.on = art, on

    def __enter__(self):
        if self.on:
            self.art.open_group(f"translate({f2(self.art.width)} 0) scale(-1 1)")
            AWAY[0] = -.6
        return self

    def __exit__(self, *exc):
        if self.on:
            self.art.close_group()
            AWAY[0] = .6


# ================================================================ pepper
def pepper_vine(art, x0, w, top, ground, seed, *, roots=True, fruit=True):
    """A climbing Piper nigrum vine that fills the box x0..x0+w, top..ground: a zigzag
    stem, alternate leaves that shrink toward the tip, and ripening fruit spikes
    that hang from the axils. The stem flares into surface roots on the rule."""
    pal = NAT_PEPPER
    rnd = Random(seed)
    k = min(1.0, w / 122)
    cx = x0 + w * (.47 + .06 * rnd.random())
    base = ground - 8.6
    span = base - top
    n = max(3, round(span / 20))
    phase = 1 if seed % 2 else -1
    ctrl = [(cx, base)]
    for i in range(1, n):
        y = base - span * i / n
        ctrl.append((cx + phase * (-1) ** i * (6.5 + 2.0 * rnd.random()) * k, y))
    ctrl.append((cx + rnd.uniform(-2, 2), top))
    S0 = spline(ctrl, 10)
    sl = arclen(S0)

    def frac_at_y(y):
        best = min(range(len(S0)), key=lambda i: abs(S0[i][1] - y))
        return sl[best] / sl[-1]

    first, last = ground - 30, top + 24
    m = max(2, int((first - last) / 22.5) + 1)
    S = stem(art, ctrl, 3.0 * k + .4, .8, pal, nat=True, n=10, bark=True, seed=seed)
    nodes = []
    side = -phase
    for idx in range(m):
        t = idx / max(m - 1, 1)
        y = first - (first - last) * t
        ln = lerp(44, 18, t ** 1.7) * k * (.94 + .1 * rnd.random())
        rel = lerp(200, 226, t) if side < 0 else lerp(-18, -42, t)
        nd = {"f": frac_at_y(y), "ring": 1.5 * k,
              "leaf": {"side": side, "abs": rel, "len": ln, "w": ln * (.46 + .03 * (idx % 3)), "pet": 5 * k,
                       "pturn": 22, "bend": -side * 2.0, "tip": side * 3.0 * k, "sec": 6}}
        if fruit and t < .8:
            want = lerp(52, 24, t) * k * (.85 + .25 * rnd.random())
            room = ground - 16 - y
            ln_sp = min(want, room)
            if ln_sp >= 14:
                a = .2 + .25 * rnd.random()
                nd["spike"] = {"side": -side, "abs": (60 if side < 0 else 120), "pe": 4 * k, "turn": rnd.uniform(-8, 8),
                               "r0": 2.6 * k + .2, "len": ln_sp, "states": ripening(a, a + .3)}
        nodes.append(nd)
        side = -side
    pepper_draw(art, S, nodes, pal, True, seed * 3 + 7)
    shoot_tip(art, S[-1], -80 - 10 * phase, pal, True, 4.5 * k, seed=seed % 5 + 1)
    if roots:
        bx = ctrl[0][0]
        for dx, ln, wd in [(-1, 40, 2.2), (-1, 24, 1.6), (1, 44, 2.3), (1, 28, 1.6), (-1, 12, 1.2), (1, 14, 1.2)]:
            ln *= k
            pts = spline([(bx, ground - 13.6), (bx + dx * ln * .12, ground - 7.1), (bx + dx * ln * .45, ground - 2.2),
                          (bx + dx * ln, ground - .6)], 8)
            art.path(ribbon_d(pts, taper(len(pts), wd, .25)), pal["stem"], pal["line"], .16)
            art.path(poly(pts[1:-2]), stroke=pal["bark"], sw=.14)
    if fruit:
        heap_x = x0 + w * (.80 if phase > 0 else .14)
        loose = x0 + w * (.16 if phase > 0 else .82)
        r = 2.8 * k + .1
        g = ground - .4
        spots = [(heap_x - 2 * r, g - r, 3), (heap_x, g - r, 3), (heap_x + 2 * r, g - r, 3), (heap_x - r, g - 2.9 * r, 3),
                 (heap_x + r, g - 2.9 * r, 3), (heap_x, g - 4.8 * r, 0), (loose, g - r, 2), (loose + 2.1 * r, g - r, 2),
                 (loose + 1.05 * r, g - 2.9 * r, 1)]
        for x, y, st in spots:
            berry(art, (x, y), r, st, pal, nat=True, rnd=rnd)
    return S


def pepper_hanging(art, x0, w, top, bottom, seed):
    """Pepper vines that hang from a rule at the top of the box x0..x0+w, top..bottom:
    three vines of unequal length, alternate leaves, and long ripening spikes."""
    pal = NAT_PEPPER
    rnd = Random(seed)
    h = bottom - top
    stem(art, [(x0 + 1.5, top + 2.2), (x0 + w * .2, top + 3.4), (x0 + w * .4, top + 2.6), (x0 + w * .58, top + 3.8),
               (x0 + w * .76, top + 3.0), (x0 + w * .9, top + 4.4)], 1.0, .5, pal, nat=True, n=8, bark=True, seed=seed)
    vines = [(.24, .96, 1.0), (.56, .70, .92), (.84, .46, .84)]
    for vi, (fx, frac, size) in enumerate(vines):
        length = (h - 10) * frac
        n = max(3, round(length / 24))
        xs = x0 + w * fx
        ctrl = [(xs, top + 3.2)]
        for i in range(1, n + 1):
            ctrl.append((xs + (-1) ** (i + vi) * (2.5 + 2 * rnd.random()) + w * .03 * (i / n), top + 3.2 + length * i / n))
        S = stem(art, ctrl, .9 * size + .3, .4, pal, nat=True, n=10, bark=True, seed=seed + vi)
        nodes = []
        m = max(2, int(length / 21))
        for j in range(m):
            f = (j + .7) / (m + .4)
            side = 1 if (j + vi) % 2 else -1
            ln = lerp(32, 20, f) * size * (.92 + .14 * rnd.random())
            nd = {"f": f, "ring": 1.0,
                  "leaf": {"side": side, "rel": 58 + 8 * rnd.random(), "len": ln, "w": ln * .56, "pet": 3.4,
                           "tip": side * 1.8, "sec": 5}}
            if j % 2 == 1:
                nd["spike"] = {"side": -side, "abs": 90 + 12 * side, "len": lerp(34, 22, f) * size, "turn": rnd.uniform(-8, 8),
                               "r0": 1.9 * size + .2, "pe": 3, "states": ripening(.25 + .2 * rnd.random(), .6 + .15 * rnd.random())}
            nodes.append(nd)
        pepper_draw(art, S, nodes, pal, True, seed * 5 + vi)
        shoot_tip(art, S[-1], 100 - 20 * (vi % 2), pal, True, 3.0 * size, seed=vi + 2)
    art.path(f"M {f2(x0)} {f2(top + .4)} L {f2(x0 + w)} {f2(top + .4)}", stroke=M.RULE, sw=M.RULE_W, cap="butt")


def pepper_column(key, w, h, seed=1):
    art = Art(key, "Black pepper (Piper nigrum), a fruiting vine", w, h)
    if seed % 2 == 0:
        with Mirror(art, seed % 4 == 0):
            pepper_hanging(art, 0, w, 0, h, seed)
        return art
    with Mirror(art, seed % 3 == 2):
        pepper_vine(art, 0, w, 12, h - .4, seed)
    rule_line(art, h - .4, 0, w)
    return art


# ================================================================ saffron
# The plate-saffron clump, in plate units (122 x 288, ground 287.6).
_BLADES = [
    ([(28, 285), (14, 190), (2, 120), (12, 38)], 5.2, "blade2"),
    ([(32, 285), (60, 200), (78, 110), (58, 16)], 4.6, "blade3"),
    ([(30, 285), (40, 170), (26, 90), (38, 8)], 5.0, "blade"),
    ([(96, 285), (108, 200), (120, 140), (114, 66)], 4.2, "blade3"),
    ([(65, 285), (90, 214), (116, 140), (106, 50)], 4.6, "blade4"),
    ([(62, 285), (50, 170), (66, 80), (90, 8)], 5.2, "blade"),
    ([(63, 285), (44, 220), (26, 150), (44, 96)], 4.0, "blade2"),
    ([(94, 285), (84, 210), (88, 140), (82, 82)], 3.8, "blade2"),
]


def saffron_clump(art, x0, w, top, ground, seed):
    """A Crocus sativus clump in flower that fills x0..x0+w, top..ground: blades that
    reach the top, two open flowers and a bud on their corms, threads on the rule."""
    pal = NAT_SAFFRON
    leafp = dict(pal, line=C["leaf_ink"])
    rnd = Random(seed)
    h = ground - top
    sx = w / 122

    def X(x):
        return x0 + x * sx

    def Y(y):                       # plate y (0 top, 287.6 ground) to this box
        return ground - (287.6 - y) * h / 288

    for P, bw, tone in _BLADES:
        j = rnd.uniform(-4, 4)
        pts = [(X(P[0][0]), ground - 2.6)] + [(X(px + j * q), Y(py)) for q, (px, py) in zip((.3, .7, 1.0), P[1:])]
        blade(art, pts, bw * min(1.0, .55 + .45 * h / 288) * sx, leafp, nat=True, fill=pal[tone])
    g = ground
    for x in (30, 64, 96):
        d = [f"M {f2(X(x) + dx * .3)} {f2(g - 2.2)} q {f2(dx * .9)} 1.1 {f2(dx * 1.8)} 1.8" for dx in (-9, -5, -2, 2, 5, 9)]
        art.path(" ".join(d), stroke=C["ground"], sw=.16)
    fs = max(1.35, min(2.7, .55 + h / 120)) * sx
    corm(art, (X(30), g - .6), 9.0 * min(1, fs / 2.4), pal, nat=True, seed=4)
    corm(art, (X(64), g - .6), 10.0 * min(1, fs / 2.4), pal, nat=True, seed=6)
    corm(art, (X(96), g - .6), 8.0 * min(1, fs / 2.4), pal, nat=True, seed=8)
    lo = min(h * .26, 72) + fs * 6
    hi = min(h * .48, 128) + fs * 6
    if seed % 2 == 0:
        # form B: three flowers at three heights, the bud on the left
        mid = (lo + hi) / 2
        bud(art, (X(30), g - 6.6), (X(24), g - max(lo * .7, 28)), pal, nat=True, size=fs * .85, seed=5)
        for (bx, fx, fy, sc, rot, sd) in ((64, 52, lo * .9, .92, -10, 3), (96, 90, mid, .88, 10, 5), (30, 38, hi, .96, -4, 7)):
            f = (X(fx), g - fy)
            crocus(art, f, fs * sc, pal, nat=True, spec=CROCUS_A,
                   tube=[(X(bx), g - 9.6), (X(bx), g - fy * .45), (X((bx + fx) / 2), g - fy * .75), f], rot=rot, seed=seed % 4 + sd)
        threads(art, [((X(116), g - 2.4), 188, 26 * sx, 22), ((X(115.4), g - 2.0), 182, 28 * sx, 6),
                      ((X(114.6), g - 1.8), 176, 24 * sx, -12)], pal, nat=True)
        return
    bud(art, (X(96), g - 6.6), (X(101), g - max(lo * .82, 30)), pal, nat=True, size=fs * .9, seed=5)
    fa = (X(42), g - lo)
    fb = (X(80), g - hi)
    crocus(art, fa, fs, pal, nat=True, spec=CROCUS_A, tube=[(X(30), g - 9.6), (X(30), g - lo * .45), (X(35), g - lo * .75), fa],
           rot=-8, seed=seed % 4 + 3)
    crocus(art, fb, fs * .94, pal, nat=True, spec=CROCUS_A, tube=[(X(64), g - 9.6), (X(66), g - hi * .4), (X(74), g - hi * .72), fb],
           rot=12, seed=seed % 4 + 5)
    threads(art, [((X(6), g - 2.4), -8, 28 * sx, -22), ((X(6.6), g - 2.2), -2, 30 * sx, -6), ((X(7.4), g - 1.8), 4, 27 * sx, 10),
                  ((X(8), g - 1.6), 8, 24 * sx, 16), ((X(6.2), g - 2.0), -14, 22 * sx, -28)], pal, nat=True)


def saffron_hanging(art, x0, w, top, seed):
    """A bunch of crocus hung from a rule to dry, in natural colour (the form of
    make_art.sprig_saffron_strong). It is 122 x 144.8 plate units, scaled to width w."""
    pal = NAT_SAFFRON
    leafp = dict(pal, line=C["leaf_ink"])
    s = w / 122
    H = M.STRONG_H
    art.open_group(f"translate({f2(x0)} {f2(top)}) scale({s:.4f})")
    art.open_group(f"translate(0 {f2(H)}) scale(1 -1)")
    AWAY[1] = -.8
    g = H - 3.6

    def U(x, d):
        return (x, g - d)

    crocus(art, U(40, 62), 1.8, pal, nat=True, spec=CROCUS_A, tube=[U(10, 2), U(18, 20), U(32, 44), U(40, 62)], rot=-12, seed=seed)
    crocus(art, U(94, 34), 1.6, pal, nat=True, spec=CROCUS_A, tube=[U(72, 2), U(80, 10), U(88, 20), U(94, 34)], rot=14, seed=seed + 2)
    bud(art, U(56, 2), U(52, 50), pal, nat=True, size=1.8, seed=7)
    n = art.hide_hulls()
    for pts, bw, tone in [([(8, 0), (4, 40), (14, 94), (28, 132)], 2.6, "blade2"),
                          ([(8, 0), (14, 34), (20, 66), (24, 96)], 2.0, "blade"),
                          ([(8, 0), (24, 22), (52, 38), (82, 46)], 2.0, "blade3"),
                          ([(72, 0), (84, 28), (100, 64), (112, 96)], 2.1, "blade4"),
                          ([(72, 0), (66, 40), (70, 84), (80, 122)], 2.1, "blade")]:
        blade(art, [U(*q) for q in pts], bw, leafp, nat=True, fill=pal[tone])
    art.close_n(n)
    art.hulls = []
    corm(art, (8, g + 3.4), 6.2, pal, nat=True)
    corm(art, (72, g + 3.4), 5.6, pal, nat=True, seed=8)
    art.close_group()
    AWAY[1] = .8
    art.path("M 0 .4 L 122 .4", stroke=M.RULE, sw=M.RULE_W / s, cap="butt")
    art.close_group()
    return top + H * s


def saffron_studies(art, x0, w, top, seed):
    """Botanical specimen studies under the ground line of a tall saffron plate
    (w wide, about 62 pt tall): a corm cross-section with roots, harvested crimson
    stigma threads with golden anthers, and a slender closed crocus bud."""
    pal = NAT_SAFFRON
    leafp = dict(pal, line=C["leaf_ink"])
    sx = w / 122.0

    def X(x):
        return x0 + x * sx

    # Left: fibrous corm study with delicate rootlets
    cy = top + 34
    corm(art, (X(24), cy), 11.0 * sx, pal, nat=True, seed=seed + 3)
    for dx, ln in [(-9, 13), (-5, 16), (-1, 18), (3, 15), (7, 12)]:
        art.path(
            f"M {f2(X(24 + dx * .5))} {f2(cy - 1)} q {f2(dx * .4 * sx)} {f2(ln * .5)} {f2(dx * .8 * sx)} {f2(ln)}",
            stroke=C["ground"],
            sw=.22,
        )
    # Center: three-branched crimson saffron stigma & golden stamens (harvest study)
    sy = top + 46
    for dx, dy, rot in [(-2.5, -24, -18), (0.0, -28, 0), (2.5, -23, 16)]:
        pts = [
            (X(62), sy),
            (X(62 + dx * .4), sy + dy * .45),
            (X(62 + dx * 1.1), sy + dy * .82),
            (X(62 + dx * 1.8), sy + dy),
        ]
        art.path(ribbon_d(pts, taper(len(pts), .45 * sx, 1.05 * sx)), C["red"], C["red_dk"], .18)
    for dx, dy in [(-7, -18), (7, -17)]:
        pts = [(X(62), sy - 2), (X(62 + dx * .5), sy + dy * .5), (X(62 + dx), sy + dy)]
        art.path(ribbon_d(pts, taper(len(pts), .38 * sx, .82 * sx)), C["gold_lt"], C["gold_dk"], .18)
    # Delicate curled dried threads beside the base
    threads(
        art,
        [((X(48), sy + 6), -6, 26 * sx, -14), ((X(50), sy + 8), 4, 24 * sx, 10)],
        pal,
        nat=True,
    )
    # Right: slender leaning bud with a single arching bract blade
    blade(
        art,
        [(X(100), top + 52), (X(94), top + 38), (X(100), top + 24), (X(111), top + 16)],
        2.2 * sx,
        leafp,
        nat=True,
        fill=pal["blade2"],
    )
    bud(art, (X(100), top + 50), (X(95), top + 22), pal, nat=True, size=1.55 * sx, seed=seed + 7)
    corm(art, (X(100), top + 53), 5.4 * sx, pal, nat=True, seed=seed + 9)


def saffron_column(key, w, h, seed=1):
    art = Art(key, "Saffron crocus (Crocus sativus)", w, h)
    with Mirror(art, seed % 2 == 0):
        if h >= 270:
            # One cohesive tall botanical plate: airy clump above the ground rule,
            # delicate corm / stigma / bud detail studies below (zero duplicate flowers).
            ground = h - 68.0
            saffron_clump(art, 0, w, 6, ground, seed)
            rule_line(art, ground, 0, w)
            saffron_studies(art, 0, w, ground + 6, seed)
        else:
            saffron_clump(art, 0, w, 6, h - .4, seed)
            rule_line(art, h - .4, 0, w)
    return art


# ================================================================ cardamom
# Port of design-overhaul/plates/make_cardamom.py to the Art canvas, in millimetre
# units inside a group scaled by s (so 100 units span the drawing width).
LEAF_INK, STALK, LEAF, LEAF_LIGHT = C["leaf_ink"], C["stalk"], C["ink"], C["newwood"]
LEAF_YOUNG, FIBER, POD, POD_DRY = C["young"], C["fiber"], C["sage"], C["amber"]
SEED, ARIL, LIP, STREAK, VIOLET = C["plum"], C["aril"], C["lip"], C["vein"], C["violet"]
PETAL, GOLD, GROUND, RHIZOME, RHIZOME_LINE = C["petal_g"], C["gold"], C["ground"], C["rhizome"], C["rhizome_ln"]


def _p(art, d, fill="none", stroke=LEAF_INK, width=.30):
    return art.path(d, fill, stroke, width)


def _pt(p):
    return f"{p[0]:.2f} {p[1]:.2f}"


def _bez(p, t):
    a, b, c, d = p
    u = 1 - t
    return (u ** 3 * a[0] + 3 * u * u * t * b[0] + 3 * u * t * t * c[0] + t ** 3 * d[0],
            u ** 3 * a[1] + 3 * u * u * t * b[1] + 3 * u * t * t * c[1] + t ** 3 * d[1])


def _normal(p, t):
    a, b, c, d = p
    u = 1 - t
    dx = 3 * u * u * (b[0] - a[0]) + 6 * u * t * (c[0] - b[0]) + 3 * t * t * (d[0] - c[0])
    dy = 3 * u * u * (b[1] - a[1]) + 6 * u * t * (c[1] - b[1]) + 3 * t * t * (d[1] - c[1])
    n = (dx * dx + dy * dy) ** .5 or 1
    return -dy / n, dx / n


def cm_leaf(art, base, side, length, rise, droop, width, lean=0.0):
    """One lanceolate leaf on a curved midrib, with a shaded half and parallel veins."""
    x, y = base
    s = side
    mid = ((x, y), (x + s * length * (.10 + lean), y - rise * .95), (x + s * length * .42, y - rise * 1.12),
           (x + s * length * .58, y - rise * .74 + droop))
    steps = 40
    ts = [i / steps for i in range(steps + 1)]
    peak = .245 ** .55 * .755 ** 1.7
    upper, lower = [], []
    for t in ts:
        cx, cy = _bez(mid, t)
        nx, ny = _normal(mid, t)
        wv = width * (t ** .55 * (1 - t) ** 1.7) / peak
        upper.append((cx + nx * wv, cy + ny * wv))
        lower.append((cx - nx * wv * .92, cy - ny * wv * .92))
    outline = poly(upper + lower[::-1], close=True)
    _p(art, outline, LEAF_LIGHT, "none")
    spine = [_bez(mid, t) for t in ts]
    shade = upper if s > 0 else lower
    _p(art, poly(shade + spine[::-1], close=True), LEAF, "none")
    mx = Mix(art)
    for i in range(2, steps - 2, 2):
        t0, t1 = ts[i], ts[min(i + 4, steps)]
        for edge in (upper, lower):
            a = _bez(mid, t0)
            b = edge[min(i + 4, steps)]
            c = _bez(mid, (t0 + t1) / 2)
            ctrl = ((c[0] * 2 + b[0]) / 3, (c[1] * 2 + b[1]) / 3)
            mx.add(f"M {_pt(a)} Q {_pt(ctrl)} {_pt(b)}", stroke=STALK, sw=.13 if i % 6 == 0 else .07)
    mx.flush()
    _p(art, outline, "none", LEAF_INK, .34)
    rib = "M " + _pt(_bez(mid, .02)) + " C " + " ".join(_pt(p) for p in mid[1:])
    _p(art, rib, stroke=FIBER, width=.42)
    _p(art, rib, stroke=STALK, width=.10)


def cm_capsule(art, at, angle, length, half, fill=POD, ribs=STALK):
    art.open_group(f"translate({_pt(at)}) rotate({angle:.2f})")
    L, h = length, half
    _p(art, f"M 0 0 C {-h * .9:.2f} {-L * .05:.2f} {-h * 1.12:.2f} {-L * .55:.2f} {-h * .52:.2f} {-L * .88:.2f} "
            f"Q 0 {-L * 1.02:.2f} {h * .52:.2f} {-L * .88:.2f} C {h * 1.12:.2f} {-L * .55:.2f} {h * .9:.2f} {-L * .05:.2f} 0 0 Z",
       fill, LEAF_INK, .26)
    for k in (-.55, 0, .55):
        _p(art, f"M {k * h * .5:.2f} {-L * .06:.2f} C {k * h * 1.25:.2f} {-L * .30:.2f} {k * h * 1.2:.2f} {-L * .65:.2f} "
                f"{k * h * .35:.2f} {-L * .93:.2f}", stroke=ribs, width=.13 if k else .17)
    _p(art, f"M -.35 {-L * .95:.2f} L 0 {-L - 1.0:.2f} L .35 {-L * .95:.2f}", stroke=LEAF_INK, width=.22)
    art.close_group()


def cm_flower(art, at, angle, scale):
    art.open_group(f"translate({_pt(at)}) rotate({angle:.2f}) scale({scale:.3f})")
    _p(art, "M 0 0 C -.6 -1.4 -.5 -3.6 0 -4.2 C .5 -3.6 .6 -1.4 0 0 Z", PETAL, LEAF_INK, .20)
    for r in (-58, 62, 180):
        art.open_group(f"translate(0 -3.6) rotate({r})")
        _p(art, "M 0 0 C -.75 -.9 -.9 -3.1 -.2 -4.7 C .55 -3.3 .7 -1.0 0 0 Z", PETAL, LEAF_INK, .20)
        art.close_group()
    art.open_group("translate(0 -3.8) rotate(8)")
    _p(art, "M 0 0 C -1.6 -.2 -3.3 -1.6 -3.4 -3.6 C -3.5 -5.6 -1.8 -6.9 0 -6.6 C 1.9 -6.9 3.6 -5.5 3.4 -3.4 "
            "C 3.2 -1.5 1.6 -.2 0 0 Z", LIP, LEAF_INK, .22)
    _p(art, "M 0 -.6 C -1.0 -1.2 -1.6 -2.5 -1.4 -3.6 C -.6 -3.4 .6 -3.4 1.4 -3.7 C 1.6 -2.4 1.0 -1.2 0 -.6 Z", VIOLET, "none")
    _p(art, " ".join(f"M {k * .35:.2f} -.6 Q {k * 1.6:.2f} -2.6 {k * 2.4:.2f} -4.9" for k in (-1.0, -.55, -.15, .25, .65, 1.05)),
       stroke=STREAK, width=.16)
    _p(art, "M -3.1 -4.9 C -2.0 -6.5 2.0 -6.6 3.1 -4.8", stroke=GOLD, width=.24)
    art.close_group()                       # the lip
    _p(art, "M -.15 -3.9 L .15 -5.5", stroke=GOLD, width=.5)
    art.close_group()                       # the flower


def cm_panicle(art, points, items):
    d = "M " + _pt(points[0])
    for a, b, c in zip(points[1::3], points[2::3], points[3::3]):
        d += " C " + " ".join(_pt(p) for p in (a, b, c))
    _p(art, d, stroke=LEAF_INK, width=.78)
    _p(art, d, stroke=LEAF_YOUNG, width=.42)
    for kind, at, end, angle, size in items:
        _p(art, f"M {_pt(at)} Q {(at[0] + end[0]) / 2 + .4:.2f} {(at[1] + end[1]) / 2 - .6:.2f} {_pt(end)}", stroke=STALK, width=.34)
        if kind == "pod":
            cm_capsule(art, end, angle, size, size * .36)
        elif kind == "dry":
            cm_capsule(art, end, angle, size, size * .34, POD_DRY, RHIZOME_LINE)
        else:
            cm_flower(art, end, angle, size)
        _p(art, f"M {at[0] - .7:.2f} {at[1]:.2f} Q {at[0]:.2f} {at[1] - 1.5:.2f} {at[0] + .8:.2f} {at[1] - .2:.2f}",
           PETAL, LEAF_INK, .16)


def cm_seed_cluster(art, at, scale):
    art.open_group(f"translate({_pt(at)}) scale({scale:.3f})")
    _p(art, "M -7 0 C -7.4 -3.4 -4 -5.6 0 -5.4 C 4 -5.6 7.6 -3.2 7 0 C 6.6 2.6 3.6 3.6 0 3.5 C -3.6 3.6 -6.6 2.5 -7 0 Z",
       ARIL, LEAF_INK, .24)
    for i, (sx, sy) in enumerate([(-4.6, -1.6), (-2.3, -2.6), (.2, -2.9), (2.7, -2.4), (4.8, -1.1),
                                  (-3.6, .9), (-1.1, -.3), (1.5, -.4), (3.8, 1.2), (-.2, 2.0)]):
        wob = sin(i * 12.9898) * .5 + sin(i * 4.1414) * .5
        r = 1.05 + .15 * wob
        art.open_group(f"translate({sx} {sy}) rotate({30 * wob:.1f})")
        _p(art, f"M {-r:.2f} 0 C {-r:.2f} {-r * .9:.2f} {r * .8:.2f} {-r:.2f} {r:.2f} -.1 C {r * 1.05:.2f} {r * .8:.2f} "
                f"{-r * .9:.2f} {r * .95:.2f} {-r:.2f} 0 Z", SEED, "none")
        _p(art, f"M {-r * .45:.2f} {-r * .35:.2f} q {r * .5:.2f} {-r * .25:.2f} {r * .9:.2f} 0", stroke=RHIZOME_LINE, width=.14)
        art.close_group()
    art.close_group()


def cm_section(art, at, r):
    art.open_group(f"translate({_pt(at)})")
    d = ""
    for k in range(3):
        a0 = -pi / 2 + k * 2 * pi / 3
        a1 = a0 + 2 * pi / 3
        am = (a0 + a1) / 2
        p0 = (r * cos(a0) * .66, r * sin(a0) * .66)
        p1 = (r * cos(a1) * .66, r * sin(a1) * .66)
        c = (r * 1.30 * cos(am), r * 1.30 * sin(am))
        d += (" " if d else "") + f"{'M' if not d else 'L'} {_pt(p0)} Q {_pt(c)} {_pt(p1)}"
    _p(art, d + " Z", POD, LEAF_INK, .26)
    for k in range(3):
        am = -pi / 2 + k * 2 * pi / 3 + pi / 3
        cx, cy = r * .42 * cos(am), r * .42 * sin(am)
        _p(art, f"M 0 0 L {r * .66 * cos(am + pi / 3):.3f} {r * .66 * sin(am + pi / 3):.3f}", stroke=LEAF_INK, width=.18)
        art.open_group(f"translate({cx:.3f} {cy:.3f}) rotate({am * 180 / pi + 90:.1f})")
        _p(art, f"M 0 {-r * .25:.2f} C {r * .25:.2f} {-r * .21:.2f} {r * .25:.2f} {r * .21:.2f} 0 {r * .25:.2f} "
                f"C {-r * .25:.2f} {r * .21:.2f} {-r * .25:.2f} {-r * .21:.2f} 0 {-r * .25:.2f} Z", ARIL, "none")
        for ox, oy in [(-.10, -.12), (.11, -.10), (0, .12)]:
            _p(art, f"M {ox * r - .55:.2f} {oy * r:.2f} a .55 .5 0 1 0 1.1 0 a .55 .5 0 1 0 -1.1 0 Z", SEED, "none")
        art.close_group()
    art.close_group()


def cardamom_shoot(art, ground, top, seed, *, cx=50.0, size=1.0):
    """A leafy Elettaria shoot standing on `ground` and reaching `top` (plate units, 100
    wide): the leaf count follows the height, lower leaves lie flatter and longer."""
    rnd = Random(seed)
    stem_top = top + 42
    height = ground - stem_top

    def sx(y):
        return cx + (ground - y) * -.018 + sin((ground - y) / 70) * 1.6

    def sh(y):
        return .9 + 1.9 * max(0.0, (y - stem_top)) / max(height, 1)

    n = max(4, round((ground - 32 - (stem_top + 19)) / 19.5) + 1)
    leaves = []
    side = -1 if seed % 2 else 1
    for i in range(n):
        t = i / max(n - 1, 1)                       # 0 bottom leaf, 1 top leaf
        y = ground - 32 - (ground - 32 - (stem_top + 19)) * t
        leaves.append((y, side, lerp(76, 44, t ** 1.6) * size * (.96 + .06 * rnd.random()), lerp(14, 50, t), lerp(28, 1, t ** .8),
                       lerp(5.6, 3.3, t ** 1.5), lerp(.05, -.09, t)))
        side = -side
    for y, s, length, rise, droop, wv, lean in sorted(leaves):
        cm_leaf(art, (sx(y) + s * sh(y) * .5, y), s, length, rise, droop, wv, lean)
    ys = [stem_top + i * 2 for i in range(int(height / 2) + 1)]
    left = [(sx(y) - sh(y), y) for y in ys]
    right = [(sx(y) + sh(y), y) for y in ys]
    _p(art, poly(left + right[::-1], close=True), LEAF_YOUNG, LEAF_INK, .36)
    for y, s, *_ in leaves + [(ground - 30, 1)]:
        x, hh = sx(y), sh(y)
        _p(art, f"M {x + s * hh:.2f} {y - .5:.2f} Q {x:.2f} {y + 3.5:.2f} {x - s * hh:.2f} {y + 9:.2f}", stroke=STALK, width=.20)
    for k in (-.45, .1, .55):
        _p(art, poly([(sx(y) + k * sh(y), y) for y in ys[4::3]]), stroke=FIBER, width=.13)
    x, y = sx(stem_top + 4), stem_top + 4
    tx, ty = x - 1.5, top
    _p(art, f"M {x - 1.0:.2f} {y:.2f} C {x - 1.2:.2f} {y - 14:.2f} {tx - 1.0:.2f} {ty + 16:.2f} {tx:.2f} {ty:.2f} "
            f"C {tx + .6:.2f} {ty + 15:.2f} {x + 1.2:.2f} {y - 12:.2f} {x + 1.0:.2f} {y:.2f} Z", LEAF_YOUNG, LEAF_INK, .32)
    _p(art, f"M {x + .2:.2f} {y - 1:.2f} C {x:.2f} {y - 13:.2f} {tx - .3:.2f} {ty + 14:.2f} {tx:.2f} {ty + 1:.2f}", stroke=STALK, width=.14)
    return sx


def cardamom_base(art, ground):
    """Ground lines, the rhizome with roots, and two fruiting panicles (plate units)."""
    g = ground
    for d, wv in [(f"M 3 {g + 1.6} C 14 {g + 1.2} 22 {g + .4} 33 {g + .9} S 47 {g + 1.4} 56 {g + .8}", .30),
                  (f"M 60 {g + 1.0} Q 74 {g + .3} 84 {g + .9} T 98 {g + .4}", .28),
                  (f"M 9 {g + 3.4} C 18 {g + 3.0} 25 {g + 2.6} 35 {g + 2.9} M 63 {g + 3.1} Q 76 {g + 2.5} 92 {g + 3.0}", .17)]:
        _p(art, d, stroke=GROUND, width=wv)
    _p(art, f"M 37 {g + 2.6} C 38 {g + .6} 44 {g} 50 {g + .4} C 57 {g} 64 {g + .8} 66 {g + 2.8} C 66.6 {g + 5.4} 62 {g + 6.6} "
            f"56 {g + 6.2} C 50 {g + 6.8} 44 {g + 6.6} 40 {g + 5.8} C 37.6 {g + 5.2} 36.6 {g + 4.0} 37 {g + 2.6} Z", RHIZOME, LEAF_INK, .30)
    for k, x in enumerate((41, 45.5, 50, 54.5, 59, 63)):
        _p(art, f"M {x:.1f} {g + .9 - .3 * (k % 2):.2f} q {.8 - .3 * k:.2f} 2.6 {.2 * (k - 2):.2f} 5.2", stroke=RHIZOME_LINE, width=.16)
    for k, (x, dx, ln) in enumerate([(39, -4.0, 7.5), (43, -1.6, 9.5), (47.5, .4, 11), (52, -.9, 8.5), (56, 1.6, 10), (60, 3.4, 9), (64, 4.6, 6.5)]):
        _p(art, f"M {x} {g + 5.8} q {dx * .4:.2f} {ln * .5:.2f} {dx:.2f} {ln:.2f}", stroke=GROUND, width=.17)
    o = g - 296.0

    def Q(p):
        return (p[0], p[1] + o)

    cm_panicle(art, [Q(p) for p in [(53.5, 296.0), (60, 295.5), (64, 292.6), (70, 292.8), (76, 293.0), (80, 290.2), (86, 290.4),
                                     (91, 290.6), (94, 287.4), (97.2, 286.4)]], [
        ("pod", Q((58.2, 295.5)), Q((57.6, 291.4)), -14, 8.4), ("pod", Q((63.6, 293.2)), Q((64.4, 289.2)), 8, 8.8),
        ("dry", Q((69.0, 292.8)), Q((68.0, 289.0)), -20, 7.6), ("pod", Q((73.2, 292.9)), Q((74.6, 288.8)), 18, 8.0),
        ("flower", Q((79.0, 291.0)), Q((79.2, 287.0)), -4, .86), ("pod", Q((84.0, 290.3)), Q((85.2, 286.8)), 14, 7.2),
        ("flower", Q((90.0, 290.5)), Q((90.6, 286.4)), 12, .74), ("pod", Q((95.4, 287.0)), Q((96.8, 284.0)), 30, 5.6)])
    cm_panicle(art, [Q(p) for p in [(46.5, 296.2), (41, 295.8), (37, 293.6), (31, 293.8), (25, 294.0), (21, 291.8), (15, 292.0),
                                     (10, 292.2), (6, 289.6), (3.2, 289.0)]], [
        ("pod", Q((41.8, 295.7)), Q((42.6, 291.6)), 12, 8.6), ("dry", Q((36.4, 293.7)), Q((35.4, 289.8)), -12, 8.0),
        ("pod", Q((30.6, 293.8)), Q((29.4, 290.0)), -18, 8.2), ("flower", Q((24.4, 293.5)), Q((23.8, 289.6)), 6, .82),
        ("pod", Q((18.4, 292.0)), Q((17.0, 288.6)), -24, 7.0), ("pod", Q((11.4, 292.2)), Q((10.6, 289.0)), -10, 6.2),
        ("flower", Q((6.4, 289.8)), Q((5.4, 286.0)), -14, .66)])


def cardamom_studies(art, top):
    """Two rows of fruit studies under the ground (plate units, 100 wide, about 44 tall):
    a flower, a transverse section, green and dried capsules, and an open capsule."""
    cm_flower(art, (16, top + 20), -8, 2.1)
    cm_section(art, (50, top + 11), 8.6)
    cm_capsule(art, (80, top + 21), 10, 17, 6.0)
    cm_capsule(art, (93, top + 20), 22, 13, 4.4, POD_DRY, RHIZOME_LINE)
    cm_seed_cluster(art, (22, top + 36), 1.25)
    cm_capsule(art, (43, top + 40), 90, 15, 5.0, POD_DRY, RHIZOME_LINE)
    cm_seed_cluster(art, (84, top + 37), 1.0)


def cardamom_column(key, w, h, seed=1, studies=None):
    art = Art(key, "Cardamom (Elettaria cardamomum), leafy shoot with fruiting panicles", w, h)
    s = w / 100
    H = h / s
    studies = H > 300 if studies is None else studies
    ground = H - (62 if studies else 9)
    with Mirror(art, seed % 2 == 0):
        art.open_group(f"scale({s:.4f})")
        if H > 260:
            # a younger shoot behind the main one gives the clump its depth
            cardamom_shoot(art, ground, ground * .42, seed + 1, cx=33, size=.7)
            cardamom_shoot(art, ground, 4, seed, cx=55, size=.95)
        else:
            cardamom_shoot(art, ground, 4, seed)
        cardamom_base(art, ground)
        if studies:
            cardamom_studies(art, ground + 9)
        art.close_group()
    return art


def plate_cardamom_tall(h=COVER_H):
    return cardamom_column("plate-cardamom-tall", COLUMN, h, seed=1, studies=True)


# ================================================================ head sprigs
def head_pepper(form):
    """A fruiting pepper spray along the heading: an arching branch with upright
    leaves and ripening spikes that hang toward the rule (132 x 56)."""
    art = Art(f"head-pepper-{form}", f"Pepper head sprig, form {form}", COLUMN, HEAD_H)
    pal = NAT_PEPPER
    g = HEAD_H - .4
    ctrl = {1: [(3, g), (9, 44), (24, 33), (46, 28), (70, 26), (94, 28.5), (110, 23.5), (122, 25)],
            2: [(3, g), (6, 40), (18, 27), (38, 20), (62, 22), (86, 18.5), (104, 21), (118, 19)],
            3: [(3, g), (12, 45), (30, 38), (52, 35), (76, 31), (98, 33.5), (112, 29), (122, 30)]}[form]
    S = stem(art, ctrl, 1.6, .55, pal, nat=True, n=10, bark=True, seed=form)
    rnd = Random(form * 11)
    up = -1
    nodes = []
    fr = {1: (.14, .28, .40, .53, .66, .79, .9), 2: (.16, .30, .44, .58, .72, .86), 3: (.13, .27, .41, .55, .68, .82, .92)}[form]
    for i, f in enumerate(fr):
        ln = (25 - 6 * f) * (.92 + .14 * rnd.random())
        nd = {"f": f, "ring": .95,
              "leaf": {"side": up if i % 3 != 2 else -up, "rel": 52 + 10 * rnd.random(), "len": ln if i % 3 != 2 else ln * .72,
                       "w": ln * .5, "pet": 2.6, "pturn": 16, "bend": 1.2 * (1 if i % 2 else -1), "tip": 1.5, "sec": 5}}
        if i % 2 == 1:
            nd["spike"] = {"side": -up, "abs": 95 + rnd.uniform(-12, 12), "pe": 2.5, "turn": rnd.uniform(-10, 10), "r0": 1.75,
                           "len": 17 + 5 * rnd.random(), "states": ripening(.25 + .2 * rnd.random(), .7)}
        nodes.append(nd)
    pepper_draw(art, S, nodes, pal, True, form * 13)
    shoot_tip(art, S[-1], -24, pal, True, 3.2, seed=form + 2)
    rule_line(art, g, 0, COLUMN)
    return art


def head_saffron(form):
    """Naturalistic Crocus sativus horizontal study along the heading (132 x 56):
    low sweeping curved blades, gently leaning curved flower tubes, open blossom(s),
    bud, and delicate scarlet stigma threads — modeled on make_art.sprig_saffron
    in natural color with hidden-line layering."""
    art = Art(f"head-saffron-{form}", f"Saffron head sprig, form {form}", COLUMN, HEAD_H)
    pal = NAT_SAFFRON
    leafp = dict(pal, line=C["leaf_ink"])
    g = HEAD_H - .4
    # Scale the proven 122 x 36.8 organic sprig proportions cleanly into 132 x 56,
    # anchored on the bottom ground rule with generous airy breathing room above.
    sx = COLUMN / 122.0
    sy = 1.18
    y0 = g - 36.4 * sy

    def P(x, y):
        return (x * sx, y0 + y * sy)

    if form == 1:
        # Sweeping left corm blades arching right toward an angled open flower and bud
        crocus(
            art,
            P(86, 20.5),
            1.18,
            pal,
            nat=True,
            spec=CROCUS_A,
            tube=[P(90, 34.0), P(90, 30.5), P(88, 26.5), P(86, 20.5)],
            rot=-7,
            seed=3,
        )
        bud(art, P(75, 34.4), P(71.5, 20.5), pal, nat=True, size=.92, seed=5)
        n = art.hide_hulls()
        for pts, bw, tone in [
            ([(10, 34.4), (6, 18), (24, 4.5), (54, 11.5)], 2.1, "blade"),
            ([(10, 34.4), (24, 24), (48, 19.5), (72, 29.5)], 1.85, "blade2"),
            ([(10, 34.4), (16, 26), (34, 24.5), (49, 32.5)], 1.65, "blade3"),
            ([(90, 34.4), (99, 25.5), (109, 23.5), (120, 29.5)], 1.85, "blade2"),
            ([(90, 34.4), (101, 30.5), (111, 30.5), (121, 34.8)], 1.55, "blade4"),
        ]:
            blade(art, [P(*q) for q in pts], bw, leafp, nat=True, fill=pal[tone])
        art.close_n(n)
        art.hulls = []
        corm(art, P(10, 35.8), 5.6, pal, nat=True, seed=2)
        corm(art, P(90, 35.8), 4.8, pal, nat=True, seed=7)
        threads(
            art,
            [(P(25, 34.6), -4, 18, -14), (P(26, 35.0), 4, 16, 8)],
            pal,
            nat=True,
        )
    elif form == 2:
        # Leaning flower from the left corm, bud in center, sweeping right clump
        crocus(
            art,
            P(39, 18.5),
            1.16,
            pal,
            nat=True,
            spec=CROCUS_A,
            tube=[P(10, 34.0), P(21, 32.0), P(31, 28.5), P(37, 24.5), P(39, 18.5)],
            rot=11,
            seed=4,
        )
        bud(art, P(53, 34.4), P(55.5, 21.5), pal, nat=True, size=.92, seed=6)
        n = art.hide_hulls()
        for pts, bw, tone in [
            ([(10, 34.4), (3, 22), (7, 9), (17, 4.0)], 2.0, "blade2"),
            ([(10, 34.4), (19, 28.5), (36, 30.5), (52, 34.8)], 1.55, "blade3"),
            ([(67, 34.4), (63, 16), (81, 4.5), (106, 10.5)], 2.0, "blade"),
            ([(67, 34.4), (79, 25.5), (99, 23.5), (119, 31.5)], 1.75, "blade2"),
            ([(67, 34.4), (72, 29), (84, 30), (100, 34.8)], 1.5, "blade4"),
        ]:
            blade(art, [P(*q) for q in pts], bw, leafp, nat=True, fill=pal[tone])
        art.close_n(n)
        art.hulls = []
        corm(art, P(10, 35.8), 5.4, pal, nat=True, seed=4)
        corm(art, P(67, 35.8), 5.2, pal, nat=True, seed=3)
        threads(
            art,
            [(P(92, 34.6), 174, 16, 14), (P(91, 35.0), 182, 15, -6)],
            pal,
            nat=True,
        )
    else:
        # Two gentle leaning blossoms with sweeping foliage on the right
        crocus(
            art,
            P(32, 19.0),
            1.10,
            pal,
            nat=True,
            spec=CROCUS_A,
            tube=[P(10, 34.0), P(17, 31.5), P(25, 27.5), P(30, 23.5), P(32, 19.0)],
            rot=-5,
            seed=6,
        )
        crocus(
            art,
            P(70, 20.0),
            1.12,
            pal,
            nat=True,
            spec=CROCUS_A,
            tube=[P(61, 34.0), P(63, 30.5), P(67, 26.5), P(69, 23.5), P(70, 20.0)],
            rot=9,
            seed=8,
        )
        n = art.hide_hulls()
        for pts, bw, tone in [
            ([(10, 34.4), (3, 22), (6, 11), (14, 4.5)], 1.9, "blade"),
            ([(61, 34.4), (51, 25.5), (43, 14), (47, 6.5)], 1.7, "blade3"),
            ([(96, 34.4), (92, 19.5), (104, 8), (120, 12.5)], 1.85, "blade2"),
            ([(96, 34.4), (104, 26.5), (112, 26.5), (121, 33.0)], 1.6, "blade4"),
        ]:
            blade(art, [P(*q) for q in pts], bw, leafp, nat=True, fill=pal[tone])
        art.close_n(n)
        art.hulls = []
        corm(art, P(10, 35.8), 5.4, pal, nat=True, seed=5)
        corm(art, P(61, 35.8), 5.0, pal, nat=True, seed=4)
        corm(art, P(96, 35.8), 4.6, pal, nat=True, seed=2)
    rule_line(art, g, 0, COLUMN)
    return art


# ================================================================ entry points
SPECIMENS = {"pepper": pepper_column, "saffron": saffron_column, "cardamom": cardamom_column}


def margin_specimen(plant, key, w, h, seed=1):
    """One margin specimen of `plant`, drawn to w x h pt."""
    return SPECIMENS[plant](key, w, h, seed)


def write_pdf(art, folder):
    """Write the SVG, convert it to PDF with rsvg-convert, keep the PDF only. Returns the PDF path."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("SOURCE_DATE_EPOCH", EPOCH)
    assert len(art.stack) == 1, f"{art.key}: {len(art.stack) - 1} group(s) left open"
    svg = art.write(folder)
    pdf = folder / f"{art.key}.pdf"
    subprocess.run(["rsvg-convert", "--format", "pdf", "--output", str(pdf), str(svg)], check=True)
    svg.unlink()
    return pdf


FIXED = [plate_cardamom_tall] + [lambda f=f: head_pepper(f) for f in (1, 2, 3)] + [lambda f=f: head_saffron(f) for f in (1, 2, 3)]


def build(out):
    return [write_pdf(fn(), out) for fn in FIXED]


def contact_sheet(pdfs, target, dpi=110):
    import fitz
    from PIL import Image
    paper = (248, 244, 233)
    ims = []
    for pdf in pdfs:
        page = fitz.open(pdf)[0]
        pix = page.get_pixmap(dpi=dpi, alpha=True)
        im = Image.frombytes("RGBA", (pix.width, pix.height), pix.samples)
        bg = Image.new("RGB", im.size, paper)
        bg.paste(im, mask=im.split()[3])
        ims.append(bg)
    gap = 24
    width = sum(i.width for i in ims) + gap * (len(ims) + 1)
    height = max(i.height for i in ims) + 2 * gap
    sheet = Image.new("RGB", (width, height), paper)
    x = gap
    for im in ims:
        sheet.paste(im, (x, gap))
        x += im.width + gap
    sheet.save(target)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--sheet", help="write a contact sheet PNG of the fixed items and sample specimens")
    args = ap.parse_args()
    os.environ.setdefault("SOURCE_DATE_EPOCH", EPOCH)
    pdfs = build(args.out)
    for p in pdfs:
        print(p)
    if args.sheet:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            samples = [write_pdf(margin_specimen(pl, f"sample-{pl}-{h}", COLUMN, h, seed), tmp)
                       for pl, h, seed in (("pepper", 220, 1), ("pepper", 360, 2), ("pepper", 150, 4), ("saffron", 160, 1),
                                           ("saffron", 210, 2), ("saffron", 360, 3), ("cardamom", 400, 2))]
            contact_sheet(pdfs[:1] + samples, args.sheet)
            contact_sheet(pdfs[1:], str(Path(args.sheet).with_name(Path(args.sheet).stem + "-heads.png")), dpi=200)


if __name__ == "__main__":
    main()
