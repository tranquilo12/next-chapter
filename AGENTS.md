# AGENTS.md — Working Guide for `next-chapter`

`next-chapter` builds PDFs and HTML previews from Markdown in this checkout or in another repository. The AD Ports reports and showcase use the same toolkit.

Read [README.md](README.md) for project scope and setup. Read [CONVENTIONS.md](docs/CONVENTIONS.md) before you change the Markdown syntax. Read [HANDOFF.md](HANDOFF.md) for the current work and verification records.

## Architecture at a Glance

```text
next-chapter/
├── build-pdf.sh              # Main PDF entry point (--engine, --profile, --palette, --paper)
├── qa-pdf.sh                 # Automated fixture QA gates (macros, overfull, fonts, veraPDF, blanks, flow)
├── defaults/next-chapter.yaml       # Single AST SSOT: reader extensions + Lua filter order (shared by build/lint/html)
├── src/next_chapter/cli.py      # Thin Python wrapper exposing next-chapter-{build,qa,lint,html} via uv
├── tokens/                   # Design token SSOT (colors.json, type.json, layout.json)
├── pandoc/
│   ├── nc-common.lua      # Shared Lua helpers (escape, palette detection, anchors, TOC/landscape helpers)
│   ├── story-style.lua       # Filter 1: asides, story lists, gates, callouts, lane-blocks, Ledger & Leaf openers/fill
│   ├── mermaid-to-pdf.lua    # Filter 2: native diagram figures & Mermaid fences (PDF + HTML branches)
│   ├── latex-table-layout.lua# Filter 3: weighted tabularx/xltabular tables, rotation, legibility ladder
│   ├── navigation.lua        # Filter 4: chapter navigation strip, Ledger & Leaf stage lines & figure indexes
│   ├── metadata.lua          # CLI-injected header composer (reads header/shared.tex) + front-matter macros
│   ├── nc-lint.lua        # AST dialect linter (runs against --to native --shift-heading-level-by=0)
│   ├── nc-extract-text.lua# Heading/caption extractor for build-html.sh --check
│   ├── header/shared.tex     # Balanced reusable LaTeX blocks + generated design tokens
│   ├── pdf-header.tex        # Standard LaTeX preamble (compatibility / digital / print)
│   ├── pdf-header-accessible.tex # Parallel tagging-safe PDF/UA-2 preamble (LuaLaTeX only)
│   ├── preview-*.css         # Generated HTML preview stylesheets (default, conservative, ledger-leaf)
│   ├── mermaid-config-*.json # Generated Mermaid configs (default, conservative, ledger-leaf)
│   ├── art/                  # Generated deterministic botanical vector art (PDF/SVG + record.json)
│   └── fonts/                # Bundled Libertinus & DejaVu Sans Mono fonts (OFL / DejaVu licenses)
├── scripts/
│   ├── lib.sh                # Shared shell library (require_cmd, front_matter_palette) — single definition
│   ├── build-html.sh         # Self-contained HTML5 preview builder + --check content gate
│   ├── nc-lint.sh         # markdownlint-cli2 + pandoc/nc-lint.lua runner
│   ├── flatten-pdf.sh        # Ghostscript text-to-paths flattener for Mermaid diagram PDFs
│   ├── gen_tokens.py         # Token codegen (tokens/*.json -> 12 generated outputs; --check verifies sync)
│   ├── palette.py            # GENERATED from tokens/colors.json — never hand-edit
│   ├── colorlib.py           # Shared sRGB/CIELAB/CIEDE2000 & token tree helpers
│   ├── diagram_graph.py      # Explicit-layout graph spec + category palette (requires Layout; dot retired)
│   ├── diagram_layout.py     # Shared glyph-measured TikZ/PDF + SVG diagram renderer
│   ├── make_art.py           # Deterministic botanical vector art generator (Ledger & Leaf)
│   ├── check_*.py            # Verification tools: header_macros, pdf_flow, colors, art, tagged_art, interaction, diagram_layout
│   └── ad_ports/             # AD Ports report-specific diagram generators & explicit layout plans
├── fixtures/                 # Positive + negative (lint-invalid/, build-invalid/) Markdown fixtures
├── templates/starter.md      # Copy-paste semantic document skeleton
├── tests/                    # Fast root pytest suite for core toolkit invariants & negative fixtures
└── docs/
    ├── CONVENTIONS.md        # Semantic Markdown dialect specification
    ├── DIAGRAM-LAYOUT.md     # Explicit-position diagram authoring guide
    ├── EXTERNAL-AUTHOR.md    # Building documents from another repository
    ├── showcase/             # Ledger & Leaf showcase document (ad-ports.md)
    ├── research-report-ad-ports*.md/.pdf  # Protected baseline reports
    └── research/2026-11-pdf-quality/      # Historical studies, council records & wave acceptance tests
```

