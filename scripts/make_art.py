#!/usr/bin/env python3
"""Draw the Ledger & Leaf art of next-chapter (step P-16): plates, sprigs, tailpiece and legend marks.

Every item is original vector drawing, made by the method of
docs/research/2026-11-pdf-quality/.research/design-overhaul/plates/make_cardamom.py:
standard-library SVG, then rsvg-convert to PDF. The script uses no Florilegium code, path or
picture, and no raster image. One drawing unit equals one point, so a page of 122 x 288 units
is a PDF page of 122 x 288 pt.

Usage (from any folder):
    make_art.py [--out DIR]      draw every item, then write record.json and sheet.jpg
    make_art.py --check [DIR]    test the files in DIR (default: pandoc/art) and exit 1 on a fail

Default output folder: pandoc/art, next to this script's parent folder. The build is
deterministic: it sets SOURCE_DATE_EPOCH (1767225600 if it is unset), draws with seeded
choices only, and keeps no time stamp. Drawing needs only the standard library and
rsvg-convert. The record and the contact sheet need PyMuPDF and Pillow (imported late).
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from math import atan2, cos, hypot, pi, sin, sqrt
from pathlib import Path
from random import Random
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "pandoc" / "art"
EPOCH = "1767225600"

# ---------------------------------------------------------------- colors
# Every color is a color of an existing plate. Sources:
#   cardamom: docs/.../design-overhaul/plates/record.json (18 colors)
#   saffron:  docs/.../botanical-revision/saffron/make_saffron.py
#   pepper:   docs/.../botanical-revision/pepper/pepper-spread.tex (\definecolor values)
# and the botanical.specimen ramps of tokens/colors.json. The script adds no new color.
C = {
    # leaf inks
    "leaf_ink": "#484937",    # saffron LEAF_INK, cardamom LEAF_INK
    "stalk": "#575b43",       # pepper stalk, cardamom STALK
    "ink": "#74805c",         # pepper ink, cardamom LEAF
    "unripe": "#72805a",      # pepper unripe berry
    "newwood": "#828464",     # pepper newwood, cardamom LEAF_LIGHT
    "young": "#9b9d83",       # saffron young leaf, cardamom LEAF_YOUNG
    "sage": "#b1b296",        # saffron blade, cardamom POD
    "sage2": "#a6ab91",       # saffron blade
    "sage3": "#bdbea3",       # saffron blade
    "fiber": "#bbb193",       # pepper fiber, cardamom FIBER
    "petal_g": "#c8c7a4",     # saffron pale green petal, cardamom PETAL
    # warm inks
    "ripe": "#934a39",        # pepper ripe berry
    "accent": "#aa8056",      # pepper accent
    "amber": "#c69362",       # pepper amber, cardamom POD_DRY
    "gold": "#b98744",        # saffron GOLD
    "gold_lt": "#d4a55b",     # saffron anther
    "gold_dk": "#926b37",     # saffron anther outline
    "red": "#ad432f",         # saffron RED (stigma)
    "red_dk": "#82372b",      # saffron stigma outline
    "red_lt": "#df9468",      # saffron stigma highlight
    # violets
    "plum": "#54404a",        # saffron INK, cardamom SEED
    "vein": "#76596d",        # saffron VEIN, cardamom STREAK
    "violet": "#ad95b2",      # saffron violet, cardamom VIOLET
    "lilac": "#c5b0c7",       # saffron petal lilac
    "mid": "#cdbbce",         # saffron petal mid
    "light": "#ddd0dd",       # saffron petal light
    "bud": "#b9a5bf",         # saffron bud
    # grounds and papers
    "ground": "#817361",      # saffron GROUND, cardamom GROUND
    "rhizome": "#d7c2a2",     # saffron corm, cardamom RHIZOME
    "rhizome_ln": "#8b7058",  # saffron corm lines, cardamom RHIZOME_LINE
    "aril": "#ded7b6",        # saffron tube, cardamom ARIL
    "lip": "#eeead5",         # saffron stripe, cardamom LIP
    "stone": "#ece4ca",       # pepper stone
    "petal_dk": "#997e97",    # saffron petal shade (make_saffron.py, petal veins)
    "petal_dk2": "#ac95a9",   # saffron petal shade
    "tube_ln": "#8b8070",     # saffron tube line
}

# ---------------------------------------------------------------- geometry


def f2(v):
    return f"{v:.2f}".rstrip("0").rstrip(".") if abs(v) >= 0.005 else "0"


def pt(p):
    return f"{f2(p[0])} {f2(p[1])}"


def poly(points, close=False):
    d = "M " + pt(points[0]) + " L " + " L ".join(pt(p) for p in points[1:])
    return d + (" Z" if close else "")


def lerp(a, b, t):
    return a + (b - a) * t


def cubic(p0, p1, p2, p3, n):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


def spline(ctrl, n=14):
    """A smooth curve through the control points (Catmull-Rom), as a list of sample points."""
    pts = [ctrl[0]] + list(ctrl) + [ctrl[-1]]
    out = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append((.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                              + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3),
                        .5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                              + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)))
    out.append(ctrl[-1])
    return out


def unit_normals(pts):
    ns = []
    n = len(pts)
    for i in range(n):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, n - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        m = hypot(dx, dy) or 1.0
        ns.append((-dy / m, dx / m))
    return ns


def arclen(pts):
    s = [0.0]
    for i in range(1, len(pts)):
        s.append(s[-1] + hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
    return s


def at_frac(pts, f):
    """Point and unit tangent at the fraction f of the length of a sample list."""
    s = arclen(pts)
    target = f * s[-1]
    for i in range(1, len(pts)):
        if s[i] >= target:
            seg = (s[i] - s[i - 1]) or 1.0
            k = (target - s[i - 1]) / seg
            x = lerp(pts[i - 1][0], pts[i][0], k)
            y = lerp(pts[i - 1][1], pts[i][1], k)
            dx, dy = pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]
            m = hypot(dx, dy) or 1.0
            return (x, y), (dx / m, dy / m)
    dx, dy = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
    m = hypot(dx, dy) or 1.0
    return pts[-1], (dx / m, dy / m)


def ribbon_pts(pts, hw):
    """The outline points of a stroke whose half width varies along the sample list."""
    ns = unit_normals(pts)
    left = [(p[0] + n[0] * w, p[1] + n[1] * w) for p, n, w in zip(pts, ns, hw)]
    right = [(p[0] - n[0] * w, p[1] - n[1] * w) for p, n, w in zip(pts, ns, hw)]
    return left + right[::-1]


def ribbon_d(pts, hw):
    """Closed outline of a stroke whose half width varies along the sample list."""
    return poly(ribbon_pts(pts, hw), close=True)


def taper(n, w0, w1, bulge=0.0, power=1.0):
    """Half widths for n samples: from w0 to w1, with an optional swelling in the middle."""
    out = []
    for i in range(n):
        t = i / max(n - 1, 1)
        out.append(max(.02, lerp(w0, w1, t ** power) + bulge * sin(pi * t)))
    return out


def circle_d(cx, cy, r):
    return (f"M {f2(cx - r)} {f2(cy)} a {f2(r)} {f2(r)} 0 1 0 {f2(2 * r)} 0 "
            f"a {f2(r)} {f2(r)} 0 1 0 {f2(-2 * r)} 0 Z")


def ellipse_d(cx, cy, rx, ry, rot=0.0):
    pts = []
    for i in range(33):
        t = 2 * pi * i / 32
        x, y = rx * cos(t), ry * sin(t)
        pts.append((cx + x * cos(rot) - y * sin(rot), cy + x * sin(rot) + y * cos(rot)))
    return poly(pts, close=True)


# ---------------------------------------------------------------- canvas


class Art:
    """One SVG drawing. Shapes are drawn in the order they are added."""

    def __init__(self, key, title, width, height):
        self.key, self.title, self.width, self.height = key, title, width, height
        self.svg = ET.Element("svg", {
            "xmlns": "http://www.w3.org/2000/svg", "width": f"{f2(width)}pt", "height": f"{f2(height)}pt",
            "viewBox": f"0 0 {f2(width)} {f2(height)}", "stroke-linecap": "round", "stroke-linejoin": "round",
        })
        ET.SubElement(self.svg, "title").text = title
        self.rule = None   # filled by the item: dict(y, x0, x1, width, color)
        self.stack = [self.svg]
        self.hulls = []    # outlines of flowers and buds; later parts are hidden behind them

    def open_group(self, transform):
        g = ET.SubElement(self.stack[-1], "g", transform=transform)
        self.stack.append(g)

    def close_group(self):
        self.stack.pop()

    def hide_hulls(self):
        """Open one clip group for each recorded hull. Parts drawn next are hidden behind the
        flowers and buds drawn before them. Returns the number of groups (for close_n)."""
        for h in self.hulls:
            self.clip_outside(h)
        return len(self.hulls)

    def close_n(self, n):
        for _ in range(n):
            self.close_group()

    def clip_outside(self, points):
        """Open a group whose content shows only outside the polygon (hidden-line removal)."""
        self._clips = getattr(self, "_clips", 0) + 1
        cid = f"hide{self._clips}"
        defs = self.svg.find("defs")
        if defs is None:
            defs = ET.Element("defs")
            self.svg.insert(1, defs)
        cp = ET.SubElement(defs, "clipPath", id=cid)
        d = f"M -50 -50 H {f2(self.width + 50)} V {f2(self.height + 400)} H -50 Z " + poly(points, close=True)
        ET.SubElement(cp, "path", {"d": d, "clip-rule": "evenodd"})
        g = ET.SubElement(self.stack[-1], "g", {"clip-path": f"url(#{cid})"})
        self.stack.append(g)

    def path(self, d, fill="none", stroke="none", sw=.3, evenodd=False, cap=None, parent=None):
        attrs = {"d": d, "fill": fill, "stroke": stroke}
        if stroke != "none":
            attrs["stroke-width"] = f2(sw)
        if evenodd:
            attrs["fill-rule"] = "evenodd"
        if cap:
            attrs["stroke-linecap"] = cap
        return ET.SubElement(self.stack[-1] if parent is None else parent, "path", attrs)

    def line(self, pts, color, sw):
        return self.path(poly(pts), stroke=color, sw=sw)

    def ribbon(self, pts, hw, color):
        return self.path(ribbon_d(pts, hw), fill=color)

    def fill(self, pts, color, stroke="none", sw=.3):
        return self.path(poly(pts, close=True), fill=color, stroke=stroke, sw=sw)

    def write(self, folder):
        ET.indent(self.svg, space=" ")
        out = Path(folder) / f"{self.key}.svg"
        ET.ElementTree(self.svg).write(out, encoding="utf-8", xml_declaration=True)
        return out


# ---------------------------------------------------------------- shared drawing parts
RULE = C["gold"]       # the ground rule of every item that stands on or hangs from one
RULE_W = .8            # rule stroke width, pt (the width of the section rule)


def rad(deg):
    return deg * pi / 180


def heading(ang):
    a = rad(ang)
    return cos(a), sin(a)


def offset(p, ang, d):
    ux, uy = heading(ang)
    return (p[0] + ux * d, p[1] + uy * d)


def grow(start, ang, length, turn, n=20, gravity=0.0):
    """A curve from start: it begins at heading ang (degrees, 0 = right, -90 = up) and turns by
    `turn` degrees in total. With gravity (0 to 1) the heading also bends toward straight down."""
    pts = [start]
    step = length / n
    p = start
    for i in range(n):
        t = (i + .5) / n
        cur = ang + turn * t
        if gravity:
            d = (90 - cur + 180) % 360 - 180
            cur += d * gravity * t ** .8
        p = offset(p, cur, step)
        pts.append(p)
    return pts


AWAY = [.6, .8]     # the direction from the light (upper left) toward the shade (lower right)


def side_of_shade(M):
    """+1 if the left-hand normal of the midrib points away from the light (light is upper left)."""
    (x0, y0), (x1, y1) = M[len(M) // 3], M[2 * len(M) // 3]
    dx, dy = x1 - x0, y1 - y0
    nx, ny = -dy, dx
    return 1 if (nx * AWAY[0] + ny * AWAY[1]) > 0 else -1


def leaf_profile(t, k, m):
    """Half width (0 to 1) at the fraction t of the midrib. k < 1 gives an ovate leaf with its
    widest part near the base (round base, drawn-out tip); k >= 1 gives an obovate blade."""
    if k >= 1:
        return sin(pi * t ** k) ** m
    tm = k * .6                       # position of the widest part
    if t < tm:
        u = (tm - t) / tm
        return max(0.0, 1 - u * u) ** .5
    v = (t - tm) / (1 - tm)
    return max(0.0, 1 - v ** 1.35) ** m


class Mix:
    """Collect path data by style, so that a drawing has few path elements."""

    def __init__(self, art):
        self.art, self.bins = art, {}

    def add(self, d, fill="none", stroke="none", sw=.3, evenodd=False):
        key = (fill, stroke, round(sw, 2), evenodd)
        self.bins.setdefault(key, []).append(d)

    def flush(self):
        for (fill, stroke, sw, eo), ds in self.bins.items():
            self.art.path(" ".join(ds), fill, stroke, sw, eo)
        self.bins = {}


def leaf(art, base, ang, length, width, pal, *, nat, bend=0.0, tip=0.0, k=.62, m=1.25, asym=.9,
         sec=5, basal=(.40, .74), seed=1, n=30, hatch=1.0, shade=None, midrib=True, lw=.28, vein_w=.11, lobe=.0):
    """One ovate leaf on a curved midrib. In natural mode the shaded half is a tone; in ink
    mode the shaded half is hatched and the lit half is paper. Returns the midrib samples."""
    rnd = Random(seed)
    ux, uy = heading(ang)
    nx, ny = -uy, ux
    p3 = (base[0] + ux * length + nx * tip, base[1] + uy * length + ny * tip)
    c1 = (base[0] + ux * length * .33 + nx * bend, base[1] + uy * length * .33 + ny * bend)
    c2 = (base[0] + ux * length * .68 + nx * (bend * .8 + tip * .5), base[1] + uy * length * .68 + ny * (bend * .8 + tip * .5))
    M = cubic(base, c1, c2, p3, n)
    ns = unit_normals(M)
    prof = [max(leaf_profile(i / n, k, m), lobe * max(0.0, 1 - (i / n) * 5)) for i in range(n + 1)]
    half = width / 2
    E1 = [(p[0] + q[0] * half * w, p[1] + q[1] * half * w) for p, q, w in zip(M, ns, prof)]
    E2 = [(p[0] - q[0] * half * w * asym, p[1] - q[1] * half * w * asym) for p, q, w in zip(M, ns, prof)]
    s = shade if shade is not None else side_of_shade(M)
    ES = E1 if s == 1 else E2
    outline = E1 + E2[::-1]
    mx = Mix(art)
    if nat:
        art.fill(outline, pal["lit"])
        art.fill(ES + M[::-1], pal["mid"])
        if "hi" in pal and pal["hi"] and pal.get("hi_leaf"):
            EL = E2 if s == 1 else E1
            core = [(lerp(a[0], b[0], .62), lerp(a[1], b[1], .62)) for a, b in zip(M, EL)]
            lo, hi_ = int(n * .10), int(n * .86)
            art.fill([M[i] for i in range(lo, hi_)] + core[lo:hi_][::-1], pal["hi_leaf"])
    # basal arcuate veins and secondary veins
    vd = []
    for f in basal:
        for sd, E in ((1, E1), (-1, E2)):
            pts = []
            for i in range(2, int(n * .9)):
                t = i / n
                fade = 1 - (t / .92) ** 3
                pts.append((lerp(M[i][0], E[i][0], f * fade), lerp(M[i][1], E[i][1], f * fade)))
            vd.append(poly(pts))
    for sd, E in ((1, E1), (-1, E2)):
        for j in range(sec):
            t = .16 + .62 * j / max(sec - 1, 1)
            i = int(t * n)
            i2 = min(n, i + max(3, int(n * .20)))
            a, b = M[i], E[i2]
            cm = M[(i + i2) // 2]
            ctrl = ((cm[0] * 2 + b[0]) / 3, (cm[1] * 2 + b[1]) / 3)
            vd.append(f"M {pt(a)} Q {pt(ctrl)} {pt(b)}")
    mx.add(" ".join(vd), stroke=pal["vein"], sw=vein_w)
    # hatching on the shaded half (ink mode) or fine texture lines (natural mode)
    if not nat:
        # a dark rim along the shaded edge, then hatching that runs from the rim toward the midrib
        inner = [(lerp(a[0], b[0], .80), lerp(a[1], b[1], .80)) for a, b in zip(M, ES)]
        lo, hi = int(n * .06), int(n * .93)
        mx.add(poly(ES[lo:hi] + inner[lo:hi][::-1], close=True), fill=pal["line"], sw=.1)
    if hatch and not nat:
        hd = []
        count = max(7, int(length / .95 * hatch))
        for j in range(count):
            t = .12 + .76 * (j + rnd.random() * .4) / count
            i = int(t * n)
            i2 = min(n, i + max(2, int(n * .12)))
            e = inner[i2]
            f = .30 + .35 * rnd.random()
            a0 = (lerp(e[0], M[i][0], f), lerp(e[1], M[i][1], f))
            hd.append(f"M {pt(a0)} L {pt(e)}")
        mx.add(" ".join(hd), stroke=pal["line"], sw=.11)
    mx.add(poly(outline, close=True), stroke=pal["line"], sw=lw)
    # the shaded edge is drawn a second time, so that the line is heavier there
    mx.add(poly(ES), stroke=pal["line"], sw=lw * 1.0)
    if midrib:
        mx.add(poly(M[:int(n * .96)]), stroke=pal["vein"] if not nat else pal["rib"], sw=.34 if nat else .22)
    mx.flush()
    return M, outline


def stem(art, ctrl, w0, w1, pal, *, nat, n=10, bark=False, seed=3, outline=True):
    """A branch as a tapering ribbon along a smooth curve. Returns the sample points."""
    S = spline(ctrl, n)
    hw = taper(len(S), w0, w1, power=.8)
    art.path(ribbon_d(S, hw), pal["stem"], pal["line"] if outline else "none", .22)
    if bark:
        rnd = Random(seed)
        ns = unit_normals(S)
        bd = []
        for i in range(2, len(S) - 2, 2):
            for sgn in (-.5, .5):
                a = (S[i][0] + ns[i][0] * hw[i] * sgn, S[i][1] + ns[i][1] * hw[i] * sgn)
                b = (S[i + 2][0] + ns[i + 2][0] * hw[i + 2] * sgn * .8, S[i + 2][1] + ns[i + 2][1] * hw[i + 2] * sgn * .8)
                bd.append(f"M {pt(a)} L {pt(b)}")
        art.path(" ".join(bd), stroke=pal["bark"], sw=.12)
    return S


def crescent_d(c, r, ang, span, depth):
    """A thin crescent on the circle (c, r), centred on heading ang, spanning +/- span degrees."""
    a1, a2 = ang - span, ang + span
    p1 = (c[0] + r * cos(rad(a1)), c[1] + r * sin(rad(a1)))
    p2 = (c[0] + r * cos(rad(a2)), c[1] + r * sin(rad(a2)))
    r2 = r * (1 + depth)
    return f"M {pt(p1)} A {f2(r)} {f2(r)} 0 0 1 {pt(p2)} A {f2(r2)} {f2(r2)} 0 0 0 {pt(p1)} Z"


def berry(art, c, r, state, pal, *, nat, rnd):
    """A peppercorn: a sphere with a shaded lower right, a highlight and a fine wrinkle."""
    if nat:
        base, shadow = pal["berry"][state], pal["berry_dk"][state]
        art.path(circle_d(c[0], c[1], r), shadow, pal["line"], .16)
        art.path(circle_d(c[0] - r * .10, c[1] - r * .12, r * .86), base)
        if state == 3:
            # a dried peppercorn: a net of wrinkles, then a small dull highlight
            wd = []
            for k in range(7):
                w0 = rnd.random() * 360
                a0 = offset(c, w0, r * (.25 + .3 * rnd.random()))
                wd.append(f"M {pt(a0)} q {f2((rnd.random() - .5) * r * .8)} {f2((rnd.random() - .5) * r * .8)} "
                          f"{f2((rnd.random() - .5) * r)} {f2((rnd.random() - .5) * r)}")
            art.path(" ".join(wd), stroke=pal["wrinkle"][3], sw=.13)
            art.path(ellipse_d(c[0] - r * .34, c[1] - r * .38, r * .17, r * .1, -.7), C["ground"])
        else:
            art.path(ellipse_d(c[0] - r * .34, c[1] - r * .38, r * .24, r * .16, -.7), pal["hi"])
            w = rnd.random() * 360
            art.path(f"M {pt(offset(c, w, r * .35))} Q {pt(offset(c, w + 40, r * .6))} {pt(offset(c, w + 80, r * .4))}",
                     stroke=pal["wrinkle"][state], sw=.1)
    else:
        # ripe (0) and amber (1): the fruit ink; green (2) and dried (3): the leaf ink.
        # Each berry is solid, with a highlight cut out of it (no white fill is used).
        ink = pal["fruit"] if state in (0, 1) else pal["line"]
        hole = ellipse_d(c[0] - r * .36, c[1] - r * .40, r * .27, r * .16, -.7)
        art.path(circle_d(c[0], c[1], r) + " " + hole, ink, ink, .1, evenodd=True)


def spike(art, base, ang, length, turn, pal, *, nat, r0=2.4, seed=5, states=None, taper_to=.6, gravity=.9):
    """A hanging fruit spike of Piper nigrum: a thin rachis with berries packed in three columns
    (two behind, one in front), the berries getting smaller toward the tip."""
    rnd = Random(seed)
    R = grow(base, ang, length, turn, 30, gravity)
    art.path(ribbon_d(R, taper(len(R), .55, .25)), pal["line"] if not nat else pal["stem"], "none")
    ns = unit_normals(R)
    count = max(5, int(length / (r0 * .92)))
    cols = [(-.78, 0), (.78, 0), (0.0, 0)]
    items = []
    for k in range(count):
        t = (k + .5) / count
        i = min(len(R) - 1, int(t * (len(R) - 1)))
        r = r0 * lerp(1.0, taper_to, t) * (.94 + .12 * rnd.random())
        col = k % 3
        off = cols[col][0] * r
        cx = R[i][0] + ns[i][0] * off
        cy = R[i][1] + ns[i][1] * off
        st = states(t) if states else 0
        items.append((col, (cx, cy), r, st))
    for want in (0, 1, 2):          # the two back columns first, the front column last
        for col, c, r, st in items:
            if col == want:
                berry(art, c, r, st, pal, nat=nat, rnd=rnd)
    return R


def rule_line(art, y, x0, x1):
    """The ground rule: a straight butt-capped line."""
    art.path(f"M {f2(x0)} {f2(y)} L {f2(x1)} {f2(y)}", stroke=RULE, sw=RULE_W, cap="butt")
    art.rule = {"y": y, "x0": x0, "x1": x1, "width": RULE_W, "color": RULE}


# ---------------------------------------------------------------- palettes
# Two-ink palettes (sprigs and marks): one leaf ink and one fruit or flower ink.
INK_PEPPER = {"stem": C["stalk"], "line": C["stalk"], "vein": C["stalk"], "bark": C["stalk"],
              "fruit": C["ripe"], "rib": C["stalk"]}
INK_SAFFRON = {"stem": C["leaf_ink"], "line": C["leaf_ink"], "vein": C["leaf_ink"], "bark": C["leaf_ink"],
               "flower": C["leaf_ink"], "thread": C["red"], "gold": C["leaf_ink"], "anther": C["leaf_ink"]}
# Natural palettes (plates and the tailpiece).
NAT_PEPPER = {"lit": C["newwood"], "mid": C["ink"], "hi_leaf": C["young"], "vein": C["stalk"], "line": C["leaf_ink"],
              "rib": C["fiber"], "stem": C["newwood"], "bark": C["stalk"], "ground": C["ground"],
              "berry": [C["ripe"], C["amber"], C["unripe"], C["leaf_ink"]],
              "berry_dk": [C["red_dk"], C["accent"], C["stalk"], C["plum"]],
              "wrinkle": [C["red_dk"], C["accent"], C["stalk"], C["ground"]], "hi": C["stone"]}
NAT_SAFFRON = {"line": C["plum"], "vein": C["vein"], "stem": C["young"], "bark": C["leaf_ink"],
               "blade": C["sage"], "blade2": C["young"], "blade3": C["sage2"], "blade4": C["sage3"], "stripe": C["lip"],
               "tepal": [C["violet"], C["lilac"], C["mid"], C["light"]],
               "tepal_dk": [C["petal_dk"], C["petal_dk2"], C["bud"], C["mid"]],
               "thread": C["red"], "thread_ln": C["red_dk"], "thread_hi": C["red_lt"],
               "anther": C["gold_lt"], "anther_ln": C["gold_dk"], "gold": C["gold"],
               "tube": C["aril"], "corm": C["rhizome"], "corm_ln": C["rhizome_ln"], "ground": C["ground"],
               "bud": C["bud"], "throat": C["gold"], "rib": C["lip"]}



# ---------------------------------------------------------------- pepper parts
def node_ring(art, P, tang, pal, nat, size=1.3):
    """A swollen node with a thin collar line."""
    art.path(ellipse_d(P[0], P[1], size, size * .78, rad(tang + 90)), pal["stem"], pal["line"], .18)


def pepper_nodes(art, S, nodes, pal, nat, seed, only=None):
    """Hang leaves and spikes on the nodes of a stem S. Each node is a dict."""
    rnd = Random(seed)
    for nd in nodes:
        P, T = at_frac(S, nd["f"])
        tang = atan2(T[1], T[0]) * 180 / pi
        if only is None or only == "ring":
            node_ring(art, P, tang, pal, nat, nd.get("ring", .95))
        if "spike" in nd and only in (None, "spike"):
            sp = nd["spike"]
            sd = sp.get("side", 1)
            a0 = sp["abs"] if "abs" in sp else tang + sd * sp.get("rel", 70)
            pe = grow(P, a0, sp.get("pe", 3), sd * -20, 6, .4)
            art.path(ribbon_d(pe, taper(len(pe), .45, .35)), pal["stem"] if nat else pal["line"])
            spike(art, pe[-1], a0 - sd * 20, sp["len"], sp.get("turn", 0),
                  pal, nat=nat, r0=sp.get("r0", 2.2), seed=seed * 7 + int(nd["f"] * 997), states=sp.get("states"))
        if "leaf" in nd and only in (None, "leaf"):
            L = nd["leaf"]
            sd = L.get("side", -1)
            a0 = L["abs"] if "abs" in L else tang + sd * L.get("rel", 55)
            pet = grow(P, a0, L.get("pet", 3), -sd * L.get("pturn", 18), 6)
            art.path(ribbon_d(pet, taper(len(pet), .55, .38)), pal["stem"] if nat else pal["line"])
            _, outline = leaf(art, pet[-1], a0 - sd * L.get("pturn", 18), L["len"], L["w"], pal, nat=nat,
                              bend=L.get("bend", 0), tip=L.get("tip", 0), seed=seed * 5 + int(nd["f"] * 991),
                              sec=L.get("sec", 4), hatch=L.get("hatch", 1.0), shade=L.get("shade"))
            if not nat:
                art.hulls.append(outline)     # ink-mode leaves have no fill, so they hide what lies behind


def pepper_draw(art, S, nodes, pal, nat, seed):
    """Draw the leaves, spikes and nodes of a stem. In natural mode the opaque fills settle the
    order (spikes, leaves, nodes). In ink mode the leaves come first and the spikes are clipped
    behind them, so that no line of a berry crosses the lit half of a leaf."""
    if nat:
        for only in ("spike", "leaf", "ring"):
            pepper_nodes(art, S, nodes, pal, True, seed, only=only)
        return
    pepper_nodes(art, S, nodes, pal, False, seed, only="leaf")
    n = art.hide_hulls()
    pepper_nodes(art, S, nodes, pal, False, seed, only="spike")
    art.close_n(n)
    pepper_nodes(art, S, nodes, pal, False, seed, only="ring")


def shoot_tip(art, P, ang, pal, nat, size=3.0, seed=2):
    """A growing tip: a short stem that ends in a young leaf."""
    pts = grow(P, ang, size * 1.2, 20, 6)
    art.path(ribbon_d(pts, taper(len(pts), .45, .25)), pal["stem"] if nat else pal["line"])
    leaf(art, pts[-1], ang + 20, size * 2.6, size * 1.5, pal, nat=nat, seed=seed, sec=3, basal=(.45,), hatch=.7, lw=.22)


# ---------------------------------------------------------------- saffron parts
def band(art, M, o1, o2, fill, stroke="none", sw=.2):
    """The strip between two offsets (lists, one value per sample) on either side of a curve."""
    ns = unit_normals(M)
    a = [(p[0] + q[0] * u, p[1] + q[1] * u) for p, q, u in zip(M, ns, o1)]
    b = [(p[0] + q[0] * u, p[1] + q[1] * u) for p, q, u in zip(M, ns, o2)]
    return art.path(poly(a + b[::-1], close=True), fill, stroke, sw)


def blade(art, P, width, pal, *, nat, n=36, fill=None, stripe=True, tipfrac=.22):
    """A narrow crocus blade on four control points P: two margins with a pale stripe down the
    middle, tapering to a fine tip."""
    M = cubic(P[0], P[1], P[2], P[3], n)
    if not nat:
        width *= 1.35
    W = []
    for i in range(n + 1):
        t = i / n
        W.append(max(.0, width / 2 * min(1, (1 - t) / tipfrac) ** .9 * min(1, .25 + t * 3)))
    if nat:
        band(art, M, [-w for w in W], W, fill or pal["blade"], pal["line"], .2)
        sh = side_of_shade(M)
        band(art, M[1:], [0 for w in W[1:]], [sh * w * .92 for w in W[1:]], pal.get("blade_dk", C["newwood"]))
        if stripe:
            lo, hi = 2, int(n * .9)
            G = [w * .22 for w in W]
            band(art, M[lo:hi], [-g for g in G[lo:hi]], [g for g in G[lo:hi]], pal["stripe"])
    else:
        sh = side_of_shade(M)
        ns = unit_normals(M)
        lo, hi = 1, n + 1
        solid = [(p[0] + q[0] * sh * w, p[1] + q[1] * sh * w) for p, q, w in zip(M[lo:hi], ns[lo:hi], W[lo:hi])]
        art.path(poly(M[lo:hi] + solid[::-1], close=True), pal["line"], pal["line"], .12)
        lit = [(p[0] - q[0] * sh * w, p[1] - q[1] * sh * w) for p, q, w in zip(M[lo:hi], ns[lo:hi], W[lo:hi])]
        art.path(poly(lit) + " " + poly(M[lo:int(n * .9)]), stroke=pal["line"], sw=.17)
    return M


def tepal(art, base, ang, length, width, pal, *, nat, bend=0.0, tip=0.0, seed=1, hatch=1.0):
    """One crocus tepal: an obovate blade with a rounded tip and parallel veins."""
    return leaf(art, base, ang, length, width, pal, nat=nat, bend=bend, tip=tip, k=1.18, m=.52, asym=.96,
                sec=0, basal=(.28, .58), seed=seed, hatch=hatch, midrib=True, lw=.24, vein_w=.1)


def stigma(art, base, ang, length, turn, color, edge, *, nat, n=18, bold=1.0):
    """One stigma branch: a fine thread that arches out of the throat and flares at its end."""
    R = grow(base, ang, length, turn, n)
    hw = [(.12 + .34 * max(0.0, (i / (len(R) - 1) - .80) / .20) ** 1.2) * bold for i in range(len(R))]
    art.path(ribbon_d(R, hw), color, edge if nat else "none", .08)
    if nat:
        art.path(poly(R[2:int(len(R) * .78)]), stroke=C["red_lt"], sw=.1)


def anther(art, base, ang, length, pal, *, nat):
    """One stamen: a fine filament that ends in an elongated anther. Returns the outline of the
    anther, so that parts drawn later can be hidden behind it."""
    R = grow(base, ang, length, 6, 6)
    art.path(ribbon_d(R, taper(len(R), .16, .13)), pal["gold"] if nat else pal["line"])
    body = grow(R[-1], ang + 6, length * .42, 0, 4)
    hw = taper(len(body), .5, .3, bulge=.15)
    art.path(ribbon_d(body, hw), pal["anther"] if nat else pal["line"],
             pal["anther_ln"] if nat else pal["line"], .1 if nat else .16)
    return ribbon_pts(body, hw)


def crocus(art, at, scale, pal, *, nat, spec, tube=None, seed=3, rot=0.0):
    """An open crocus in side view: a goblet of oval tepals that stand side by side on a slim
    tube. `at` is the middle of the base of the cup, `rot` leans the flower (degrees, clockwise).
    spec keys: tepals as (offset across the base, angle from the axis, length, width, bend, tone,
    flare), listed FRONT to BACK; anthers (angle, length); stigmas (angle, length, turn). Each
    part is clipped by the ones in front of it, so no hidden line shows."""
    fp = dict(pal)
    if not nat:
        fp["line"] = fp["vein"] = pal["flower"]
    axis = -90 + rot
    nx, ny = heading(axis + 90)
    opened = 0
    mid = offset(at, axis, 4.0 * scale)
    for k, (off, a, ln, w, bd, tone, fl) in enumerate(spec["tepals"]):
        p = dict(fp)
        if nat:
            p["lit"], p["mid"] = pal["tepal"][tone], pal["tepal_dk"][tone]
        base = (at[0] + nx * off * scale, at[1] + ny * off * scale)
        M, outline = tepal(art, base, axis + a, ln * scale, w * scale, p, nat=nat, bend=bd * scale,
                           tip=fl * scale, seed=seed + k, hatch=1.4)
        art.clip_outside(outline)
        art.hulls.append(outline)
        opened += 1
        if k == 0:
            # the stamens stand behind the front tepal and in front of all the others
            for sa, sl in spec["anthers"]:
                body = anther(art, offset(at, axis, 1.5 * scale), axis + sa, sl * scale, fp, nat=nat)
                art.clip_outside(body)
                opened += 1
    for _ in range(opened):
        art.close_group()
    # the three red stigma branches arch out of the mouth of the cup, over the rim
    for a, ln, tn in spec["stigmas"]:
        stigma(art, offset(at, axis + a * .25, spec.get("mouth", 9.0) * scale), axis + a, ln * scale, tn,
               pal["thread"], pal.get("thread_ln", pal["thread"]), nat=nat, bold=spec.get("bold", 1.0))
    if tube:
        T = spline(tube, 8)
        art.path(ribbon_d(T, taper(len(T), .24 * scale, .4 * scale) if not nat else taper(len(T), .3 * scale, .46 * scale)),
                 pal["tube"] if nat else pal["line"], pal["line"] if nat else "none", .2)


def corm(art, at, size, pal, *, nat, seed=4):
    """A corm: a squat bulb with a few fibres from its neck and roots at its base, sitting on
    its base point `at`."""
    cx, cy = at[0], at[1] - size * .5
    d = (f"M {pt((cx, cy - size * .55))} C {pt((cx - size * .55, cy - size * .46))} {pt((cx - size * .62, cy + size * .1))} "
         f"{pt((cx - size * .42, cy + size * .46))} Q {pt((cx, cy + size * .58))} {pt((cx + size * .44, cy + size * .44))} "
         f"C {pt((cx + size * .64, cy + size * .08))} {pt((cx + size * .55, cy - size * .46))} {pt((cx, cy - size * .55))} Z")
    art.path(d, pal["corm"] if nat else "none", pal["line"], .24)
    fd = []
    for j in (-1.5, -.5, .5, 1.5):
        fd.append(f"M {pt((cx + j * size * .12, cy - size * .46))} C {pt((cx + j * size * .22, cy - size * .1))} "
                  f"{pt((cx + j * size * .26, cy + size * .2))} {pt((cx + j * size * .18, cy + size * .48))}")
    art.path(" ".join(fd), stroke=pal["corm_ln"] if nat else pal["line"], sw=.12)
    nd = []
    for j in (-2, -1, 0, 1, 2):
        nd.append(f"M {pt((cx + j * size * .09, cy - size * .52))} L {pt((cx + j * size * .2, cy - size * .96))}")
    art.path(" ".join(nd), stroke=pal["line"], sw=.13)


def bud(art, base, tip, pal, *, nat, size=1.0, seed=3):
    """A closed crocus: a slim tube that ends in a pointed, finely veined bud, on its own corm."""
    corm(art, (base[0], base[1] + 1.8), 3.6 * size, pal, nat=nat, seed=seed)
    T = spline([base, ((base[0] + tip[0]) / 2 + 1.5 * size, (base[1] + tip[1]) / 2 + 2), tip], 8)
    art.path(ribbon_d(T, taper(len(T), .3 * size, .45 * size)), pal["tube"] if nat else pal["line"], pal["line"] if nat else "none", .15)
    ang = atan2(tip[1] - T[-3][1], tip[0] - T[-3][0]) * 180 / pi
    p = dict(pal)
    if not nat:
        p["line"] = p["vein"] = pal["flower"]
    else:
        p["lit"], p["mid"] = pal["tepal"][1], pal["tepal_dk"][1]
    M, outline = tepal(art, tip, ang, 11 * size, 5.2 * size, p, nat=nat, bend=.8 * size, seed=seed, hatch=.8)
    art.hulls.append(outline)


def threads(art, items, pal, *, nat):
    """Harvested stigma threads lying on a rule: each is (start, angle, length, turn)."""
    for st, ang, ln, tn in items:
        stigma(art, st, ang, ln, tn, pal["thread"], pal.get("thread_ln", pal["thread"]), nat=nat)


CROCUS_A = {
    # the front tepal is foreshortened (it tilts toward the viewer), so the stamens rise above it
    "tepals": [(0.0, 0, 12.4, 6.8, .3, 0, 0), (-1.2, -17, 14.4, 6.4, -1.0, 1, -1.6), (1.3, 19, 14.0, 6.4, 1.0, 1, 1.6),
               (-2.2, -36, 12.4, 5.4, -1.4, 2, -2.4), (2.4, 38, 12.0, 5.4, 1.4, 2, 2.4)],
    "anthers": [(-8, 10.4), (3, 12.0), (12, 10.0)],
    "stigmas": [(-24, 10.5, -64), (4, 12, 46), (28, 9.5, 74)],
    "mouth": 8.0,
}

# ---------------------------------------------------------------- sprigs
def new_sprig(key, title):
    art = Art(key, title, 122, 36.8)
    return art


def sprig_pepper_1():
    art = new_sprig("sprig-pepper-1", "Pepper sprig, form 1")
    pal = INK_PEPPER
    ctrl = [(2.5, 36.4), (5, 29), (12, 23), (23, 19), (35, 20), (47, 15.5), (60, 17), (72, 13.5), (86, 16.5), (99, 21), (107, 19.5)]
    S = stem(art, ctrl, .62, .3, pal, nat=False, n=10, outline=False)
    nodes = [
        {"f": .12, "leaf": {"side": 1, "rel": 55, "len": 13.5, "w": 8.2, "pet": 2.5, "tip": -1.0}},
        {"f": .27, "leaf": {"side": -1, "rel": 58, "len": 15.5, "w": 9.4, "pet": 3.0, "bend": 1.0},
         "spike": {"side": 1, "rel": 72, "len": 14, "turn": -25, "r0": 1.35, "states": lambda t: 0 if t < .6 else 1}},
        {"f": .52, "leaf": {"side": -1, "rel": 52, "len": 15, "w": 9.2, "pet": 3.0, "tip": 1.0},
         "spike": {"side": 1, "rel": 80, "len": 13, "turn": 22, "r0": 1.3, "states": lambda t: 1 if t < .35 else 0}},
        {"f": .77, "leaf": {"side": -1, "rel": 50, "len": 12.5, "w": 7.8, "pet": 2.5, "bend": -.8}},
    ]
    pepper_draw(art, S, nodes, pal, False, 11)
    shoot_tip(art, S[-1], -12, pal, False, 2.8)
    rule_line(art, 36.4, 0, 122)
    return art




def sprig_pepper_2():
    """A pendant spray: the stem runs near the top and leaves and spikes hang from it."""
    art = new_sprig("sprig-pepper-2", "Pepper sprig, form 2")
    pal = INK_PEPPER
    ctrl = [(2.5, 36.4), (4, 26), (9, 13), (19, 8), (31, 10.5), (44, 7), (57, 9.5), (70, 6.5), (84, 9), (97, 7), (106, 9.5)]
    S = stem(art, ctrl, .62, .3, pal, nat=False, n=10, outline=False)
    nodes = [
        {"f": .17, "leaf": {"side": 1, "rel": 60, "len": 14, "w": 8.6, "pet": 2.5, "bend": -1.0}},
        {"f": .31, "spike": {"side": 1, "rel": 80, "len": 21, "turn": 15, "r0": 1.45, "pe": 2.5,
                             "states": lambda t: 0 if t < .45 else 2}},
        {"f": .46, "leaf": {"side": 1, "rel": 62, "len": 15.5, "w": 9.4, "pet": 2.5, "tip": 1.0}},
        {"f": .62, "spike": {"side": 1, "rel": 78, "len": 17, "turn": -14, "r0": 1.35, "pe": 2.5,
                             "states": lambda t: 2 if t < .5 else 0}},
        {"f": .77, "leaf": {"side": 1, "rel": 60, "len": 14.5, "w": 8.8, "pet": 2.5, "bend": -.8}},
    ]
    pepper_draw(art, S, nodes, pal, False, 21)
    shoot_tip(art, S[-1], 8, pal, False, 2.6, seed=5)
    rule_line(art, 36.4, 0, 122)
    return art


def sprig_pepper_3():
    """A creeping stem along the rule with a row of upright leaves and one short fruit spike."""
    art = new_sprig("sprig-pepper-3", "Pepper sprig, form 3")
    pal = INK_PEPPER
    ctrl = [(2.5, 36.4), (5, 30), (12, 27.5), (24, 29.5), (36, 26.5), (50, 28.5), (63, 25.5), (77, 27.5), (90, 25), (101, 26.5)]
    S = stem(art, ctrl, .62, .3, pal, nat=False, n=10, outline=False)
    nodes = [
        {"f": .14, "leaf": {"side": -1, "rel": 62, "len": 16, "w": 9.4, "pet": 3.5, "bend": 1.2}},
        {"f": .34, "leaf": {"side": -1, "rel": 52, "len": 21, "w": 12, "pet": 4, "tip": -1.5}},
        {"f": .52, "leaf": {"side": -1, "rel": 56, "len": 18, "w": 10.4, "pet": 3.5, "bend": -1.2},
         "spike": {"side": 1, "rel": 76, "len": 8, "turn": 10, "r0": 1.25, "pe": 1.5, "states": lambda t: 0}},
        {"f": .72, "leaf": {"side": -1, "rel": 58, "len": 17, "w": 10, "pet": 3.5, "tip": 1.4}},
        {"f": .88, "leaf": {"side": -1, "rel": 60, "len": 11, "w": 6.8, "pet": 2.5, "bend": .8}},
    ]
    pepper_draw(art, S, nodes, pal, False, 31)
    shoot_tip(art, S[-1], -12, pal, False, 2.4, seed=9)
    rule_line(art, 36.4, 0, 122)
    return art


def sprig_saffron_1():
    """A corm at the left end of the rule with three blades, a flower, and a bud on the right."""
    art = new_sprig("sprig-saffron-1", "Saffron sprig, form 1")
    pal = INK_SAFFRON
    crocus(art, (84, 21), 1.0, pal, nat=False, spec=CROCUS_A, tube=[(88, 34), (88, 31), (86, 27), (84, 21)], rot=-4)
    bud(art, (74, 34.4), (71, 21), pal, nat=False, size=.8)
    n = art.hide_hulls()
    blade(art, [(7, 34.4), (3, 18), (22, 3.5), (50, 11)], 1.7, pal, nat=False)
    blade(art, [(7, 34.4), (22, 24), (46, 20), (70, 30)], 1.5, pal, nat=False)
    blade(art, [(7, 34.4), (12, 26), (30, 25), (44, 33)], 1.4, pal, nat=False)
    blade(art, [(88, 34.4), (98, 27), (108, 25), (120, 31)], 1.5, pal, nat=False)
    blade(art, [(88, 34.4), (100, 31), (110, 31), (121, 35)], 1.3, pal, nat=False)
    art.close_n(n)
    corm(art, (7, 36.0), 5.0, pal, nat=False)
    corm(art, (88, 36.0), 4.2, pal, nat=False, seed=7)
    rule_line(art, 36.4, 0, 122)
    return art


def sprig_saffron_2():
    """A flower on a long tube from the corm at the left end, and a second clump with a bud."""
    art = new_sprig("sprig-saffron-2", "Saffron sprig, form 2")
    pal = INK_SAFFRON
    crocus(art, (38, 19), 1.0, pal, nat=False, spec=CROCUS_A, tube=[(9, 34), (20, 32), (30, 29), (36, 25), (38, 19)], rot=10)
    bud(art, (52, 34.4), (54, 22), pal, nat=False, size=.8, seed=5)
    n = art.hide_hulls()
    blade(art, [(7, 34.4), (0, 22), (4, 9), (14, 3.5)], 1.7, pal, nat=False)
    blade(art, [(7, 34.4), (16, 29), (34, 31), (50, 35)], 1.2, pal, nat=False)
    base = (66, 34.4)
    blade(art, [base, (62, 16), (80, 4), (104, 10)], 1.6, pal, nat=False)
    blade(art, [base, (78, 26), (98, 24), (118, 32)], 1.4, pal, nat=False)
    blade(art, [base, (70, 29), (82, 30), (98, 35)], 1.2, pal, nat=False)
    art.close_n(n)
    corm(art, (7, 36.0), 5.0, pal, nat=False)
    corm(art, (66, 36.0), 4.8, pal, nat=False, seed=3)
    rule_line(art, 36.4, 0, 122)
    return art


def sprig_saffron_3():
    """Two open flowers, one over the left corm and one in the middle, with blades between."""
    art = new_sprig("sprig-saffron-3", "Saffron sprig, form 3")
    pal = INK_SAFFRON
    crocus(art, (30, 19), .96, pal, nat=False, spec=CROCUS_A, tube=[(9, 34), (16, 32), (24, 28), (28, 24), (30, 19)], rot=-4)
    crocus(art, (68, 20), .98, pal, nat=False, spec=CROCUS_A, tube=[(60, 34), (62, 31), (66, 27), (67, 24), (68, 20)], rot=8)
    n = art.hide_hulls()
    blade(art, [(7, 34.4), (0, 22), (3, 11), (11, 4)], 1.6, pal, nat=False)
    blade(art, [(60, 34.4), (50, 26), (42, 14), (46, 6)], 1.4, pal, nat=False)
    blade(art, [(96, 34.4), (92, 20), (104, 8), (120, 12)], 1.5, pal, nat=False)
    blade(art, [(96, 34.4), (104, 27), (112, 27), (121, 33)], 1.3, pal, nat=False)
    art.close_n(n)
    corm(art, (7, 36.0), 5.0, pal, nat=False)
    corm(art, (60, 36.0), 4.6, pal, nat=False, seed=4)
    corm(art, (96, 36.0), 4.4, pal, nat=False, seed=2)
    rule_line(art, 36.4, 0, 122)
    return art


# ---------------------------------------------------------------- plates
def new_plate(key, title, w=122, h=288):
    return Art(key, title, w, h)


def ripening(a, b):
    """Berry state along a spike: ripe (0) to amber (1) to green (2) between fractions a and b."""
    return lambda t: 0 if t < a else (1 if t < b else 2)


def plate_pepper():
    art = new_plate("plate-pepper", "Black pepper (Piper nigrum), a fruiting vine")
    pal = NAT_PEPPER
    ground = 287.6
    # the stem zigzags from node to node and thins toward the tip
    ctrl = [(60, 279), (53, 268), (68, 252), (50, 232), (70, 212), (50, 192), (69, 172), (51, 152), (68, 132),
            (52, 112), (66, 92), (54, 72), (64, 52), (57, 34), (60, 16)]
    S0 = spline(ctrl, 10)
    sl = arclen(S0)

    def frac_at_y(y):
        best = min(range(len(S0)), key=lambda i: abs(S0[i][1] - y))
        return sl[best] / sl[-1]

    #  y of the node, side of the leaf, leaf length, relative angle, bend, spike (length, ripening) or None
    specs = [
        (258, -1, 38, 200, 2.0, (50, ripening(.34, .66))),
        (236, 1, 38, -18, -2.0, (44, ripening(.40, .72))),
        (212, -1, 40, 204, 2.0, (54, ripening(.28, .58))),
        (190, 1, 38, -22, -2.0, (40, ripening(.44, .76))),
        (166, -1, 38, 206, 2.5, (48, ripening(.24, .55))),
        (144, 1, 36, -26, -2.0, (34, ripening(.32, .62))),
        (120, -1, 34, 210, 2.0, (38, ripening(.30, .60))),
        (98, 1, 30, -32, -1.5, None),
        (76, -1, 26, 216, 1.5, (24, ripening(.2, .5))),
        (56, 1, 22, -40, -1.0, None),
        (38, -1, 16, 224, 1.0, None),
    ]
    S = stem(art, ctrl, 3.0, .8, pal, nat=True, n=10, bark=True, seed=4)
    nodes = []
    for k, (y, side, ln, rel, bd, sp) in enumerate(specs):
        nd = {"f": frac_at_y(y), "ring": 1.5,
              "leaf": {"side": side, "abs": rel, "len": ln, "w": ln * (.46 + .03 * (k % 3)), "pet": 5, "pturn": 22,
                       "bend": bd, "tip": side * 3.0, "sec": 6}}
        if sp:
            nd["spike"] = {"side": -side, "abs": (60 if side < 0 else 120), "pe": 4, "turn": 0, "r0": 2.7, "len": sp[0], "states": sp[1]}
        nodes.append(nd)
    pepper_draw(art, S, nodes, pal, True, 7)
    shoot_tip(art, S[-1], -80, pal, True, 4.5, seed=3)
    # the trunk flares into surface roots that run along the ground rule
    for dx, ln, w in [(-1, 40, 2.2), (-1, 24, 1.6), (1, 44, 2.3), (1, 28, 1.6), (-1, 12, 1.2), (1, 14, 1.2)]:
        pts = spline([(60, 274), (60 + dx * ln * .12, 280.5), (60 + dx * ln * .45, 285.4), (60 + dx * ln, 287.0)], 8)
        art.path(ribbon_d(pts, taper(len(pts), w, .25)), pal["stem"], pal["line"], .16)
        art.path(poly(pts[1:-2]), stroke=pal["bark"], sw=.14)
    # fruit on the ground: a few dried peppercorns and two green ones beside the base
    rnd = Random(12)
    for k, (x, y, r, st) in enumerate([(92, 284.6, 2.9, 3), (97.8, 284.8, 2.9, 3), (103.6, 284.7, 2.8, 3), (94.8, 279.0, 2.8, 3),
                                      (100.6, 279.2, 2.9, 3), (97.6, 273.4, 2.8, 3), (20, 284.7, 2.7, 2), (26, 284.7, 2.6, 2),
                                      (112, 284.8, 2.7, 1), (23, 279.6, 2.6, 2)]):
        berry(art, (x, y), r, st, pal, nat=True, rnd=rnd)
    rule_line(art, ground, 0, 122)
    return art


def plate_saffron():
    art = new_plate("plate-saffron", "Saffron crocus (Crocus sativus) at flowering")
    pal = NAT_SAFFRON
    leafp = dict(pal, line=C["leaf_ink"])
    ground = 287.6
    blades = [
        ([(28, 285), (14, 190), (2, 120), (12, 38)], 5.2, "blade2"),
        ([(32, 285), (60, 200), (78, 110), (58, 16)], 4.6, "blade3"),
        ([(30, 285), (40, 170), (26, 90), (38, 8)], 5.0, "blade"),
        ([(96, 285), (108, 200), (122, 140), (114, 66)], 4.2, "blade3"),
        ([(65, 285), (90, 214), (116, 140), (106, 50)], 4.6, "blade4"),
        ([(62, 285), (50, 170), (66, 80), (90, 8)], 5.2, "blade"),
        ([(63, 285), (44, 220), (26, 150), (44, 96)], 4.0, "blade2"),
        ([(94, 285), (84, 210), (88, 140), (82, 82)], 3.8, "blade2"),
    ]
    for P, w, tone in blades:
        blade(art, P, w, leafp, nat=True, fill=pal[tone])
    for x in (30, 64, 96):
        d = []
        for k, dx in enumerate((-9, -5, -2, 2, 5, 9)):
            d.append(f"M {f2(x + dx * .3)} {f2(ground - 2.2)} q {f2(dx * .9)} 1.1 {f2(dx * 1.8)} 1.8")
        art.path(" ".join(d), stroke=C["ground"], sw=.16)
    corm(art, (30, ground - .6), 9.0, pal, nat=True, seed=4)
    corm(art, (64, ground - .6), 10.0, pal, nat=True, seed=6)
    corm(art, (96, ground - .6), 8.0, pal, nat=True, seed=8)
    bud(art, (96, 281), (101, 226), pal, nat=True, size=2.4, seed=5)
    crocus(art, (42, 218), 2.7, pal, nat=True, spec=CROCUS_A, tube=[(30, 278), (30, 258), (35, 238), (42, 218)], rot=-8)
    crocus(art, (80, 164), 2.5, pal, nat=True, spec=CROCUS_A, tube=[(64, 278), (66, 244), (74, 204), (80, 164)], rot=12)
    threads(art, [((6, 285.2), -8, 28, -22), ((6.6, 285.4), -2, 30, -6), ((7.4, 285.8), 4, 27, 10), ((8, 286.0), 8, 24, 16),
                  ((6.2, 285.6), -14, 22, -28)], pal, nat=True)
    rule_line(art, ground, 0, 122)
    return art


# ---------------------------------------------------------------- stronger sprigs
STRONG_H = 144.8       # the rule is a band of 0.8 pt at the top; the plant hangs 144 pt below it


def hanging_vine(art, ctrl, nodes, pal, seed, w0=.85, w1=.4):
    S = stem(art, ctrl, w0, w1, pal, nat=False, n=10, outline=False)
    pepper_draw(art, S, nodes, pal, False, seed)
    return S


def sprig_pepper_strong():
    """The stronger pepper form: three vines hang from a creeping stem under the rule, which starts
    at its left end. Each vine carries leaves and fruit spikes (at most 122 wide, 144 below the rule)."""
    art = Art("sprig-pepper-strong", "Pepper sprig, stronger form", 122, STRONG_H)
    pal = INK_PEPPER
    top = stem(art, [(1.5, 2.2), (22, 3.4), (46, 2.6), (66, 3.8), (88, 3.0), (108, 4.4)], .9, .45, pal, nat=False, n=8, outline=False)
    # the long vine at the left end
    ctrl = [(3, 3), (5, 12), (14, 24), (27, 34), (30, 50), (21, 64), (16, 80), (24, 95), (35, 109), (34, 121), (30, 128)]
    hanging_vine(art, ctrl, [
        {"f": .12, "leaf": {"side": -1, "rel": 62, "len": 21, "w": 12.4, "pet": 3.5, "tip": 2.0, "sec": 5}},
        {"f": .25, "spike": {"side": -1, "rel": 78, "len": 30, "turn": -8, "r0": 1.8, "pe": 3, "states": ripening(.25, .5)}},
        {"f": .37, "leaf": {"side": 1, "rel": 62, "len": 21, "w": 12, "pet": 3.5, "tip": -2.0, "sec": 5}},
        {"f": .51, "spike": {"side": -1, "rel": 80, "len": 34, "turn": 6, "r0": 1.85, "pe": 3, "states": ripening(.3, .6)}},
        {"f": .61, "leaf": {"side": 1, "rel": 64, "len": 21, "w": 12.4, "pet": 3.5, "tip": -2.0, "sec": 5}},
        {"f": .73, "leaf": {"side": -1, "rel": 60, "len": 20, "w": 11.6, "pet": 3.5, "tip": 2.0, "sec": 5}},
        {"f": .77, "spike": {"side": 1, "rel": 78, "len": 26, "turn": -6, "r0": 1.75, "pe": 3, "states": ripening(.2, .45)}},
        {"f": .90, "leaf": {"side": -1, "rel": 58, "len": 15, "w": 8.6, "pet": 3, "tip": 1.5, "sec": 4}},
    ], pal, 41)
    # a shorter vine in the middle
    ctrl = [(62, 3.7), (60, 14), (69, 26), (72, 40), (65, 54), (62, 68), (68, 82), (72, 94)]
    hanging_vine(art, ctrl, [
        {"f": .16, "leaf": {"side": 1, "rel": 60, "len": 19, "w": 11, "pet": 3, "tip": -1.5, "sec": 5}},
        {"f": .32, "spike": {"side": 1, "rel": 80, "len": 28, "turn": 6, "r0": 1.7, "pe": 3, "states": ripening(.35, .65)}},
        {"f": .46, "leaf": {"side": -1, "rel": 60, "len": 18, "w": 10.6, "pet": 3, "tip": 1.5, "sec": 5}},
        {"f": .64, "leaf": {"side": 1, "rel": 62, "len": 17, "w": 10, "pet": 3, "tip": -1.5, "sec": 4}},
        {"f": .66, "spike": {"side": -1, "rel": 80, "len": 22, "turn": -6, "r0": 1.6, "pe": 3, "states": ripening(.2, .5)}},
        {"f": .86, "leaf": {"side": -1, "rel": 56, "len": 13, "w": 7.4, "pet": 2.5, "tip": 1.2, "sec": 3}},
    ], pal, 43, .7, .35)
    # a short vine at the right
    ctrl = [(99, 4.3), (98, 12), (104, 22), (108, 34), (102, 46), (100, 56)]
    hanging_vine(art, ctrl, [
        {"f": .2, "leaf": {"side": -1, "rel": 58, "len": 16, "w": 9.4, "pet": 3, "tip": 1.5, "sec": 4}},
        {"f": .38, "spike": {"side": 1, "rel": 80, "len": 22, "turn": 8, "r0": 1.55, "pe": 3, "states": ripening(.3, .6)}},
        {"f": .62, "leaf": {"side": -1, "rel": 58, "len": 14, "w": 8, "pet": 2.5, "tip": 1.2, "sec": 3}},
    ], pal, 47, .62, .32)
    shoot_tip(art, (30, 128), 100, pal, False, 2.2, seed=6)
    art.path("M 0 .4 L 122 .4", stroke=RULE, sw=RULE_W, cap="butt")
    art.rule = {"y": .4, "x0": 0, "x1": 122, "width": RULE_W, "color": RULE}
    return art


def sprig_saffron_strong():
    """The stronger saffron form: a bunch of crocus hung from the left end of the rule, as a
    harvest is hung to dry. The blades weep below the rule and two flowers nod, dangling their
    stigmas (at most 122 wide, 144 below the rule)."""
    art = Art("sprig-saffron-strong", "Saffron sprig, stronger form", 122, STRONG_H)
    pal = INK_SAFFRON
    art.open_group(f"translate(0 {f2(STRONG_H)}) scale(1 -1)")      # draw upright, then hang it
    AWAY[1] = -.8        # the flip turns the light over, so the shade must turn with it
    g = STRONG_H - 3.6           # the corm sits on the (flipped) rule
    def U(x, d):
        return (x, g - d)

    crocus(art, U(40, 62), 1.8, pal, nat=False, spec=CROCUS_A,
           tube=[U(10, 2), U(18, 20), U(32, 44), U(40, 62)], rot=-12)
    crocus(art, U(94, 34), 1.6, pal, nat=False, spec=CROCUS_A,
           tube=[U(72, 2), U(80, 10), U(88, 20), U(94, 34)], rot=14)
    bud(art, U(56, 2), U(52, 50), pal, nat=False, size=1.8, seed=7)
    n = art.hide_hulls()
    for pts, w in [
        ([(8, 0), (4, 40), (14, 94), (28, 132)], 2.6),
        ([(8, 0), (14, 34), (20, 66), (24, 96)], 2.0),
        ([(8, 0), (24, 22), (52, 38), (82, 46)], 2.0),
        ([(72, 0), (84, 28), (100, 64), (112, 96)], 2.1),
        ([(72, 0), (66, 40), (70, 84), (80, 122)], 2.1),
    ]:
        blade(art, [U(*q) for q in pts], w, pal, nat=False)
    art.close_n(n)
    corm(art, (8, g + 3.4), 6.2, pal, nat=False)
    corm(art, (72, g + 3.4), 5.6, pal, nat=False, seed=8)
    art.close_group()
    AWAY[1] = .8
    art.path("M 0 .4 L 122 .4", stroke=RULE, sw=RULE_W, cap="butt")
    art.rule = {"y": .4, "x0": 0, "x1": 122, "width": RULE_W, "color": RULE}
    return art


# ---------------------------------------------------------------- tailpiece and marks
NAT_POD = {"lit": C["petal_g"], "shade": C["sage"], "hi": C["lip"], "rib": C["stalk"], "line": C["leaf_ink"], "beak": C["stalk"],
           "seed": C["plum"], "aril": C["aril"], "dry": C["amber"], "dry_dk": C["rhizome_ln"]}


def pod(art, at, ang, length, half, *, seed_tone=False, dry=False):
    """A cardamom pod: a three-ribbed ovoid capsule with a short beak, drawn from its stalk end
    `at` along the heading ang."""
    P = NAT_POD
    art.open_group(f"translate({pt(at)}) rotate({f2(ang + 90)})")
    L, h = length, half
    body = (f"M 0 0 C {f2(-h * .9)} {f2(-L * .05)} {f2(-h * 1.12)} {f2(-L * .55)} {f2(-h * .52)} {f2(-L * .88)} "
            f"Q 0 {f2(-L * 1.02)} {f2(h * .52)} {f2(-L * .88)} "
            f"C {f2(h * 1.12)} {f2(-L * .55)} {f2(h * .9)} {f2(-L * .05)} 0 0 Z")
    art.path(body, P["dry"] if dry else P["lit"], P["line"], .26)
    # the shaded right half
    shade = (f"M 0 0 C {f2(h * .9)} {f2(-L * .05)} {f2(h * 1.12)} {f2(-L * .55)} {f2(h * .52)} {f2(-L * .88)} "
             f"Q {f2(h * .1)} {f2(-L * .98)} {f2(h * .05)} {f2(-L * .97)} "
             f"C {f2(h * .5)} {f2(-L * .6)} {f2(h * .5)} {f2(-L * .25)} 0 0 Z")
    art.path(shade, P["dry_dk"] if dry else P["shade"])
    if not dry:
        art.path(f"M {f2(-h * .50)} {f2(-L * .12)} C {f2(-h * .78)} {f2(-L * .36)} {f2(-h * .74)} {f2(-L * .66)} {f2(-h * .34)} {f2(-L * .86)} "
                 f"C {f2(-h * .50)} {f2(-L * .62)} {f2(-h * .52)} {f2(-L * .34)} {f2(-h * .50)} {f2(-L * .12)} Z", P["hi"])
    for k in (-.62, 0, .62):
        art.path(f"M {f2(k * h * .5)} {f2(-L * .05)} C {f2(k * h * 1.25)} {f2(-L * .30)} {f2(k * h * 1.2)} {f2(-L * .65)} {f2(k * h * .32)} {f2(-L * .93)}",
                 stroke=P["dry_dk"] if dry else P["rib"], sw=.2)
    art.path(f"M -.4 {f2(-L * .96)} L 0 {f2(-L - 1.4)} L .4 {f2(-L * .96)}", stroke=P["line"], sw=.24)
    art.close_group()


def seed_pod(art, at, ang, length, half):
    """An open cardamom capsule: the husk split to show the pale aril and a row of dark seeds."""
    P = NAT_POD
    art.open_group(f"translate({pt(at)}) rotate({f2(ang)})")
    L, h = length, half
    art.path(f"M {f2(-L / 2)} 0 C {f2(-L / 2)} {f2(-h * 1.3)} {f2(L / 2)} {f2(-h * 1.3)} {f2(L / 2)} 0 Z", P["dry"], P["line"], .24)
    art.path(f"M {f2(-L / 2 + 1)} -.2 C {f2(-L / 2 + 1)} {f2(-h * 1.0)} {f2(L / 2 - 1)} {f2(-h * 1.0)} {f2(L / 2 - 1)} -.2 Z", P["aril"], P["dry_dk"], .14)
    for k in range(7):
        x = lerp(-L / 2 + 3, L / 2 - 3, k / 6)
        y = -h * .5 - (.4 if k % 2 else 0)
        art.path(ellipse_d(x, y, 1.2, 1.05, .3 * (k % 3 - 1)), P["seed"], "none")
        art.path(ellipse_d(x - .3, y - .3, .35, .25), C["rhizome_ln"], "none")
    art.close_group()


def peppercorn_heap(art, cx, ground, pal, rnd):
    """An irregular heap of peppercorns: rows that thin out toward the top, each berry nudged
    off its place. Dark dried berries, a few ripe red and one amber."""
    r = 3.3
    rows = [(8, 0.0), (7, 5.6), (6, 11.2), (4, 16.4), (2, 21.2), (1, 25.4)]
    berries = []
    for n_, h in rows:
        for j in range(n_):
            x = cx + (j - (n_ - 1) / 2) * (2 * r - .5) + (rnd.random() - .5) * 1.2
            y = ground - r - h + (rnd.random() - .5) * .8
            berries.append((y, x))
    berries.sort(reverse=False)         # draw the high berries first, so the low ones lie in front
    for k, (y, x) in enumerate(berries):
        st = 0 if k in (9, 14, 21) else (1 if k == 17 else 3)
        berry(art, (x, y), r * (.94 + .12 * rnd.random()), st, pal, nat=True, rnd=rnd)


def sprig_tailpiece():
    """The tailpiece: the cargo (peppercorns, saffron threads, cardamom pods) on a rule, 72 pt
    tall and 216 pt wide, balanced on the centre line x = 108."""
    art = Art("tailpiece", "Tailpiece: peppercorns, saffron threads and cardamom pods", 216, 72)
    pal, sp = NAT_PEPPER, NAT_SAFFRON
    ground = 71.6
    top = ground - .4
    rnd = Random(77)
    # left: a pepper leaf and a short fruit spike behind a heap of peppercorns
    leaf(art, (40, 44), -140, 24, 13.5, pal, nat=True, bend=-1.5, tip=-3, seed=3, sec=5)
    leaf(art, (50, 40), -58, 26, 14, pal, nat=True, bend=1.5, tip=3, seed=5, sec=5)
    spike(art, (54, 40), -8, 19, 70, pal, nat=True, r0=1.9, seed=8, states=ripening(.3, .6), gravity=.2)
    peppercorn_heap(art, 46, top, pal, rnd)
    for x, y, st in ((12, top - 2.8, 2), (19, top - 2.7, 3), (84, top - 2.8, 3)):
        berry(art, (x, y), 2.8, st, pal, nat=True, rnd=rnd)
    # centre: a crocus on its corm with two blades, and two small bundles of harvested threads
    leafp = dict(sp, line=C["leaf_ink"])
    blade(art, [(106, top), (98, 50), (92, 30), (97, 10)], 3.0, leafp, nat=True, fill=sp["blade2"])
    blade(art, [(110, top), (118, 50), (126, 30), (120, 12)], 3.0, leafp, nat=True, fill=sp["blade"])
    corm(art, (108, top), 6.0, sp, nat=True, seed=4)
    crocus(art, (108, 31), 1.5, sp, nat=True, spec=CROCUS_A, tube=[(108, top - 5), (108, 52), (108, 31)], rot=0)
    for x0, sgn, lens in ((88, -1, (22, 18, 15)), (127, 1, (7, 6, 5))):
        for k, (dy, tn) in enumerate(((.5, -10), (1.3, 6), (2.1, -4))):
            ang = 180 if sgn < 0 else 0
            stigma(art, (x0, top - 1.0 - dy * 1.5), ang + (4 if k % 2 else -3) * sgn, lens[k], tn * sgn, sp["thread"], sp["thread_ln"],
                   nat=True, bold=1.4)
    # right (moved left to balance the heap): two cardamom leaves behind a heap of three pods and an
    # open capsule. Each pod and the capsule rests on the rule or on another pod.
    art.open_group("translate(-7 0)")
    leaf(art, (203, top - 2), -104, 44, 10.5, pal, nat=True, bend=-2, tip=-3, seed=11, sec=7, basal=(.5,))
    leaf(art, (206, top - 2), -86, 38, 9.5, pal, nat=True, bend=1.5, tip=2, seed=12, sec=6, basal=(.5,))
    pod(art, (140, top - 4.5), -2, 36, 5.4)
    pod(art, (150, top - 14.9), -14, 33, 5.2, dry=True)
    pod(art, (176, top - 10.7), 188, 31, 5.0)
    seed_pod(art, (183, top - .1), 0, 24, 6.4)
    art.close_group()
    rule_line(art, ground, 0, 216)
    return art


def vine_tail_pepper(size):
    """Three compositions of a fruiting pepper vine."""
    h = {"s": 72, "m": 108, "l": 144}[size]
    art = Art(f"tail-pepper-{size}", "Pepper vine", 216, h)
    pal = NAT_PEPPER
    art.open_group("translate(1.4 0)" if size == "s" else "translate(0 0)")
    if size == "s":
        branches = [[(20, h-4), (48, h-23), (91, h-27), (130, h-23), (194, h-5)]]
        leaves = [(42,h-19,-135,28), (69,h-26,-76,32), (99,h-27,-100,38), (133,h-23,-62,29), (167,h-13,-42,25)]
        spikes = [(72,h-26,80,18), (142,h-19,105,17)]
    elif size == "m":
        branches = [[(108,h-3), (108,h-27), (106,h-44), (108,h-58)],
                    [(108,h-40), (80,h-37), (48,h-50), (23,h-67)],
                    [(108,h-40), (137,h-36), (169,h-50), (193,h-65)]]
        leaves = [(107,h-55,-95,40), (82,h-39,-142,32), (58,h-46,-125,28), (134,h-39,-38,33), (158,h-47,-55,29), (107,h-21,-150,25)]
        spikes = [(68,h-44,85,23), (145,h-44,95,24), (110,h-54,75,20)]
    else:
        branches = [[(108,h-3),(100,h-28),(113,h-54),(100,h-79),(108,h-112)],
                    [(104,h-36),(70,h-42),(46,h-63),(23,h-73)],
                    [(108,h-67),(140,h-72),(167,h-87),(193,h-99)]]
        leaves = [(106,h-108,-90,31), (101,h-81,-145,32), (109,h-65,-32,35), (101,h-43,-150,30), (66,h-46,-135,31), (47,h-62,-122,29), (142,h-73,-46,32), (167,h-86,-55,28)]
        spikes = [(84,h-48,85,30), (128,h-73,95,33), (158,h-86,80,26), (104,h-98,100,25)]
    for branch in branches:
        stem(art, branch, 1.4, .45, pal, nat=True, bark=True)
    for i, (x,y,ang,length) in enumerate(spikes):
        spike(art, (x,y), ang, length, 8, pal, nat=True, r0=1.6, seed=i+15, states=ripening(.25,.65))
    for i, (x,y,ang,length) in enumerate(leaves):
        leaf(art, (x,y), ang, length, length*.47, pal, nat=True, bend=1.2, seed=i+5, sec=5)
    art.close_group()
    rule_line(art, h-.4, 0, 216)
    return art


def vine_tail_saffron(size):
    """Three clumps of saffron crocus with corms and blades."""
    h = {"s": 72, "m": 108, "l": 144}[size]
    art = Art(f"tail-saffron-{size}", "Saffron crocus clump", 216, h)
    pal = NAT_SAFFRON
    leafp = dict(pal, line=C["leaf_ink"])
    if size == "s":
        flowers = [(69,39,1.0,-8), (108,30,1.15,0), (148,39,1.0,8)]
        buds = []
        blades = [(63,25,8), (76,49,22), (105,84,7), (112,132,10), (144,167,9), (151,191,20)]
    elif size == "m":
        flowers = [(57,66,1.05,-10), (84,48,1.3,-5), (111,39,1.45,2), (145,58,1.2,9)]
        buds = [(161,56,1.0)]
        blades = [(58,22,18), (65,43,5), (84,72,16), (106,98,5), (115,134,10), (145,174,5), (161,194,21)]
    else:
        flowers = [(53,96,1.15,-12), (80,75,1.4,-5), (110,53,1.65,0), (139,80,1.35,7), (162,99,1.05,12)]
        buds = [(67,74,1.15), (151,64,1.15)]
        blades = [(53,20,29), (66,39,10), (80,68,6), (106,94,6), (115,124,13), (140,158,5), (161,177,14), (168,196,32)]
    for i,(x,tipx,tipy) in enumerate(blades):
        blade(art, [(x,h-3), (x+(tipx-x)*.3,h*.65), (tipx,h*.30), (tipx,tipy)], 2.1+i%2*.3, leafp, nat=True, fill=pal["blade2" if i%2 else "blade"])
    for i,(x,y,scale,rot) in enumerate(flowers):
        corm(art, (x,h-1), 5.5, pal, nat=True, seed=i)
        crocus(art, (x,y), scale, pal, nat=True, spec=CROCUS_A, tube=[(x,h-5),(x,h*.72),(x,y)], seed=i+2, rot=rot)
    for i,(x,y,scale) in enumerate(buds):
        bud(art, (x,h-3), (x,y), pal, nat=True, size=scale, seed=i+8)
    rule_line(art, h-.4, 0, 216)
    return art


def tail_pepper_s(): return vine_tail_pepper("s")
def tail_pepper_m(): return vine_tail_pepper("m")
def tail_pepper_l(): return vine_tail_pepper("l")
def tail_saffron_s(): return vine_tail_saffron("s")
def tail_saffron_m(): return vine_tail_saffron("m")
def tail_saffron_l(): return vine_tail_saffron("l")


def mark_pepper():
    """A legend mark of pepper: a leaf and a short hanging spike of berries (about 9 x 10 pt)."""
    art = Art("mark-pepper", "Legend mark: pepper", 9, 10)
    pal = INK_PEPPER
    art.open_group("translate(.5 .45) scale(.92)")
    leaf(art, (2.5, 5.6), -52, 6.2, 4.2, pal, nat=False, bend=.3, seed=2, sec=2, basal=(.5,), hatch=.6, lw=.3, vein_w=.12)
    art.path("M 2.5 5.2 Q 4.8 4.8 6.2 5.4 L 6.2 6.2", stroke=pal["line"], sw=.4)
    for x, y, r in [(6.2, 6.9, .85), (7.2, 8.0, .85), (6.1, 8.9, .8), (7.3, 9.1, .5)]:
        art.path(circle_d(x, y, r), pal["fruit"], "none")
    art.close_group()
    return art


def mark_saffron():
    """A legend mark of saffron: a small crocus cup and three red threads (about 9 x 10 pt)."""
    art = Art("mark-saffron", "Legend mark: saffron", 9, 10)
    pal = INK_SAFFRON
    art.open_group("translate(.5 .45) scale(.92)")
    art.path("M 4.5 9.7 L 4.5 6.0", stroke=pal["line"], sw=.55)
    for ang, ln, w, tp in ((-32, 5.2, 3.0, -.8), (32, 5.2, 3.0, .8), (0, 5.8, 3.4, 0)):
        leaf(art, (4.5, 6.2), -90 + ang, ln, w, pal, nat=False, tip=tp, k=1.18, m=.52, asym=.96, sec=0, basal=(), hatch=0,
             seed=3 + ang, midrib=False, lw=.3)
    for ang, tn in ((-20, -40), (2, 14), (22, 40)):
        stigma(art, (4.5, 4.2), -90 + ang, 3.2, tn, pal["thread"], pal["thread"], nat=False, n=8, bold=.9)
    art.close_group()
    return art


# ---------------------------------------------------------------- the item list
# Each item: key, drawing function, kind, plant, ink mode, and the slot it must fit.
# Slot sizes are in pt. "above" counts from the top edge of the rule; "below" from its bottom edge.
SPRIG_W, SPRIG_ABOVE = 122.0, 36.0
ITEMS = [
    ("plate-pepper", plate_pepper, "part-plate", "pepper", "natural", {"w": 122, "h": 288}),
    ("plate-saffron", plate_saffron, "part-plate", "saffron", "natural", {"w": 122, "h": 288}),
    ("sprig-pepper-1", sprig_pepper_1, "sprig", "pepper", "two-ink", {"w": SPRIG_W, "above": SPRIG_ABOVE}),
    ("sprig-pepper-2", sprig_pepper_2, "sprig", "pepper", "two-ink", {"w": SPRIG_W, "above": SPRIG_ABOVE}),
    ("sprig-pepper-3", sprig_pepper_3, "sprig", "pepper", "two-ink", {"w": SPRIG_W, "above": SPRIG_ABOVE}),
    ("sprig-saffron-1", sprig_saffron_1, "sprig", "saffron", "two-ink", {"w": SPRIG_W, "above": SPRIG_ABOVE}),
    ("sprig-saffron-2", sprig_saffron_2, "sprig", "saffron", "two-ink", {"w": SPRIG_W, "above": SPRIG_ABOVE}),
    ("sprig-saffron-3", sprig_saffron_3, "sprig", "saffron", "two-ink", {"w": SPRIG_W, "above": SPRIG_ABOVE}),
    ("sprig-pepper-strong", sprig_pepper_strong, "sprig-strong", "pepper", "two-ink", {"w": 122, "below": 144}),
    ("sprig-saffron-strong", sprig_saffron_strong, "sprig-strong", "saffron", "two-ink", {"w": 122, "below": 144}),
    ("tailpiece", sprig_tailpiece, "tailpiece", "pepper, saffron, cardamom", "natural", {"w": 216, "h": 72}),
    ("tail-pepper-s", tail_pepper_s, "vine-tailpiece", "pepper", "natural", {"w": 216, "h": 72}),
    ("tail-pepper-m", tail_pepper_m, "vine-tailpiece", "pepper", "natural", {"w": 216, "h": 108}),
    ("tail-pepper-l", tail_pepper_l, "vine-tailpiece", "pepper", "natural", {"w": 216, "h": 144}),
    ("tail-saffron-s", tail_saffron_s, "vine-tailpiece", "saffron", "natural", {"w": 216, "h": 72}),
    ("tail-saffron-m", tail_saffron_m, "vine-tailpiece", "saffron", "natural", {"w": 216, "h": 108}),
    ("tail-saffron-l", tail_saffron_l, "vine-tailpiece", "saffron", "natural", {"w": 216, "h": 144}),
    ("mark-pepper", mark_pepper, "legend-mark", "pepper", "two-ink", {"h": 10}),
    ("mark-saffron", mark_saffron, "legend-mark", "saffron", "two-ink", {"h": 10}),
]

# Agent session hours. The session ran from 13:48 to about 15:02 on 2026-11-13 (1.2 hours). The
# split between items is an estimate. They are constants, so that a rebuild gives the same record.
# HOURS_SHARED is the time for the shared drawing code (leaf, stem, berry, crocus and blade), the
# build, the record, the contact sheet and the tests, which belongs to no single item.
HOURS = {
    "plate-pepper": 0.14, "plate-saffron": 0.11,
    "sprig-pepper-1": 0.07, "sprig-pepper-2": 0.02, "sprig-pepper-3": 0.02,
    "sprig-saffron-1": 0.12, "sprig-saffron-2": 0.02, "sprig-saffron-3": 0.02,
    "sprig-pepper-strong": 0.08, "sprig-saffron-strong": 0.08,
    "tailpiece": 0.13, "mark-pepper": 0.03, "mark-saffron": 0.03,
}
HOURS.update({f"tail-{plant}-{size}": 0 for plant in ("pepper", "saffron") for size in "sml"})
HOURS_SHARED = 0.33
SHEET_DPI = 144

TWO_INK_LIMIT = 2      # leaf ink + fruit or flower ink, not counting the ground rule


def preview_png(svg, png, scale=6, bg="#fbf8ef"):
    subprocess.run(["rsvg-convert", "-z", str(scale), "-b", bg, "--format", "png", "-o", str(png), str(svg)], check=True)


# ---------------------------------------------------------------- analysis (PyMuPDF, Pillow)
def hexc(rgb):
    return "#" + "".join(f"{round(v * 255):02x}" for v in rgb)


def specimen_ramp_colors():
    """The colors of the botanical.specimen ramps in tokens/colors.json (lower case), or None."""
    f = ROOT / "tokens" / "colors.json"
    if not f.exists():
        return None
    ramps = json.loads(f.read_text())["botanical"]["specimen"]
    return {v["$value"].lower() for plant in ("saffron", "pepper") for v in ramps[plant].values()
            if isinstance(v, dict) and "$value" in v}


def existing_colors():
    """The colors of the existing plates: the cardamom record, the saffron source, the pepper
    source and the botanical.specimen ramps. Returns None when the study files are missing."""
    import re
    base = ROOT / "docs" / "research" / "2026-11-pdf-quality" / ".research"
    files = {
        "cardamom": base / "design-overhaul" / "plates" / "record.json",
        "saffron": base / "botanical-revision" / "saffron" / "make_saffron.py",
        "pepper": base / "botanical-revision" / "pepper" / "pepper-spread.tex",
        "tokens": ROOT / "tokens" / "colors.json",
    }
    if not all(f.exists() for f in files.values()):
        return None
    found = set()
    found |= {c.lower() for c in json.loads(files["cardamom"].read_text())["colors"]}
    found |= {c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}", files["saffron"].read_text())}
    found |= {"#" + c.lower() for c in re.findall(r"\{HTML\}\{([0-9A-Fa-f]{6})\}", files["pepper"].read_text())}
    ramps = json.loads(files["tokens"].read_text())["botanical"]["specimen"]
    for plant in ("saffron", "pepper"):
        for v in ramps[plant].values():
            if isinstance(v, dict) and "$value" in v:
                found.add(v["$value"].lower())
    return found


def pdf_facts(pdf, rule=None):
    """Fonts, images, colors and the ink box of a one-page PDF (box in pt, 8 px per pt). With a
    rule, "plant_bbox_pt" is the ink box of the plant alone (the rule band is cleared)."""
    import fitz
    from PIL import Image
    doc = fitz.open(pdf)
    page = doc[0]
    colors = set()
    for d in page.get_drawings():
        for key in ("fill", "color"):
            if d.get(key) is not None:
                colors.add(hexc(d[key]))
    pix = page.get_pixmap(dpi=576, alpha=True)
    img = Image.frombytes("RGBA", (pix.width, pix.height), pix.samples)
    alpha = img.getchannel("A").point(lambda v: 255 if v > 24 else 0)
    bbox = alpha.getbbox()
    plant = None
    if rule:
        from PIL import ImageDraw
        clear = alpha.copy()
        ImageDraw.Draw(clear).rectangle([0, int((rule["y"] - rule["width"] / 2 - .1) * 8),
                                         clear.size[0], int((rule["y"] + rule["width"] / 2 + .1) * 8) + 1], fill=0)
        pb = clear.getbbox()
        plant = [round(v / 8, 2) for v in pb] if pb else None
    pix2 = page.get_pixmap(dpi=144, alpha=False)
    rgb = Image.frombytes("RGB", (pix2.width, pix2.height), pix2.samples)
    ink_pt2 = sum(1 for pixel in rgb.get_flattened_data() if min(pixel) < 245) / 4
    facts = {
        "ink_pt2": ink_pt2,
        "plant_bbox_pt": plant,
        "pages": len(doc), "fonts": len(page.get_fonts()), "images": len(page.get_images(full=True)),
        "page_pt": [round(page.rect.width, 2), round(page.rect.height, 2)],
        "colors": sorted(colors),
        "ink_bbox_pt": [round(v / 8, 2) for v in bbox] if bbox else None,
        "bytes": Path(pdf).stat().st_size,
    }
    doc.close()
    return facts


def fit_report(kind, slot, facts, rule):
    """Test that an item fits its slot. Returns a list of failures (empty list = fits)."""
    bad = []
    w, h = facts["page_pt"]
    x0, y0, x1, y1 = facts["ink_bbox_pt"]
    tol = .02
    if "w" in slot and w > slot["w"] + tol:
        bad.append(f"page width {w} > {slot['w']}")
    if x0 < -tol or x1 > w + .5:
        bad.append(f"ink x {x0}..{x1} outside the page width {w}")
    if kind in ("part-plate", "tailpiece", "vine-tailpiece"):
        if abs(h - slot["h"]) > tol or abs(w - slot["w"]) > tol:
            bad.append(f"page {w} x {h} is not {slot['w']} x {slot['h']}")
        if y1 > h + .5:
            bad.append("ink below the page")
        if abs(y1 - h) > .6:
            bad.append("the ground rule does not touch the foot of the page")
    if facts.get("plant_bbox_pt"):
        px0, py0, px1, py1 = facts["plant_bbox_pt"]
        if px1 > w - .3:
            bad.append(f"plant ink reaches the right edge (x1 {px1}), so the page may clip it")
        if kind != "sprig-strong" and py0 < .2:
            bad.append(f"plant ink reaches the top edge (y0 {py0}), so the page may clip it")
        if kind == "sprig-strong" and py1 > h - .2:
            bad.append(f"plant ink reaches the foot edge (y1 {py1}), so the page may clip it")
    if kind == "sprig":
        top = rule["y"] - rule["width"] / 2          # top edge of the rule
        if top - y0 > slot["above"] + .3:
            bad.append(f"plant {top - y0:.2f} pt above the rule, limit {slot['above']}")
        if y1 > h + .5:
            bad.append("ink below the page")
    if kind == "sprig-strong":
        bottom = rule["y"] + rule["width"] / 2       # bottom edge of the rule
        if y1 - bottom > slot["below"] + .3:
            bad.append(f"plant {y1 - bottom:.2f} pt below the rule, limit {slot['below']}")
        if y0 < -.3:
            bad.append("ink above the page (a plant above the rule)")
    if kind == "legend-mark":
        if (y1 - y0) > slot["h"] + .2:
            bad.append(f"mark {y1 - y0:.2f} pt tall, limit {slot['h']}")
        if y0 < .05 or y1 > h - .05 or x0 < .05 or x1 > w - .05:
            bad.append(f"mark ink {facts['ink_bbox_pt']} touches the page edge (it may be clipped)")
    if kind == "tailpiece" and facts.get("plant_bbox_pt"):
        px0, _, px1, _ = facts["plant_bbox_pt"]
        cx = (px0 + px1) / 2
        if abs(cx - w / 2) > 3.0:
            bad.append(f"plant centre {cx:.2f} is not the page centre {w / 2} (limit 3 pt)")
    if kind == "vine-tailpiece":
        if not facts.get("plant_bbox_pt"):
            bad.append("plant ink is missing")
        else:
            px0, py0, px1, py1 = facts["plant_bbox_pt"]
            if abs((px0 + px1) / 2 - w / 2) > 1:
                bad.append("plant centre is more than 1 pt from the centre")
            if (py1 - py0) < .85 * h:
                bad.append("plant height is less than 85 percent of the box")
        if facts["ink_pt2"] > .20 * w * h:
            bad.append("ink area is more than 20 percent of the box")
        if set(facts["colors"]) - {v.lower() for v in C.values()}:
            bad.append("color is not in C")
    return bad


# ---------------------------------------------------------------- build, record and sheet
def rsvg_version():
    out = subprocess.run(["rsvg-convert", "--version"], capture_output=True, text=True, check=True).stdout
    return out.splitlines()[0].strip()


def build_items(out):
    """Draw each item into the folder `out`: one SVG and one PDF each. Returns the facts."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("SOURCE_DATE_EPOCH", EPOCH)
    known = existing_colors()
    ramp = specimen_ramp_colors()
    rows = []
    for key, fn, kind, plant, mode, slot in ITEMS:
        art = fn()
        assert art.key == key, (art.key, key)
        svg = art.write(out)
        pdf = out / f"{key}.pdf"
        subprocess.run(["rsvg-convert", "--format", "pdf", "--output", str(pdf), str(svg)], check=True)
        rule = art.rule
        facts = pdf_facts(pdf, rule)
        rule_color = rule["color"].lower() if rule else None
        inks = [c for c in facts["colors"] if c != rule_color]
        fails = fit_report(kind, slot, facts, rule)
        rows.append({
            "key": key, "kind": kind, "plant": plant, "mode": mode,
            "svg": f"{key}.svg", "pdf": f"{key}.pdf",
            "size_pt": facts["page_pt"], "slot_pt": slot,
            "ink_bbox_pt": facts["ink_bbox_pt"], "plant_bbox_pt": facts["plant_bbox_pt"], "ink_pt2": facts["ink_pt2"],
            "fits_slot": not fails, "fit_failures": fails,
            "rule": rule, "inks": inks, "colors": facts["colors"],
            "new_colors": sorted(c for c in facts["colors"] if known is not None and c not in known),
            "outside_specimen_ramps": sorted(c for c in facts["colors"] if ramp is not None and c not in ramp),
            "fonts": facts["fonts"], "images": facts["images"], "pdf_bytes": facts["bytes"],
            "hours": HOURS[key],
        })
    return rows


