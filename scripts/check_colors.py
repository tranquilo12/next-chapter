#!/usr/bin/env python3
"""Check the color claims of next-chapter (report-only mode).

Usage (from any folder):
    check_colors.py [--tokens FILE] [--thresholds FILE] [--json OUT]   # tests 1 to 4
    check_colors.py --pdf FILE [--thresholds FILE] [--json OUT]        # test 5 only

Tests:
  1. contrast    WCAG 2.x contrast of each text and graphic token on white paper, on
                 8-bit values. Text needs contrast_text, graphic needs contrast_graphic.
                 Decorative tokens have no contrast need.
  2. separation  Smallest CIEDE2000 between the tokens of each category group, under
                 normal vision and three Brettel 1997 simulations (protan, deutan,
                 tritan). A category group is the set of tokens with the same parent key
                 whose key path has a key that contains "lane" or "data".
  3. print       sRGB to FOGRA39L_coated.icc and back with LittleCMS (Pillow ImageCms),
                 relative colorimetric intent, black-point compensation off. The result
                 is CIEDE2000 between the token and its round trip. A neutral token (OKLCH
                 chroma below 0.02, compared at two decimals) has no round trip.
                 kpsewhich finds the profile. Without kpsewhich, the profile or Pillow,
                 the test prints a note and does not fail.
  4. sources     The color literals (#RRGGBB, {HTML}{RRGGBB}, {gray}{x}) in the text
                 files of pandoc, scripts, defaults, templates and src. The scan skips
                 the generated outputs (scripts/palette.py, pandoc/mermaid-config-<p>.json,
                 pandoc/preview-<p>.css) and the lines between the generated-token markers.
  5. links       Each link in running text has a cue: its text differs from the text
                 around it by link_contrast or more, or a rule in the page content
                 underlines it. The links of the contents list are exempt. The script
                 finds the contents list from its "Contents" heading and its leader rows,
                 not from a page number. Test 5 needs PyMuPDF.

Mode: report-only. The script exits 0 whatever it finds. A missing or bad input file
exits 2. A missing PyMuPDF for test 5 exits 3. The owner sets the thresholds at decision
D-g; a --thresholds JSON file changes one or more of the defaults in THRESHOLDS.

Tests 1, 2 and 4 use only the standard library. The color math follows the strand 3
study library (scratch/strand-3/lib/colorlib.py of the design overhaul study).
"""
from __future__ import annotations

import argparse
import importlib.util
import itertools
import json
import math
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKENS = ROOT / "tokens/colors.json"
MODE = "report-only"
THRESHOLDS = {"contrast_text": 4.5, "contrast_graphic": 3.0, "separation_de2000": 8,
              "round_trip_de2000": 3.0, "link_contrast": 3.0}
PAPER = (255, 255, 255)
NEUTRAL_CHROMA = 0.02
PROFILE = "FOGRA39L_coated.icc"
SCAN_DIRS = ("pandoc", "scripts", "defaults", "templates", "src")
LITERAL = re.compile(r"#[0-9A-Fa-f]{6}|\{HTML\}\{[0-9A-Fa-f]{6}\}|\{gray\}\{[0-9.]+\}")
GENERATED = re.compile(r"^(scripts/palette\.py|pandoc/mermaid-config-[\w-]+\.json|pandoc/preview-[\w-]+\.css)$")
BEGIN, END = "% BEGIN GENERATED TOKENS", "% END GENERATED TOKENS"
CATEGORY_KEYS = ("lane", "data")
VIEWS = ("normal", "protan", "deutan", "tritan")


class InputError(Exception):
    pass


# ------------------------------------------------ color math (sRGB, CIELAB D65, OKLCH)

def hex_of(value):
    if isinstance(value, dict):
        value = value.get("hex")
    if not isinstance(value, str) or not re.fullmatch(r"#?[0-9A-Fa-f]{6}", value):
        raise InputError(f"not a #RRGGBB color: {value!r}")
    return value.lstrip("#").lower()