## Essential Commands

```bash
# Sync dev environment (includes pillow, pypdf, pymupdf, pytest)
uv sync

# Run the fast root toolkit test suite
uv run pytest

# Check header macro parity and token sync
.venv/bin/python scripts/check_header_macros.py
.venv/bin/python scripts/gen_tokens.py --check

# Lint, build PDF, build HTML preview, and run QA
./scripts/nc-lint.sh <doc.md>
./build-pdf.sh [--engine tectonic|xelatex|lualatex] [--profile compatibility|digital|print|accessible] [--palette default|conservative|ledger-leaf] <doc.md>
./scripts/build-html.sh --check [--palette default|conservative|ledger-leaf] <doc.md>
./qa-pdf.sh [doc.md ...]

# Run council / wave milestone acceptance tests (non-heavy)
uv run pytest docs/research/2026-11-pdf-quality/.research/design-overhaul/acceptance/test_council.py -m "not heavy"
```

Use the [diagram review procedure](docs/DIAGRAM-LAYOUT.md#tools-and-checks) to regenerate figures and check report placements in a temporary directory.

## Non-Negotiable Invariants & Rules

1. **Design tokens are a single source of truth:** Never hand-edit `scripts/palette.py`, `pandoc/preview-*.css`, `pandoc/mermaid-config-*.json`, or `% BEGIN GENERATED TOKENS` blocks in `pandoc/*.tex`. Edit `tokens/colors.json`, `tokens/type.json`, or `tokens/layout.json`, then run `.venv/bin/python scripts/gen_tokens.py` and verify `--check`.
2. **Dual-header macro parity & balanced blocks:** Every LaTeX command/environment emitted by `pandoc/*.lua` must be defined in both `pandoc/pdf-header.tex` and `pandoc/pdf-header-accessible.tex` (checked by `scripts/check_header_macros.py`). Keep every `% NC BLOCK` in `pandoc/header/shared.tex` brace-balanced and avoid 5-line duplication between the two headers.
3. **No duplicate Lua/shell helper definitions:** Shared Lua helpers belong in `pandoc/nc-common.lua` (no two filters may define the same function name). Shared shell helpers (`require_cmd`, `front_matter_palette`) belong only in `scripts/lib.sh`.
4. **Toolkit and report code.** Keep `build-pdf.sh`, `qa-pdf.sh`, `defaults/`, `pandoc/`, and the shared diagram renderer available to all documents. Keep AD Ports diagram sources and layout plans in `scripts/ad_ports/`. Keep external diagram sources in the repository that owns the document.
5. **Protected baselines & untracked files:**
   - Do **not** alter `docs/research-report-ad-ports*.{md,pdf}`, the archived reader editions in `docs/research/2026-11-pdf-quality/`, or `docs/research/2026-11-pdf-quality/.research/{align-reader,reader-edition,reader-rebuild,council-2026-11/plan-fable.md}` without explicit owner approval (verified by acceptance guards).
   - Give each AD Ports report build an explicit output path outside the protected locations. Use `--out` to direct diagram generators to the same review directory.
   - Protect unrelated untracked files in the working tree (such as `docs/fab-data-scientist-interview-dossier.{md,pdf}`) — never stage, delete, or commit them.
   - `SOURCE_DATE_EPOCH=1767225600` is used for reproducible builds and snapshot comparisons.
6. **Two-tier test layout:**
   - `tests/` (root): fast toolkit regression tests covering macros, tokens, palettes, Lua/TeX invariants, linter positive/negative fixtures, build-invalid rejection, and diagram engine contracts.
   - `docs/research/2026-11-pdf-quality/.research/design-overhaul/acceptance/`: historical wave & council milestone verification suite (`test_wave0.py`..`test_wave2.py`, `test_council.py`).