def contact_sheet(rows, out, dpi=SHEET_DPI):
    """One JPEG with every item at true size (dpi px per inch; 144 dpi = 2 px per pt), each in its
    slot frame. The legend marks also get an 8 times inset. Needs PyMuPDF and Pillow."""
    import fitz
    from PIL import Image, ImageDraw, ImageFont
    k = dpi / 72.0
    font = ImageFont.load_default(size=13)

    def render(key, extra=1.0):
        doc = fitz.open(Path(out) / f"{key}.pdf")
        pix = doc[0].get_pixmap(matrix=fitz.Matrix(k * extra, k * extra), alpha=False)
        doc.close()
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)

    by = {r["key"]: r for r in rows}
    W, H = 1500, 1900
    sheet = Image.new("RGB", (W, H), "#ffffff")
    dr = ImageDraw.Draw(sheet)

    def put(key, x, y, label=None, extra=1.0):
        im = render(key, extra)
        sheet.paste(im, (x, y))
        dr.rectangle([x - 1, y - 1, x + im.size[0], y + im.size[1]], outline="#d6d2c6")
        r = by[key]
        dr.text((x, y + im.size[1] + 5), label or f"{key}  {r['size_pt'][0]:g} x {r['size_pt'][1]:g} pt", fill="#555555", font=font)
        return im.size

    x = 24
    for key in ("plate-pepper", "plate-saffron", "sprig-pepper-strong", "sprig-saffron-strong"):
        put(key, x, 30)
        x += int(122 * k) + 36
    y = 30 + int(288 * k) + 52
    ys = y
    for col, plant in enumerate(("pepper", "saffron")):
        yy = ys
        for n in (1, 2, 3):
            sz = put(f"sprig-{plant}-{n}", 24 + col * (int(122 * k) + 36), yy)
            yy += sz[1] + 30
    xt = 24 + 2 * (int(122 * k) + 36) + 8
    put("tailpiece", xt, ys)
    ym = ys + int(72 * k) + 50
    xs = xt
    for key in ("mark-pepper", "mark-saffron"):
        put(key, xs, ym, label=key)
        big = render(key, 8)
        sheet.paste(big, (xs + 110, ym))
        dr.rectangle([xs + 109, ym - 1, xs + 110 + big.size[0], ym + big.size[1]], outline="#d6d2c6")
        dr.text((xs + 110, ym + big.size[1] + 5), "same mark, 8 times", fill="#555555", font=font)
        xs += 110 + big.size[0] + 50
    for col, plant in enumerate(("pepper", "saffron")):
        y = 1130
        for size in "sml":
            key = f"tail-{plant}-{size}"
            dim = put(key, 24 + col * 500, y)
            y += dim[1] + 30
    dr.text((24, H - 26), f"Ledger & Leaf art, P-16. Each item at true size, {dpi} px per inch ({k:g} px per pt). Frames show the page of each item.",
            fill="#555555", font=font)
    sheet.save(Path(out) / "sheet.jpg", quality=86, optimize=True, subsampling=0)


