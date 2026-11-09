# next-chapter

A self-contained toolkit that renders a Markdown document into a polished, client-facing PDF using the warm "spice" design system (paprika/saffron palette, Tufte-style wide margin, styled sections, numbered stories, gate boxes, callouts, and diagrams with explicit positions and connector routes).

It is **document-agnostic**: point it at any Markdown file that follows the conventions in [`docs/CONVENTIONS.md`](docs/CONVENTIONS.md) and it builds. Everything specific to a given document — title, subtitle, date, footer — comes from that file's own YAML front matter. Nothing in the toolkit is tied to a particular project, so you can drop this folder anywhere.

Authors write **meaning, not layout**. Semantic constructs — `[…]{.aside}` margin notes, `::: {.story-sequence}` ordered lists, `::: {.gate}` command boxes, native Pandoc figures (`![caption](src){#id alt=… layout=…}`) and native table captions (`: Caption {#id width=…}`) — replace hand-written LaTeX. An AST-aware linter (`next-chapter-lint`) checks a document against the dialect, and the same semantic source renders to both the PDF and a self-contained HTML preview (`next-chapter-html`). The older raw-LaTeX patterns still build, but emit deprecation warnings and fail the linter.

For figures with fixed alignment, use the diagram layout guide. PDF and HTML use the same editable positions. The aligned AD Ports edition shows the system in a complete report. [Layout guide](docs/DIAGRAM-LAYOUT.md) · [Complete reader edition](docs/research/2026-11-pdf-quality/AD-PORTS-ALIGNED-READER.pdf)

## Standalone repo + uv

For a document in another repository, use the [external author guide](docs/EXTERNAL-AUTHOR.md).

The intended home for this toolkit is now **`~/Projects/next-chapter`** as its own repository. The repo includes a tiny Python wrapper package so `uv` can manage the local virtualenv and expose stable CLI entry points, while the real renderer stays in the shell scripts.

```bash
uv sync
uv run next-chapter-build report.md    # the PDF (primary artifact)
uv run next-chapter-lint  report.md    # check the document against the Next Chapter dialect
uv run next-chapter-html  report.md    # a self-contained HTML preview (secondary artifact)
uv run next-chapter-qa                 # build fixtures + gate fonts/overfull/blank pages
```

Direct script usage still works when you want it:

```bash
./build-pdf.sh report.md
./scripts/nc-lint.sh report.md
./scripts/build-html.sh --check report.md
```

## Usage

```bash
./build-pdf.sh <input.md> [output.pdf] [asset-dir]
```

- `input.md` — the Markdown source.
- `output.pdf` — defaults to the same folder and basename as the input, with a `.pdf` extension.
- `asset-dir` — cache for rendered Mermaid diagrams; defaults to `<output-dir>/pdf-assets`.

```bash
# Simplest: writes ./report.pdf next to the source
./build-pdf.sh report.md

# Explicit output path
./build-pdf.sh docs/plan.md build/plan.pdf
```

To start a new document, copy the skeleton:

```bash
mkdir -p my-report
cp templates/starter.md my-report/report.md
```

## Requirements

A native vector figure supplies a PDF for print and an SVG for HTML. The following tools support the local build.

- **pandoc** (a modern build, ≥ 2.10 — the table layout relies on the current table AST).
- **XeLaTeX**, **PGF/TikZ**, and the **Libertinus** fonts regenerate the editable AD Ports figures. Existing Mermaid fences require `mmdc` and Chromium.
- **tectonic** *or* **xelatex** as the PDF engine (tectonic is auto-preferred if present).
- Optional but recommended fonts: **TeX Gyre Pagella / Heros / Adventor** and **DejaVu Sans Mono**. The header guards every font with `\IfFontExistsTF`, so it still compiles (less prettily) if they are absent.
- **ghostscript** (`gs`) for clean diagram fonts, required by `--profile digital`.
- **markdownlint-cli2** (optional) — the linter runs it as a complementary line-precise check when present. **poppler** (`pdffonts`/`pdfinfo`/`pdftoppm`) for QA.

## What's in here

