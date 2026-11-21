# next-chapter

A self-contained, document-agnostic toolkit that renders semantic Markdown into client-facing PDFs and self-contained HTML previews. It supports three design palettes (`default` / `nc-default` warm paprika-and-saffron, `conservative` slate-blue, and `ledger-leaf` editorial botanical), four build profiles (`compatibility`, `digital`, `print`, `accessible` PDF/UA-2), Tufte-style margin notes, auto-wrapping tables, and explicit-geometry TikZ/SVG diagrams.

Authors write **meaning, not layout**. Semantic constructs — `[…]{.aside}` margin notes, `::: {.story-sequence}` ordered lists, `::: {.gate}` command boxes, `::: {.callout}` / `::: {.lane-block}` panels, native Pandoc figures (`![caption](src){#id alt=… layout=…}`), and native table captions (`: Caption {#id width=…}`) — replace hand-written LaTeX. An AST-aware linter (`next-chapter-lint`) checks documents against the dialect in [docs/CONVENTIONS.md](docs/CONVENTIONS.md), and the same semantic source renders to both PDF and HTML (`next-chapter-html`).

- **Authoring guide:** [docs/CONVENTIONS.md](docs/CONVENTIONS.md)
- **Explicit-position diagrams:** [docs/DIAGRAM-LAYOUT.md](docs/DIAGRAM-LAYOUT.md)
- **Using from another repository:** [docs/EXTERNAL-AUTHOR.md](docs/EXTERNAL-AUTHOR.md)
- **Contributor & agent architecture guide:** [AGENTS.md](AGENTS.md)
- **Current project handoff & status:** [HANDOFF.md](HANDOFF.md)

## Quick start (uv)

The repo exposes stable CLI entry points via `uv` while keeping the renderer in composable shell scripts, Lua filters, and Python checkers:

```bash
uv sync
uv run next-chapter-lint  report.md    # lint against the production Pandoc AST
uv run next-chapter-build report.md    # build PDF (primary deliverable)
uv run next-chapter-html  --check report.md  # self-contained HTML5 preview
uv run next-chapter-qa                 # build core fixtures + run all QA gates
uv run pytest                       # run the fast root toolkit test suite
```

Direct script invocation also works from any working directory:

```bash
./build-pdf.sh [--engine tectonic|xelatex|lualatex] [--profile compatibility|digital|print|accessible] [--palette default|conservative|ledger-leaf] <input.md> [output.pdf] [asset-dir]
./scripts/nc-lint.sh <input.md>
./scripts/build-html.sh --check [--palette default|conservative|ledger-leaf] <input.md> [output.html] [asset-dir]
./qa-pdf.sh [--profile P] [--engine E] [--paper letter|a4|both] [doc.md ...]
```

To start a new document, copy the starter skeleton:

```bash
mkdir -p my-report
cp templates/starter.md my-report/report.md
```

## Requirements

- **pandoc** (modern Pandoc 3.x — table AST and `pdfstandard=ua-2` tagging rely on it).
- **tectonic**, **xelatex**, or **lualatex** (`tectonic` is auto-preferred for `compatibility`; `xelatex`/`lualatex` for `digital`; `lualatex` is required for `accessible` PDF/UA-2).
- **XeLaTeX + PGF/TikZ** and the bundled **Libertinus** fonts (`pandoc/fonts/`) to regenerate explicit-geometry figures. Existing Mermaid fences require `mmdc` and Chromium.
- **ghostscript** (`gs`) to flatten Mermaid diagram fonts (required by `--profile digital`).
- **poppler** (`pdffonts`/`pdfinfo`/`pdftoppm`/`pdftotext`) for QA gates; optional **markdownlint-cli2** for line-precise Markdown lint and **veraPDF** for PDF/UA-2 validation.

## Repository layout

