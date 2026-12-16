#!/usr/bin/env python3
"""Generate Next Chapter sample native vector diagrams (PDF + SVG pairs).

Uses the shared explicit-layout diagram engine (diagram_graph.py +
diagram_layout.py) so each figure's PDF and SVG share identical glyph-measured
geometry and embedded fonts.

Usage:
    .venv/bin/python scripts/generate_sample_diagrams.py [--palette NAME] [--out DIR]
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def build_pipeline_architecture(out_dir: Path) -> None:
    from diagram_graph import GNode, Graph
    from diagram_layout import Layout, Place, Route

    g = Graph()
    g.node(GNode("md", "Markdown Source", ["Semantic prose, asides,", "tables, and YAML metadata"], palette="commercial"))
    g.node(GNode("tokens", "Design Tokens", ["tokens/colors.json", "type.json and layout.json"], palette="asset"))
    g.node(GNode("ast", "Pandoc AST", ["Single reader profile", "defaults/next-chapter.yaml"], palette="evidence"))
    g.node(GNode("filters", "Lua Filter Pipeline", ["Asides, callouts, tables,", "figures, and navigation"], palette="execution"))
    g.node(GNode("pdf", "Typeset PDF", ["XeLaTeX / LuaLaTeX / Tectonic", "digital, print, or PDF/UA-2"], palette="decision", kind="packet"))
    g.node(GNode("html", "HTML5 Preview", ["Self-contained single file", "with embedded SVGs"], palette="procurement"))
    g.node(GNode("qa", "Automated QA Gates", ["Flow, fonts, overfull,", "contrast, and veraPDF"], palette="regulatory"))

    g.edge("md", "ast")
    g.edge("tokens", "filters", kind="dash")
    g.edge("ast", "filters")
    g.edge("filters", "pdf")
    g.edge("filters", "html", kind="dash")
    g.edge("pdf", "qa")
    g.edge("html", "qa", kind="dash")

    layout = Layout(
        width=680,
        height=355,
        nodes={
            "md": Place(95, 118, 140),
            "tokens": Place(95, 242, 140),
            "ast": Place(268, 118, 142),
            "filters": Place(268, 242, 142),
            "pdf": Place(450, 118, 150),
            "html": Place(450, 242, 150),
            "qa": Place(606, 180, 122),
        },
        routes={
            ("md", "ast"): Route("east", "west"),
            ("tokens", "filters"): Route("east", "west"),
            ("ast", "filters"): Route("south", "north"),
            ("filters", "pdf"): Route("east", "west", start_offset=-3.5, via=((354, 238.5), (354, 118))),
            ("filters", "html"): Route("east", "west", start_offset=3.5, end_offset=3.5),
            ("pdf", "qa"): Route("east", "north", via=((606, 118),)),
            ("html", "qa"): Route("east", "south", via=((606, 242),)),
        },
    )
    g.render(
        "pipeline-architecture",
        "Next Chapter Publishing Pipeline",
        subtitle="One semantic Markdown source drives typeset PDF, self-contained HTML5, and automated QA",
        layout=layout,
        output_dir=out_dir,
    )


def build_publishing_loop(out_dir: Path) -> None:
    from diagram_graph import GNode, Graph
    from diagram_layout import Layout, Place, Route

    g = Graph()
    g.node(GNode("author", "1. Author", ["Semantic Markdown", "front matter and asides"], palette="commercial"))
    g.node(GNode("lint", "2. Lint AST", ["Validate headings, links,", "and dialect attributes"], palette="procurement"))
    g.node(GNode("build", "3. Typeset", ["Compile with chosen", "palette and PDF profile"], palette="execution"))
    g.node(GNode("verify", "4. Verify QA", ["Check flow, fonts,", "blanks, and accessibility"], palette="regulatory"))
    g.node(GNode("deliver", "5. Deliver", ["Publish PDF and", "checked HTML preview"], palette="decision", kind="packet"))

    g.edge("author", "lint")
    g.edge("lint", "build")
    g.edge("build", "verify")
    g.edge("verify", "deliver")
    g.edge("verify", "author", kind="dash")

    layout = Layout(
        width=680,
        height=295,
        nodes={
            "author": Place(80, 132, 116),
            "lint": Place(212, 132, 116),
            "build": Place(344, 132, 116),
            "verify": Place(476, 132, 116),
            "deliver": Place(606, 132, 114),
        },
        routes={
            ("author", "lint"): Route("east", "west"),
            ("lint", "build"): Route("east", "west"),
            ("build", "verify"): Route("east", "west"),
            ("verify", "deliver"): Route("east", "west"),
            ("verify", "author"): Route("south", "south", via=((476, 232), (80, 232))),
        },
    )
    g.render(
        "publishing-loop",
        "Author-to-Delivery Verification Loop",
        subtitle="Failed lint or page-flow checks route directly back to the Markdown source",
        layout=layout,
        output_dir=out_dir,
    )


def build_document_states(out_dir: Path) -> None:
    from diagram_graph import GNode, Graph
    from diagram_layout import Layout, Place, Route

    g = Graph()
    g.node(GNode("draft", "Draft Source", ["Markdown with YAML metadata"], palette="muted"))
    g.node(GNode("linted", "AST Clean", ["Zero heading, link, or dialect errors"], palette="procurement"))
    g.node(GNode("typeset", "Typeset Artifact", ["Compiled PDF and HTML5 preview"], palette="execution"))
    g.node(GNode("audited", "QA Verified", ["Flow, fonts, and color gates green"], palette="regulatory"))
    g.node(GNode("published", "Published Edition", ["Reproducible output ready for readers"], palette="decision", kind="packet"))

    g.edge("draft", "linted")
    g.edge("linted", "typeset")
    g.edge("typeset", "audited")
    g.edge("audited", "published")
    g.edge("audited", "draft", kind="dash")

    layout = Layout(
        width=410,
        height=525,
        nodes={
            "draft": Place(175, 108, 210),
            "linted": Place(175, 192, 210),
            "typeset": Place(175, 276, 210),
            "audited": Place(175, 360, 210),
            "published": Place(175, 444, 210),
        },
        routes={
            ("draft", "linted"): Route("south", "north"),
            ("linted", "typeset"): Route("south", "north"),
            ("typeset", "audited"): Route("south", "north"),
            ("audited", "published"): Route("south", "north"),
            ("audited", "draft"): Route("east", "east", via=((352, 360), (352, 108))),
        },
    )
    g.render(
        "document-states",
        "Document Publication Lifecycle",
        subtitle="Every release progresses through deterministic validation gates",
        layout=layout,
        output_dir=out_dir,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--palette",
        default="default",
        choices=("default", "conservative", "ledger-leaf", "saffron", "riso"),
        help="Palette token set used for fonts and inks.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=SCRIPTS_DIR.parent / "fixtures" / "diagram-assets",
        help="Output directory for generated PDF and SVG pairs.",
    )
    args = parser.parse_args()
    os.environ["NC_PALETTE"] = args.palette
    args.out.mkdir(parents=True, exist_ok=True)
    build_pipeline_architecture(args.out)
    build_publishing_loop(args.out)
    build_document_states(args.out)
    print(f"Generated 3 diagram pairs in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
