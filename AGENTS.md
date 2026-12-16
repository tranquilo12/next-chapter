# AGENTS.md — Working Guide for Next Chapter

**Next Chapter** builds publication-grade PDFs and self-contained HTML5 previews from Semantic Markdown — either inside this repository or from another repository.

Read [README.md](README.md) for project scope and setup. Read [docs/CONVENTIONS.md](docs/CONVENTIONS.md) before changing the Markdown syntax. Read [docs/CUSTOMIZING.md](docs/CUSTOMIZING.md) before modifying palettes, typography, or layout tokens.

## Architecture at a Glance

```text
next-chapter/
├── build-pdf.sh                # Main PDF entry point (--engine, --profile, --palette, --paper)
├── qa-pdf.sh                   # Automated fixture QA gates (macros, overfull, fonts, veraPDF, blanks, flow)
├── defaults/next-chapter.yaml  # Single AST SSOT: reader extensions + Lua filter order (shared by build/lint/html)
├── src/next_chapter/cli.py     # Unified CLI (`next-chapter` + `next-chapter-{build,html,lint,qa}`)
├── tokens/                     # Design token SSOT (colors.json, type.json, layout.json)
├── pandoc/
│   ├── nc-common.lua           # Shared Lua helpers (escape, palette detection, anchors, TOC/landscape helpers)
│   ├── story-style.lua         # Filter 1: asides, story lists, gates, callouts, lane-blocks, botanical openers/fill
│   ├── mermaid-to-pdf.lua      # Filter 2: native diagram figures & Mermaid fences (PDF + HTML branches)
│   ├── latex-table-layout.lua  # Filter 3: weighted tabularx/xltabular tables, rotation, legibility ladder
│   ├── navigation.lua          # Filter 4: chapter navigation strip, stage lines & figure indexes
│   ├── metadata.lua            # CLI-injected header composer (reads header/shared.tex) + front-matter macros
│   ├── nc-lint.lua             # AST dialect linter (runs against --to native --shift-heading-level-by=0)
│   ├── nc-extract-text.lua     # Heading/caption extractor for build-html.sh --check
│   ├── header/shared.tex       # Balanced reusable LaTeX blocks + generated design tokens
│   ├── pdf-header.tex          # Standard LaTeX preamble (compatibility / digital / print)
│   ├── pdf-header-accessible.tex # Parallel tagging-safe PDF/UA-2 preamble (LuaLaTeX only)
│   ├── reader-edition.tex      # Compact Tufte reader layout (`edition: reader`)
│   ├── writing-*.tex           # Digital paper styles (`NC_WRITING_STYLE=horizon|index`)
│   ├── preview-*.css           # Generated HTML preview stylesheets (5 palettes)
│   ├── mermaid-config-*.json   # Generated Mermaid configs (5 palettes)
│   ├── art/                    # Deterministic botanical vector art + Horizon panorama scenes
│   └── fonts/                  # Bundled Libertinus, Newsreader, Instrument, JetBrains Mono, DejaVu & Noto fonts
├── scripts/
│   ├── lib.sh                  # Shared shell library (`require_cmd`, `front_matter_palette`)
│   ├── build-html.sh           # Self-contained HTML5 preview builder + --check content gate
│   ├── nc-lint.sh              # markdownlint-cli2 + pandoc/nc-lint.lua runner
│   ├── flatten-pdf.sh          # Ghostscript text-to-paths flattener for Mermaid diagram PDFs
│   ├── gen_tokens.py           # Token codegen (`tokens/*.json` -> 17 generated outputs; `--check` verifies sync)
│   ├── palette.py              # GENERATED from `tokens/colors.json` — never hand-edit
│   ├── colorlib.py             # Shared sRGB/CIELAB/CIEDE2000 & token tree helpers
│   ├── diagram_graph.py        # Explicit-layout graph spec + category palette (requires Layout)
│   ├── diagram_layout.py       # Shared glyph-measured TikZ/PDF + SVG diagram renderer
│   ├── generate_sample_diagrams.py # Generates sample native diagram PDF/SVG pairs
│   ├── make_art.py             # Deterministic botanical vector art generator (Ledger & Leaf)
│   ├── make_reader_art.py      # Botanical reader-edition heading & plate art generator
│   ├── plan_margin_art.py      # Margin art placement planner for reader editions
│   └── check_*.py              # Verification tools: header_macros, pdf_flow, colors, art, tagged_art, interaction, diagram_layout
├── examples/                   # Runnable showcase documents, customization recipes & rendered gallery
├── fixtures/                   # Positive + negative (`lint-invalid/`, `build-invalid/`) Markdown fixtures + diagram assets
├── templates/starter.md        # Copy-paste semantic document skeleton
├── tests/                      # Pytest regression suite for core toolkit invariants, fixtures & styles
└── docs/
    ├── CONVENTIONS.md          # Semantic Markdown dialect specification
    ├── CUSTOMIZING.md          # Palette, typography, token & layout customization cookbook
    ├── DIAGRAM-LAYOUT.md       # Explicit-position diagram authoring guide
    ├── EXTERNAL-AUTHOR.md      # Building documents from another repository
    └── images/                 # Pre-rendered high-DPI gallery spreads for README & docs
```

## Essential Commands

```bash
# Sync dev environment (includes pillow, pypdf, pymupdf, pytest)
uv sync

# Run the full toolkit test suite
uv run pytest

# Check header macro parity and token sync
.venv/bin/python scripts/check_header_macros.py
uv run next-chapter tokens --check

# Lint, build PDF, build HTML preview, and run QA
uv run next-chapter lint <doc.md>
uv run next-chapter build [--engine tectonic|xelatex|lualatex] [--profile compatibility|digital|print|accessible] [--palette default|conservative|ledger-leaf|saffron|riso] <doc.md>
uv run next-chapter html --check [--palette NAME] <doc.md>
uv run next-chapter qa [doc.md ...]
```

## Non-Negotiable Invariants & Rules

1. **Design tokens are a single source of truth:** Never hand-edit `scripts/palette.py`, `pandoc/preview-*.css`, `pandoc/mermaid-config-*.json`, `pandoc/writing-colors.tex`, or `% BEGIN GENERATED TOKENS` blocks in `pandoc/*.tex`. Edit `tokens/colors.json`, `tokens/type.json`, or `tokens/layout.json`, then run `uv run next-chapter tokens` and verify `uv run next-chapter tokens --check`.
2. **Dual-header macro parity & balanced blocks:** Every LaTeX command/environment emitted by `pandoc/*.lua` must be defined in both `pandoc/pdf-header.tex` and `pandoc/pdf-header-accessible.tex` (checked by `scripts/check_header_macros.py`). Keep every `% NC BLOCK` in `pandoc/header/shared.tex` brace-balanced and avoid 5-line duplication between the two headers.
3. **No duplicate Lua/shell helper definitions:** Shared Lua helpers belong in `pandoc/nc-common.lua` (no two filters may define the same function name). Shared shell helpers (`require_cmd`, `front_matter_palette`) belong only in `scripts/lib.sh`.
4. **Toolkit stays document-agnostic:** Keep `build-pdf.sh`, `qa-pdf.sh`, `defaults/`, `pandoc/`, and the shared diagram renderer reusable for any document. Keep external document sources and figures in the repository that owns them.
5. **Reproducible builds:** Set `SOURCE_DATE_EPOCH=1767225600` when verifying byte-reproducible builds or diagram regenerations.
