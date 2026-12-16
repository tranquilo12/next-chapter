#!/usr/bin/env python3
"""Minimal custom native vector diagram example for Next Chapter.

Modify the `Place(x, y, width)` coordinates or `Route(...)` sides below, then run:
    PYTHONPATH=scripts .venv/bin/python examples/05-custom-theme/custom_diagram.py

Produces identical glyph-measured PDF and SVG artifacts in `build/examples/custom-diagram/`.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from diagram_graph import GNode, Graph  # noqa: E402
from diagram_layout import Layout, Place, Route  # noqa: E402


def main() -> None:
    out_dir = ROOT / "build" / "examples" / "custom-diagram"
    g = Graph()
    g.node(GNode("tokens", "tokens/colors.json", ["Edit hex inks & roles"], palette="asset"))
    g.node(GNode("codegen", "next-chapter tokens", ["Regenerate 17 outputs", "Audit WCAG + CVD + CMYK"], palette="execution"))
    g.node(GNode("pdf", "PDF & HTML5", ["LaTeX headers, preview CSS,", "Mermaid & diagram palettes"], palette="decision", kind="packet"))

    g.edge("tokens", "codegen")
    g.edge("codegen", "pdf")

    layout = Layout(
        width=540,
        height=210,
        nodes={
            "tokens": Place(92, 118, 146),
            "codegen": Place(272, 118, 158),
            "pdf": Place(450, 118, 146),
        },
        routes={
            ("tokens", "codegen"): Route("east", "west"),
            ("codegen", "pdf"): Route("east", "west"),
        },
    )
    g.render(
        "token-flow",
        "Custom Theme Token Flow",
        subtitle="One JSON edit propagates across PDF headers, HTML5 preview CSS, and diagram inks",
        layout=layout,
        output_dir=out_dir,
    )
    print(f"Wrote {out_dir / 'token-flow.pdf'} and {out_dir / 'token-flow.svg'}")


if __name__ == "__main__":
    main()
