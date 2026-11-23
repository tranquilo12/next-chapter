# next-chapter

next-chapter builds a PDF and a self-contained HTML preview from one Markdown source. The PDF is the primary output. Use the toolkit for reports, briefs, and other documents with tables, figures, and internal links.

## What the toolkit does

- Builds PDFs in Letter or A4 with a title page, contents, numbered sections, and optional chapter navigation.
- Formats margin notes, callouts, ordered story lists, tables with repeated column labels, and vector figures.
- Offers three palettes, including Ledger & Leaf with optional botanical art.
- Offers four PDF build profiles for local use, digital delivery, print, and tagged PDF/UA-2 output. See [Build profiles](docs/CONVENTIONS.md#build-profiles---profile).
- Uses one layout for each native diagram's PDF and SVG. The author sets node positions and connector routes. See [Diagrams with explicit positions](docs/DIAGRAM-LAYOUT.md).
- Checks the Markdown syntax and the built output. The HTML check covers headings and figure and table captions. The PDF checks cover page flow, fonts, and other properties of the file.

The AD Ports reports are reference documents. The [Ledger & Leaf showcase](docs/showcase/ad-ports.md) shows how one report uses the palette and art in PDF. The showcase includes PDF figures only. Use the starter to try both output formats.

Use the same toolkit with sources and figures that you keep in your own repository. See [External author guide](docs/EXTERNAL-AUTHOR.md).

## Build the starter

Run these commands from the toolkit checkout. The starter uses a figure supplied with the checkout. The output files go into `build/quick-start/`.

```bash
uv sync
uv run next-chapter-lint templates/starter.md
uv run next-chapter-build templates/starter.md build/quick-start/starter.pdf
uv run next-chapter-html --check templates/starter.md build/quick-start/starter.html
```

Use the [starter](templates/starter.md) and the [author guide](docs/CONVENTIONS.md) for a new document. Give each new diagram a native PDF and an SVG with the same base name. Use the [external build procedure](docs/EXTERNAL-AUTHOR.md#build-from-the-source-directory) for a source outside this checkout.

## Requirements

| Work | Tools |
| --- | --- |
| Set up the checkout | `uv` and Python 3.12 or later. Run `uv sync` to install the Python dependencies. |
| Lint Markdown and build HTML | Pandoc 3.x. If present, `markdownlint-cli2` adds line-level checks. |
| Build a local or print PDF | Pandoc and Tectonic or XeLaTeX. You can select the engine with `--engine`. |
| Build a digital PDF | Ghostscript. The default engine search uses XeLaTeX, then LuaLaTeX. The font preflight for palettes other than Ledger & Leaf needs Poppler's `pdffonts` and Libertinus fonts. |
| Build and validate a tagged PDF | LuaLaTeX with LaTeX tagging support. Use `verapdf` to validate PDF/UA-2. |
| Build older Mermaid diagrams | `mmdc` and Chromium. |
| Run PDF QA | Bash 5, the tools for the selected PDF profile, `mmdc`, and Poppler (`pdffonts`, `pdfinfo`, `pdftoppm`, `pdftotext`). |
| Generate native figures | XeLaTeX with PGF/TikZ and the Libertinus fonts. See the [diagram guide](docs/DIAGRAM-LAYOUT.md#tools-and-checks). |

The `uv run next-chapter-*` commands call shell scripts that live in the checkout. Keep the checkout available when you build documents. See [External author guide](docs/EXTERNAL-AUTHOR.md#build-from-the-source-directory).

## Find the right guide

| Task | Start here |
| --- | --- |
| Write Markdown, set front matter, or choose a profile | [Author guide](docs/CONVENTIONS.md) |
| Generate or inspect native diagrams | [Diagram guide](docs/DIAGRAM-LAYOUT.md) |
| Build and check documents from another repository | [External author guide](docs/EXTERNAL-AUTHOR.md) |
| Change the toolkit or run its tests | [Contributor and agent guide](AGENTS.md) |
| Continue project work | [Project handoff](HANDOFF.md) |
| Find earlier reports, studies, and design decisions | [Research and report records](HANDOFF.md#files-and-checks) |

## Check changes and output

```bash
uv run pytest
uv run next-chapter-qa
```

`pytest` runs the toolkit regression tests. `next-chapter-qa` builds the fixture PDFs and writes its summary and page images to `build/qa/`. Color findings appear separately from the pass or fail result. Review the final pages for the selected profile and paper size. See [Delivery checks](docs/EXTERNAL-AUTHOR.md#check-the-delivered-pdf).