| Path | Role |
| --- | --- |
| `build-pdf.sh` | PDF entry point: resolves options/palette/engine, runs font preflight for `digital`, and invokes Pandoc with `defaults/next-chapter.yaml` + `pandoc/metadata.lua`. |
| `qa-pdf.sh` | Runs header macro parity, builds fixtures or caller-supplied docs, gates overfull boxes, fonts, veraPDF, near-blank pages, and page flow, and renders review PNGs into `build/qa/`. |
| `defaults/next-chapter.yaml` | Single source of truth for Pandoc reader extensions and Lua filter order (`story-style` → `mermaid-to-pdf` → `latex-table-layout` → `navigation`), shared by build, lint, and HTML. |
| `scripts/lib.sh` | Shared shell library (`require_cmd`, `front_matter_palette`) sourced by all four CLI shell scripts. |
| `scripts/nc-lint.sh` + `pandoc/nc-lint.lua` | AST dialect linter (runs with `--to native --shift-heading-level-by=0`), complemented by `markdownlint-cli2`. |
| `scripts/build-html.sh` + `pandoc/nc-extract-text.lua` | Self-contained HTML5 preview builder (`--embed-resources`); `--check` verifies every source heading and caption survives into HTML. |
| `pandoc/nc-common.lua` | Shared Lua helpers (single-pass LaTeX escaping, palette resolution, anchors, TOC/landscape heading helpers, warnings). |
| `pandoc/metadata.lua` | Composes `pandoc/header/shared.tex` into `pdf-header.tex` or `pdf-header-accessible.tex` and injects per-document front-matter macros. |
| `pandoc/story-style.lua` | `.aside` spans, `.story-sequence` lists, `.gate` boxes, callouts, lane-blocks, Ledger & Leaf Part openers (`.part-intro`), sprigs, and fill-by-rule records. |
| `pandoc/mermaid-to-pdf.lua` | Normalises native diagram figures and Mermaid fences, handles heading/intro pull and portrait/landscape placement for PDF, and emits SVG figures for HTML. |
| `pandoc/latex-table-layout.lua` | Weighted `tabularx`/`xltabular` tables with automatic `text → full → landscape` legibility escalation, repeating continuation headers, numeric `siunitx` columns, and row-overflow guards. |
| `pandoc/navigation.lua` | Opt-in chapter navigation strip (`navigation: chapters`), plus Ledger & Leaf stage lines and figure indexes. |
| `pandoc/header/shared.tex` + `pandoc/pdf-header*.tex` | Balanced reusable LaTeX blocks and the standard vs. tagging-safe PDF/UA-2 preambles (verified by `scripts/check_header_macros.py`). |
| `tokens/{colors,type,layout}.json` + `scripts/gen_tokens.py` | Single source of truth for palettes, typography, and frame geometry. Generates 12 outputs (`pdf-header*.tex` token blocks, `shared.tex` design tokens, `preview-*.css`, `mermaid-config-*.json`, `scripts/palette.py`). |
| `scripts/diagram_graph.py` + `scripts/diagram_layout.py` | Explicit-layout graph spec and glyph-measured TikZ/PDF + SVG renderer (shares identical coordinates across PDF and HTML). |
| `scripts/make_art.py` + `pandoc/art/` | Deterministic botanical vector art generator and generated plates/sprigs/tailpieces for `ledger-leaf`. |
| `scripts/check_*.py` | Automated verification tools: `check_header_macros.py`, `check_pdf_flow.py`, `check_colors.py`, `check_art.py`, `check_tagged_art.py`, `check_interaction.py`, `check_diagram_layout.py`. |
| `scripts/ad_ports/` | AD Ports example report diagram generators and explicit layout plans (kept separate from generic toolkit scripts). |
| `fixtures/` + `templates/starter.md` | Positive and negative (`lint-invalid/`, `build-invalid/`) fixtures and the authoring starter skeleton. |
| `tests/` | Fast root `pytest` suite (`uv run pytest`) verifying toolkit invariants, palettes, negative fixtures, and diagram engine contracts. |
| `docs/research/2026-11-pdf-quality/` | Historical PDF quality studies, council records, protected reader baselines, and wave/council milestone acceptance tests. |

## How per-document fields work

Pandoc includes header files verbatim, so `pandoc/metadata.lua` composes `pandoc/header/shared.tex` into the active preamble (`pdf-header.tex` or `pdf-header-accessible.tex`), escapes front-matter fields (`subtitle`, `author`, `eyebrow`, `footer`, `contentsintro`, `organization`, `docnumber`, `confidential`, `contact`), and injects them as LaTeX macro definitions. `title` and `date` flow through Pandoc's standard `\thetitle` / `\thedate`. If `footer` is omitted, it falls back to `title`.

## Testing & QA

```bash
uv run pytest                         # fast core toolkit suite (tests/)
./qa-pdf.sh                           # full fixture PDF build + visual/flow/font gates -> build/qa/
.venv/bin/python scripts/gen_tokens.py --check
.venv/bin/python scripts/check_header_macros.py
```

For council and design-overhaul milestone tests, see [AGENTS.md](AGENTS.md) and [HANDOFF.md](HANDOFF.md).