def rgb_of(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hex_text(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(c))) for c in rgb)


def _lin(c):
    c = c / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _enc(c):
    c = max(0.0, min(1.0, c))
    return 255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055)


def luminance(rgb):
    r, g, b = (_lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def wcag(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def lab(rgb):
    r, g, b = (_lin(c) for c in rgb)
    xyz = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b,
           0.2126729 * r + 0.7151522 * g + 0.0721750 * b,
           0.0193339 * r + 0.1191920 * g + 0.9503041 * b)
    white = (0.95047, 1.0, 1.08883)

    def f(t):
        return t ** (1 / 3) if t > (6 / 29) ** 3 else t / (3 * (6 / 29) ** 2) + 4 / 29
    fx, fy, fz = (f(xyz[i] / white[i]) for i in range(3))
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def de2000(lab1, lab2):
    """CIEDE2000 (Sharma, Wu, Dalal 2005)."""
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    Cb = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    G = 0.5 * (1 - math.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360 if (a1p or b1) else 0
    h2p = math.degrees(math.atan2(b2, a2p)) % 360 if (a2p or b2) else 0
    dLp, dCp = L2 - L1, C2p - C1p
    dhp = 0 if C1p * C2p == 0 else h2p - h1p
    if dhp > 180:
        dhp -= 360
    elif dhp < -180:
        dhp += 360
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp) / 2)
    Lbp, Cbp = (L1 + L2) / 2, (C1p + C2p) / 2
    if C1p * C2p == 0:
        hbp = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hbp = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        hbp = (h1p + h2p + 360) / 2
    else:
        hbp = (h1p + h2p - 360) / 2
    T = (1 - 0.17 * math.cos(math.radians(hbp - 30)) + 0.24 * math.cos(math.radians(2 * hbp))
         + 0.32 * math.cos(math.radians(3 * hbp + 6)) - 0.20 * math.cos(math.radians(4 * hbp - 63)))
    dtheta = 30 * math.exp(-(((hbp - 275) / 25) ** 2))
    Rc = 2 * math.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7))
    Sl = 1 + 0.015 * (Lbp - 50) ** 2 / math.sqrt(20 + (Lbp - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cbp, 1 + 0.015 * Cbp * T
    Rt = -math.sin(math.radians(2 * dtheta)) * Rc
    return math.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


def de(rgb1, rgb2):
    return de2000(lab(rgb1), lab(rgb2))


def oklch_chroma(rgb):
    """OKLCH chroma (Ottosson 2020)."""
    r, g, b = (_lin(c) for c in rgb)
    l_ = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m_ = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s_ = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = (math.copysign(abs(v) ** (1 / 3), v) for v in (l_, m_, s_))
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    bb = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return math.hypot(a, bb)


def is_neutral(rgb):
    return round(oklch_chroma(rgb), 2) < NEUTRAL_CHROMA


# Brettel, Vienot, Mollon 1997, with the sRGB parameters of libDaltonLens.
BRETTEL = {
    "protan": ((0.14980, 1.19548, -0.34528, 0.10764, 0.84864, 0.04372, 0.00384, -0.00540, 1.00156),
               (0.14570, 1.16172, -0.30742, 0.10816, 0.85291, 0.03892, 0.00386, -0.00524, 1.00139),
               (0.00048, 0.00393, -0.00441)),
    "deutan": ((0.36477, 0.86381, -0.22858, 0.26294, 0.64245, 0.09462, -0.02006, 0.02728, 0.99278),
               (0.37298, 0.88166, -0.25464, 0.25954, 0.63506, 0.10540, -0.01980, 0.02784, 0.99196),
               (-0.00281, -0.00611, 0.00892)),
    "tritan": ((1.01277, 0.13548, -0.14826, -0.01243, 0.86812, 0.14431, 0.07589, 0.80500, 0.11911),
               (0.93678, 0.18979, -0.12657, 0.06154, 0.81526, 0.12320, -0.37562, 1.12767, 0.24796),
               (0.03901, -0.02788, -0.01113)),
}


def simulate(rgb, kind):
    if kind == "normal":
        return rgb
    lin = tuple(_lin(c) for c in rgb)
    m1, m2, n = BRETTEL[kind]
    m = m1 if sum(a * b for a, b in zip(lin, n)) >= 0 else m2
    return tuple(_enc(m[3 * i] * lin[0] + m[3 * i + 1] * lin[1] + m[3 * i + 2] * lin[2]) for i in range(3))


# ------------------------------------------------ inputs

def load_json(path, what):
    path = Path(path)
    if not path.is_file():
        raise InputError(f"missing {what}: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise InputError(f"{what} {path} is not JSON: {exc}") from exc


def thresholds(path):
    limits = dict(THRESHOLDS)
    if path is None:
        return limits
    data = load_json(path, "thresholds file")
    if not isinstance(data, dict):
        raise InputError("the thresholds file must hold one JSON object")
    for key, value in data.items():
        if key not in THRESHOLDS:
            raise InputError(f"unknown threshold {key!r}; known: {', '.join(THRESHOLDS)}")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise InputError(f"threshold {key} is not a number: {value!r}")
        limits[key] = value
    return limits


def token_list(node, path=()):
    """Yield (path, token) for each token under node, in file order."""
    if isinstance(node, dict):
        if "$value" in node:
            yield path, node
            return
        for key, value in node.items():
            if not key.startswith("$"):
                yield from token_list(value, path + (key,))


# ------------------------------------------------ tests 1 to 4

def contrast_test(tokens, limits):
    out = []
    for path, token in tokens:
        usage = token.get("usage")
        if usage not in ("text", "graphic"):
            continue
        value = hex_of(token["$value"])
        need = limits["contrast_text"] if usage == "text" else limits["contrast_graphic"]
        ratio = wcag(rgb_of(value), PAPER)
        out.append({"token": ".".join(path), "value": "#" + value, "background": hex_text(PAPER),
                    "usage": usage, "ratio": round(ratio, 2), "threshold": need, "pass": ratio >= need})
    return out


def separation_test(tokens, limits):
    groups = {}
    for path, token in tokens:
        parent = path[:-1]
        if any(word in key.lower() for key in parent for word in CATEGORY_KEYS):
            groups.setdefault(parent, []).append((path, hex_of(token["$value"])))
    out = []
    for parent, members in groups.items():
        if len(members) < 2:
            continue
        row = {"group": ".".join(parent), "values": ["#" + v for _, v in members]}
        for view in VIEWS:
            best = min(de(simulate(rgb_of(a), view), simulate(rgb_of(b), view))
                       for (_, a), (_, b) in itertools.combinations(members, 2))
            row[view] = round(best, 2)
        row["threshold"] = limits["separation_de2000"]
        row["pass"] = all(row[v] >= row["threshold"] for v in VIEWS)
        out.append(row)
    return out


def find_profile(name):
    if not shutil.which("kpsewhich"):
        return None
    result = subprocess.run(["kpsewhich", name], capture_output=True, text=True)
    path = result.stdout.strip()
    return path if path and Path(path).is_file() else None


def print_test(tokens, limits):
    rows = []
    for path, token in tokens:
        value = hex_of(token["$value"])
        rows.append({"token": ".".join(path), "value": "#" + value, "neutral": is_neutral(rgb_of(value)),
                     "de2000": None})
    out = {"profile": None, "note": None, "intent": "relative", "black_point_compensation": False,
           "threshold": limits["round_trip_de2000"], "tokens": rows}
    profile = find_profile(PROFILE)
    if profile is None:
        out["note"] = ("kpsewhich did not find " + PROFILE if shutil.which("kpsewhich")
                       else "kpsewhich is not on PATH") + "; the print round trip did not run"
        return out
    out["profile"] = profile
    try:
        from PIL import Image, ImageCms
    except ImportError:
        out["note"] = "Pillow is not available; the print round trip did not run"
        return out
    srgb_path = find_profile("sRGB.icc")
    srgb = ImageCms.getOpenProfile(srgb_path) if srgb_path else ImageCms.createProfile("sRGB")
    cmyk = ImageCms.getOpenProfile(profile)
    intent = ImageCms.Intent.RELATIVE_COLORIMETRIC
    # flags=0: no black-point compensation.
    to_cmyk = ImageCms.buildTransform(srgb, cmyk, "RGB", "CMYK", renderingIntent=intent, flags=0)
    back = ImageCms.buildTransform(cmyk, srgb, "CMYK", "RGB", renderingIntent=intent, flags=0)
    chromatic = [r for r in rows if not r["neutral"]]
    if chromatic:
        img = Image.new("RGB", (len(chromatic), 1))
        img.putdata([rgb_of(r["value"][1:]) for r in chromatic])
        trip = ImageCms.applyTransform(ImageCms.applyTransform(img, to_cmyk), back)
        for i, row in enumerate(chromatic):
            row["de2000"] = round(de(rgb_of(row["value"][1:]), trip.getpixel((i, 0))), 2)
            row["pass"] = row["de2000"] <= out["threshold"]
    return out


def source_files(root):
    result = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z", "--", *SCAN_DIRS],
                            cwd=root, capture_output=True)
    if result.returncode == 0:
        return [n for n in result.stdout.decode().split("\0") if n]
    names = []
    for folder in SCAN_DIRS:
        for dirpath, dirnames, filenames in os.walk(root / folder):
            dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
            names += [(Path(dirpath) / f).relative_to(root).as_posix() for f in sorted(filenames)]
    return names


def source_test(root=ROOT):
    files = {}
    for name in source_files(root):
        path = root / name
        if GENERATED.match(name) or not path.is_file():
            continue
        raw = path.read_bytes()
        if b"\0" in raw:
            continue
        try:
            text = raw.decode()
        except UnicodeDecodeError:
            continue
        count, inside = 0, False
        for line in text.splitlines():
            if line.strip() == BEGIN:
                inside = True
            elif line.strip() == END:
                inside = False
            elif not inside:
                count += len(LITERAL.findall(line))
        if count:
            files[name] = count
    return {"count": sum(files.values()), "files": files}


def token_report(tokens_path=TOKENS, thresholds_path=None):
    limits = thresholds(thresholds_path)
    data = load_json(tokens_path, "token file")
    if "inks" in data:
        spec = importlib.util.spec_from_file_location("gen_tokens", ROOT / "scripts/gen_tokens.py")
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)
        try:
            data = generator.resolve_inks(data)
        except generator.TokenError as exc:
            raise InputError(str(exc)) from exc
    tokens = list(token_list(data))
    if not tokens:
        raise InputError(f"no token in {tokens_path}")
    return {"mode": MODE, "tests_run": ["contrast", "separation", "print", "sources"],
            "tokens": str(tokens_path), "thresholds": limits,
            "contrast": contrast_test(tokens, limits), "separation": separation_test(tokens, limits),
            "print": print_test(tokens, limits), "sources": source_test()}


def token_text(report):
    lines = [f"Color check ({report['mode']}), tests 1 to 4 on {report['tokens']}"]
    low = [c for c in report["contrast"] if not c["pass"]]
    lines.append(f"1. contrast: {len(report['contrast'])} tokens, {len(low)} below the need")
    for c in low:
        lines.append(f"   {c['token']} {c['value']} on {c['background']} ({c['usage']}): "
                     f"{c['ratio']:.2f}:1, need {c['threshold']}")
    lines.append(f"2. separation: {len(report['separation'])} category groups (CIEDE2000, Brettel 1997)")
    for g in report["separation"]:
        views = ", ".join(f"{v} {g[v]:.1f}" for v in VIEWS)
        lines.append(f"   {g['group']}: {views}; need {g['threshold']}" + ("" if g["pass"] else " (below)"))
    trip = report["print"]
    if trip["profile"] is None or trip["note"]:
        lines.append(f"3. print: NOTE: {trip['note']}")
    else:
        high = [t for t in trip["tokens"] if t["de2000"] is not None and t["de2000"] > trip["threshold"]]
        lines.append(f"3. print: {PROFILE}, relative colorimetric, no black-point compensation; "
                     f"{len(high)} tokens above CIEDE2000 {trip['threshold']}")
        for t in high:
            lines.append(f"   {t['token']} {t['value']}: {t['de2000']:.2f}")
    src = report["sources"]
    lines.append(f"4. sources: {src['count']} color literals in {len(src['files'])} files")
    for name, n in src["files"].items():
        lines.append(f"   {name}: {n}")
    return "\n".join(lines)


# ------------------------------------------------ test 5

def _segments(page):
    """Horizontal rules of the page content: (x0, x1, y centre, thickness, color)."""
    segs = []
    for d in page.get_drawings():
        for item in d["items"]:
            if item[0] in ("re", "qu"):
                r = item[1] if item[0] == "re" else item[1].rect
                if d.get("fill") is not None and r.width > 0 and r.height > 0:
                    segs.append((r.x0, r.x1, (r.y0 + r.y1) / 2, r.height, d["fill"]))
            elif item[0] == "l":
                p1, p2 = item[1], item[2]
                if abs(p1.y - p2.y) < 0.05 and d.get("color") is not None and d.get("width"):
                    segs.append((min(p1.x, p2.x), max(p1.x, p2.x), p1.y, d["width"], d["color"]))
    return segs


def _underlined(inside, segs):
    """The DOV-007 rule: a 0.3 to 0.5 pt rule in the link color, 1.0 to 2.2 pt below the
    baseline, under 90 % or more of the link glyphs."""
    x0, x1 = min(c[0].x0 for c in inside), max(c[0].x1 for c in inside)
    base = max(c[1] for c in inside)
    rgb = rgb_of("%06x" % inside[0][2])
    spans = []
    for s0, s1, yc, thick, color in segs:
        col = tuple(round(v * 255) for v in color[:3]) if len(color) >= 3 else (round(color[0] * 255),) * 3
        if 0.3 <= thick <= 0.5 and base + 1.0 <= yc <= base + 2.2 and all(abs(a - b) <= 5 for a, b in zip(col, rgb)):
            lo, hi = max(s0, x0), min(s1, x1)
            if hi > lo:
                spans.append((lo, hi))
    covered, end = 0.0, x0
    for lo, hi in sorted(spans):
        lo = max(lo, end)
        if hi > lo:
            covered += hi - lo
            end = hi
    return covered >= 0.9 * (x1 - x0)


LEADER = re.compile(r"(?:[.·•…]\s*){3,}")
CONTENTS = re.compile(r"(table of )?contents", re.I)


def _lines(page):
    out = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = "".join(s["text"] for s in line["spans"]).strip()
            if text:
                out.append((text, line["bbox"]))
    return out


def contents_rows(doc):
    """{page index: [(y0, y1)]} of the leader rows of the contents list.

    The list starts on the page with a "Contents" heading and three or more leader rows.
    It continues on each next page that has three or more leader rows.
    """
    rows, open_list = {}, False
    for page in doc:
        lines = _lines(page)
        leaders = [(b[1], b[3]) for t, b in lines if LEADER.search(t)]
        heading = any(CONTENTS.fullmatch(t) for t, _ in lines)
        if len(leaders) >= 3 and (heading or open_list):
            rows[page.number] = leaders
            open_list = True
        else:
            open_list = False
    return rows


def link_test(pdf, limits):
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz  # older PyMuPDF name
    doc = fitz.open(pdf)
    rows = contents_rows(doc)
    out = {"no_cue": [], "cued": [], "exempt": [], "threshold": limits["link_contrast"]}
    for page in doc:
        links = page.get_links()
        if not links:
            continue
        areas = [fitz.Rect(link["from"]) for link in links]
        segs = _segments(page)
        chars = []  # (bbox, baseline, color, char, block, line, inside a link)
        for bno, block in enumerate(page.get_text("rawdict")["blocks"]):
            for lno, line in enumerate(block.get("lines", [])):
                for span in line["spans"]:
                    for c in span["chars"]:
                        if c["c"].strip():
                            box = fitz.Rect(c["bbox"])
                            mid = fitz.Point((box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2)
                            chars.append((box, c["origin"][1], span["color"], c["c"], bno, (bno, lno),
                                          any(a.contains(mid) for a in areas)))
        plain = [c for c in chars if not c[6]]
        page_color = Counter(c[2] for c in plain).most_common(1)[0][0] if plain else None
        for link, area in zip(links, areas):
            kind = "external" if link["kind"] == fitz.LINK_URI else "internal"
            inside = [c for c in chars if area.contains(fitz.Point((c[0].x0 + c[0].x1) / 2, (c[0].y0 + c[0].y1) / 2))]
            entry = {"page": page.number + 1, "kind": kind, "text": "".join(c[3] for c in inside),
                     "ratio": 1.0, "underline": False}
            if inside:
                link_color = Counter(c[2] for c in inside).most_common(1)[0][0]
                lines = {c[5] for c in inside}
                blocks = {c[4] for c in inside}
                around = ([c for c in plain if c[5] in lines] or [c for c in plain if c[4] in blocks])
                text_color = Counter(c[2] for c in around).most_common(1)[0][0] if around else page_color
                if text_color is None:
                    text_color = link_color
                entry["ratio"] = round(wcag(rgb_of("%06x" % link_color), rgb_of("%06x" % text_color)), 4)
                entry["color"] = "#%06x" % link_color
                entry["text_color"] = "#%06x" % text_color
                entry["underline"] = _underlined(inside, segs)
            mid = (area.y0 + area.y1) / 2
            if any(y0 - 1 <= mid <= y1 + 1 for y0, y1 in rows.get(page.number, ())):
                out["exempt"].append(entry)
            elif entry["ratio"] >= limits["link_contrast"] or entry["underline"]:
                out["cued"].append(entry)
            else:
                out["no_cue"].append(entry)
    return out


def link_text(report):
    links = report["links"]
    kinds = Counter(e["kind"] for e in links["no_cue"])
    pages = sorted({e["page"] for e in links["no_cue"]})
    return "\n".join([
        f"Color check ({report['mode']}), test 5 (link cue) on {report['pdf']}",
        f"5. links: {len(links['no_cue'])} running-text links without a cue "
        f"({kinds['internal']} internal, {kinds['external']} external; pages {pages}); "
        f"{len(links['cued'])} with a cue; {len(links['exempt'])} contents links exempt; "
        f"need {links['threshold']}:1 or an underline"])


# ------------------------------------------------ command line

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--tokens", type=Path, default=TOKENS, help="token file (tests 1 to 4)")
    parser.add_argument("--pdf", type=Path, help="run test 5 only, on this PDF")
    parser.add_argument("--thresholds", type=Path, help="JSON object that changes one or more thresholds")
    parser.add_argument("--json", type=Path, help="write the report as JSON to this file")
    args = parser.parse_args(argv)
    try:
        if args.pdf is not None:
            limits = thresholds(args.thresholds)
            if not args.pdf.is_file():
                raise InputError(f"missing PDF: {args.pdf}")
            try:
                links = link_test(args.pdf, limits)
            except ImportError:
                print("check_colors: NOTE: PyMuPDF is not available; the link test did not run", file=sys.stderr)
                return 3
            report = {"mode": MODE, "tests_run": ["links"], "pdf": str(args.pdf), "thresholds": limits,
                      "links": links}
            text = link_text(report)
        else:
            report = token_report(args.tokens, args.thresholds)
            text = token_text(report)
    except InputError as exc:
        print(f"check_colors: {exc}", file=sys.stderr)
        return 2
    print(text)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