def write_record(rows, out):
    allc = sorted({c for r in rows for c in r["colors"]})
    known = existing_colors()
    rec = {
        "step": "P-16",
        "title": "Ledger & Leaf art: plates, sprigs, tailpiece and legend marks",
        "source": "scripts/make_art.py",
        "method": "Original vector paths in SVG (Python standard library), then rsvg-convert to PDF. "
                  "No Florilegium code, path or picture. No raster image.",
        "renderer": rsvg_version(),
        "source_date_epoch": os.environ.get("SOURCE_DATE_EPOCH", EPOCH),
        "units": "pt (1 drawing unit = 1 pt)",
        "ground_rule": {"color": RULE, "width_pt": RULE_W,
                        "note": "Every plate, sprig and the tailpiece includes its ground rule. A standing item "
                                "has the rule at the foot of its page. A stronger sprig has the rule at the "
                                "top of its page and hangs below it. The rule is a separate role, not a leaf ink."},
        "sprig_ink_rule": f"A sprig or a legend mark paints {TWO_INK_LIMIT} inks at most (one leaf ink and one fruit "
                          "or flower ink), plus the ground rule.",
        "colors_all": allc,
        "new_colors": sorted(c for c in allc if known is not None and c not in known),
        "color_sources": "cardamom plates/record.json, make_saffron.py, pepper-spread.tex, tokens/colors.json botanical.specimen",
        "p14_ramp_values": {
            "note": "Step P-14 needs ramp values for the art. These colors are in the art but not in the "
                    "botanical.specimen ramps of tokens/colors.json. Each one is a color of an existing "
                    "plate (the cardamom record, make_saffron.py or pepper-spread.tex). P-14 can add them as "
                    "named art inks. The ramps hold " + str(len(specimen_ramp_colors() or [])) + " colors.",
            "colors_outside_specimen_ramps": sorted(c for c in allc if specimen_ramp_colors() is not None and c not in specimen_ramp_colors()),
            "colors_in_specimen_ramps": sorted(c for c in allc if specimen_ramp_colors() is not None and c in specimen_ramp_colors()),
        },
        "items": rows,
        "hours_shared_tooling": HOURS_SHARED,
        "hours_total": round(sum(r["hours"] for r in rows) + HOURS_SHARED, 2),
        "sheet": {"file": "sheet.jpg", "dpi": SHEET_DPI,
                  "note": f"True size at {SHEET_DPI} px per inch, so a 2x screen shows every item at 100%."},
    }
    (Path(out) / "record.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return rec


def build_all(out):
    os.environ.setdefault("SOURCE_DATE_EPOCH", EPOCH)
    rows = build_items(out)
    contact_sheet(rows, out)
    return write_record(rows, out)


# ---------------------------------------------------------------- tests
def manifest():
    names = {"record.json", "sheet.jpg"}
    for key, *_ in ITEMS:
        names |= {f"{key}.svg", f"{key}.pdf"}
    return names


def digest_folder(folder):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(folder).iterdir()) if p.is_file()}


