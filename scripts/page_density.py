#!/usr/bin/env python3
"""Report per-page ink fill and vertical span for a directory of page PNGs.

Usage: uv run python scripts/page_density.py <png-dir>
Flags pages with <3% ink as SPARSE. Used to check the AD Ports report for the
sparse / under-filled pages the precursor upgrade is meant to eliminate.
"""
from __future__ import annotations

import glob
import os
import sys

from PIL import Image


def analyze(png_dir: str) -> None:
    files = sorted(glob.glob(os.path.join(png_dir, "*.png")))
    if not files:
        print(f"No PNGs in {png_dir}")
        return
    print(f"{'pg':>3} {'orient':>5} {'fill%':>6} {'vspan%':>7}")
    sparse = []
    for f in files:
        im = Image.open(f).convert("L")
        w, h = im.size
        px = im.load()
        ink = 0
        minx, miny, maxx, maxy = w, h, 0, 0
        for y in range(0, h, 2):
            for x in range(0, w, 2):
                if px[x, y] < 235:
                    ink += 1
                    minx = min(minx, x); maxx = max(maxx, x)
                    miny = min(miny, y); maxy = max(maxy, y)
        fill = ink / ((w // 2) * (h // 2))
        o = "LAND" if w > h else "port"
        base = os.path.basename(f)
        digits = "".join(c for c in base if c.isdigit())
        n = int(digits) if digits else 0
        vspan = (maxy - miny) / h if maxy > miny else 0
        flag = "  <-- SPARSE" if fill < 0.03 else ""
        if fill < 0.03:
            sparse.append(n)
        print(f"{n:>3} {o:>5} {fill * 100:>6.1f} {vspan * 100:>7.1f}{flag}")
    print(f"\nSparse pages (fill<3%): {sparse}")


if __name__ == "__main__":
    analyze(sys.argv[1] if len(sys.argv) > 1 else "build/qa")