| Path | Role |
|------|------|
| `build-pdf.sh` | PDF entry point. Resolves paths, pulls front-matter scalars, and runs pandoc with the shared defaults + filters + header. |
| `scripts/nc-lint.sh` + `pandoc/nc-lint.lua` | The Next Chapter AST linter: parses with the production reader and rejects invalid dialect (metadata enums, body H1s, heading jumps, duplicate/broken ids, raw LaTeX, unknown classes, un-captioned figures/tables, unsupported glyphs). Complemented by `markdownlint-cli2`. |
| `scripts/build-html.sh` + `pandoc/preview-<palette>.css` | The HTML preview: a second pandoc pass to a self-contained HTML5 file through the same filters; `--check` asserts all source content is present. |
| `defaults/next-chapter.yaml` | The single source of truth for the reader extensions and the Lua filter order, shared by build, lint, and HTML. |
| `qa-pdf.sh` | Builds QA fixtures/docs, gates fonts/overfull/near-blank pages and page flow, and renders PNGs with `pdftoppm` for visual review. |
| `scripts/check_pdf_flow.py` | Compares a Markdown source with its visible PDF pages: rows, column labels, headings, figures, story lists, and link destinations. |
| `pandoc/pdf-header.tex` | The LaTeX design system: palette, fonts, geometry, title page, TOC, headings, gate/callout boxes, numbered lists, table styling. |
| `pandoc/story-style.lua` | `.aside` spans, `.story-sequence` ordered lists, `.gate` boxes; strips manual section numbers; styles Tasks / Acceptance criteria labels; renders callouts and lane-blocks; drops `---` rules. |
| `pandoc/mermaid-to-pdf.lua` | Normalises native figures / attributed Mermaid fences and places them (keep-with-heading, per-diagram portrait/landscape, fill-to-size); renders SVG figures for the HTML preview. |
| `pandoc/latex-table-layout.lua` | Renders tables with auto width policy (text-width vs full-width) and native `width=`/caption support, wrapping columns, and the breakable/non-breaking decision. |
| `scripts/diagram_layout.py` | Measures visible text and emits the same diagram geometry to TikZ/PDF and SVG. |
| `pandoc/mermaid-config-<palette>.json` | Theme for existing Mermaid sources. The front-matter `palette` key selects the file (no key: `default`). `pandoc/mermaid-config.json` and `pandoc/preview.css` are copies of the `default` files for callers that use the old names. |
| `tokens/colors.json` | The one color source. Each token has a `$value` and a `usage` (`text`, `graphic` or `decorative`). It holds the `default` and `conservative` palettes, the print colors, the lane colors and the `botanical.specimen` ramps. |
| `scripts/gen_tokens.py` | Writes the color outputs from `tokens/colors.json`: the marked blocks in both PDF headers, the Mermaid config and preview style sheet of each palette, and `scripts/palette.py`. `--check` writes nothing and exits 1 when an output is out of date. |
| `scripts/palette.py` | Generated. The token values as Python constants. Do not edit it; change `tokens/colors.json` and run `python3 scripts/gen_tokens.py`. |
| `fixtures/layout-qa.md` | Focused fixture that exercises figures, tables, and every semantic construct. |
| `fixtures/lint-invalid/` | Deliberately invalid documents proving the linter's diagnostics. |
| `templates/starter.md` | Copy-paste skeleton showing every supported element in the new syntax. |
| `docs/CONVENTIONS.md` | The markdown conventions a document must follow. |

Filters run in order: `story-style` → `mermaid` → `table` (defined once in `defaults/next-chapter.yaml`). Each filter is format-guarded, so the linter (which writes `native`) sees the un-transformed semantic AST.

## Visual QA

```bash
bash qa-pdf.sh
```

That builds the default fixtures into `build/qa/`, writes `summary.tsv` with any near-blank pages,
records per-page text counts, and renders page PNGs for manual review.

## How per-document fields work

pandoc includes header files verbatim, so the LaTeX header can't read `$subtitle$`/`$footer$` on its own. `build-pdf.sh` extracts those two keys from the front matter, LaTeX-escapes them, and injects them as `\renewcommand` overrides after the header. `title` and `date` need no help — the header reads them via `\thetitle` / `\thedate`, which pandoc populates from the front matter. A document with no `subtitle:` simply omits that line on the title page; with no `footer:`, the footer falls back to the title.

## Relationship to GAutomations

The Spice Devis master plan is now just another input to this toolkit. `GAutomations/scripts/build_pdf.sh` resolves the standalone toolkit via `NEXT_CHAPTER_ROOT`, then `$HOME/Projects/next-chapter`, then a legacy sibling fallback, so the familiar command still works after the repo moves out on its own. The old `GAutomations/scripts/pandoc/` copies have been removed so fixes land only in this folder.