def imports_of(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add(node.module or "")
    return mods


def run_checks(folder):
    """Test the art in `folder`. Prints one line per test and returns the number of failures."""
    folder = Path(folder)
    fails = []

    def check(name, ok, detail=""):
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
        if not ok:
            fails.append(name)

    names = {p.name for p in folder.iterdir() if p.is_file()}
    other_art = {"plate-cardamom.pdf"}  # A separate tracked plate, not made by this script.
    check("folder holds exactly the manifest", names - other_art == manifest(), f"extra {sorted(names - manifest() - other_art)}, missing {sorted(manifest() - names)}")
    rec = json.loads((folder / "record.json").read_text())
    rows = {r["key"]: r for r in rec["items"]}
    known = existing_colors()
    for key, fn, kind, plant, mode, slot in ITEMS:
        art = fn()
        f = pdf_facts(folder / f"{key}.pdf", art.rule)
        r = rows[key]
        check(f"{key}: 1 page, 0 fonts, 0 images", f["pages"] == 1 and f["fonts"] == 0 and f["images"] == 0,
              f"pages {f['pages']}, fonts {f['fonts']}, images {f['images']}")
        check(f"{key}: PDF <= 100 KB", f["bytes"] <= 100 * 1024, f"{f['bytes']} bytes")
        bad = fit_report(kind, slot, f, art.rule)
        check(f"{key}: fits its slot", not bad, "; ".join(bad) or f"page {f['page_pt'][0]:g} x {f['page_pt'][1]:g}, ink {f['ink_bbox_pt']}")
        check(f"{key}: record ink area matches PDF", r.get("ink_pt2") == f["ink_pt2"], f"{f['ink_pt2']} pt2")
        listed = {c.lower() for c in r["colors"]}
        check(f"{key}: PDF colors are the colors in record.json", set(f["colors"]) == listed, f"{len(listed)} colors")
        if known is not None:
            new = sorted(c for c in f["colors"] if c not in known)
            check(f"{key}: no color outside the existing plates", not new, f"new {new}")
        if kind in ("sprig", "sprig-strong", "legend-mark"):
            inks = [c for c in f["colors"] if not art.rule or c != art.rule["color"].lower()]
            check(f"{key}: {TWO_INK_LIMIT} inks at most (the rule is separate)", len(inks) <= TWO_INK_LIMIT, ", ".join(inks))
        svg = (folder / f"{key}.svg").read_text()
        check(f"{key}: SVG has no raster, filter, mask or opacity", not any(t in svg for t in ("<image", "<filter", "<mask", "opacity")))
    mods = imports_of(__file__)
    allowed = {"__future__", "argparse", "ast", "hashlib", "json", "os", "re", "subprocess", "sys", "tempfile", "math", "pathlib",
               "random", "xml.etree", "fitz", "PIL", "PIL.Image", "PIL.ImageDraw", "PIL.ImageFont"}
    bad = sorted(m for m in mods if m not in allowed and m.split(".")[0] not in allowed)
    check("the script imports no Florilegium code and only the allowed modules",
          not any("florilegium" in m.lower() for m in mods) and not bad, f"unexpected {bad}")
    # two builds give the same bytes, and they equal the files in the folder
    with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
        env_epoch = os.environ.get("SOURCE_DATE_EPOCH")
        os.environ["SOURCE_DATE_EPOCH"] = EPOCH
        build_all(t1)
        build_all(t2)
        d1, d2 = digest_folder(t1), digest_folder(t2)
        check("two builds give the same bytes", d1 == d2, f"{len(d1)} files")
        check("the build equals the committed folder", d1 == {k: v for k, v in digest_folder(folder).items() if k in manifest()},
              ", ".join(sorted(n for n in d1 if d1.get(n) != digest_folder(folder).get(n))) or "same")
        if env_epoch is None:
            os.environ.pop("SOURCE_DATE_EPOCH", None)
    sheet = folder / "sheet.jpg"
    check("contact sheet <= 1 MB", sheet.stat().st_size <= 1_000_000, f"{sheet.stat().st_size} bytes")
    print(f"{len(fails)} failure(s)")
    return len(fails)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="folder for the build (default pandoc/art)")
    ap.add_argument("--check", nargs="?", const=str(DEFAULT_OUT), metavar="DIR", help="test the files in DIR and exit")
    args = ap.parse_args()
    os.environ.setdefault("SOURCE_DATE_EPOCH", EPOCH)
    if args.check:
        sys.exit(1 if run_checks(args.check) else 0)
    rec = build_all(args.out)
    for r in rec["items"]:
        print(f"{r['key']:22s} {r['size_pt'][0]:g} x {r['size_pt'][1]:g} pt  {r['pdf_bytes']:6d} B  fits={r['fits_slot']}  {len(r['colors'])} colors")
    print(f"{len(rec['colors_all'])} colors in all; new colors: {rec['new_colors'] or 'none'}; hours {rec['hours_total']}")


if __name__ == "__main__":
    main()
