<div align="center">

# Next Chapter

**Publication-grade PDFs and self-contained HTML5 previews from one Semantic Markdown source.**

*Tufte margins · Five curated editorial palettes · Explicit-layout vector diagrams · Automated typography & PDF/UA-2 QA*

[![CI](https://github.com/tranquilo12/next-chapter/actions/workflows/ci.yml/badge.svg)](https://github.com/tranquilo12/next-chapter/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-245A48.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB.svg)](pyproject.toml)
[![Pandoc 3.x](https://img.shields.io/badge/Pandoc-3.x-5B4636.svg)](defaults/next-chapter.yaml)
[![PDF/UA-2](https://img.shields.io/badge/Accessibility-PDF%2FUA--2-1E4D3B.svg)](docs/CONVENTIONS.md)

<br>

![Next Chapter showcase: Horizon Digital Paper, Riso Tufte Reader, Ledger & Leaf Botanical Monograph, and Index Swiss Paper](docs/images/hero-spread.png)

[Quick Start](#quick-start) · [Palettes & Styles](#one-source-five-curated-palettes) · [Modifying the Look](#modifying-the-look-of-your-documents) · [Examples](examples/README.md) · [Author Guide](docs/CONVENTIONS.md) · [Customization Cookbook](docs/CUSTOMIZING.md)

</div>

---

## Why Next Chapter?

Technical reports, architectural specs, essays, and monographs deserve real book typography without forcing authors to wrestle with raw LaTeX macros or brittle browser print CSS.

- **Write plain, diffable Markdown** — Author margin notes (`.aside`), callouts (`.callout`), numbered narratives (`.story-sequence`), semantic ink spans (`.gain`, `.loss`, `.verdict-pass`), and adaptive tables (`tables: flow`) with zero raw LaTeX.
- **Restyle in one line** — Switch between five curated editorial palettes (`default`, `conservative`, `ledger-leaf`, `saffron`, `riso`), compact `edition: reader`, and two digital paper styles (`horizon` and `index`) without touching your prose.
- **Design tokens as a single source of truth** — Edit `tokens/{colors,type,layout}.json` once to regenerate all 17 LaTeX, HTML5 preview CSS, Mermaid, and Python outputs together — with automatic WCAG contrast, colorblind (CIEDE2000), and CMYK gamut checks.
- **Glyph-measured vector diagrams** — Declare explicit node coordinates and orthogonal routes in Python (`scripts/diagram_graph.py`) to produce identical selectable PDFs and embedded-font SVGs with zero text overlaps.
- **Automated typography & accessibility QA** — Every document can be gated by an AST linter (`next-chapter lint`), page-flow & embedded-font checks (`next-chapter qa`), HTML content parity verification (`next-chapter html --check`), and tagged **PDF/UA-2** validation (`--profile accessible` + `veraPDF`).

---

## Quick Start

```bash
git clone https://github.com/tranquilo12/next-chapter.git
cd next-chapter
uv sync

# 1. Scaffold a new document with sample diagram assets
uv run next-chapter init build/hello/brief.md --palette riso --edition reader

# 2. Lint the Semantic Markdown AST
uv run next-chapter lint build/hello/brief.md

# 3. Compile the typeset PDF
uv run next-chapter build --profile digital build/hello/brief.md build/hello/brief.pdf

# 4. Build a self-contained HTML5 preview and verify every heading & caption survives
uv run next-chapter html --check build/hello/brief.md build/hello/brief.html
```

Want to see every built-in style rendered from one source right away?

```bash
bash examples/05-custom-theme/build-all-looks.sh
```

---

## One Source, Five Curated Palettes

Change a single `palette:` key in YAML front matter (or pass `--palette NAME`) to transform the entire visual identity of the **exact same Markdown file** ([`examples/05-custom-theme/source.md`](examples/05-custom-theme/source.md)):

![Comparison of the same Markdown source compiled across default, conservative, ledger-leaf, saffron, and riso palettes](docs/images/palette-comparison.png)

| Palette | Ground & Accent | Typefaces | Designed For |
| :--- | :--- | :--- | :--- |
| **`default`** | Crisp white · paprika & gold | Libertinus Serif, Sans & DejaVu Mono | Technical & strategy reports |
| **`conservative`** | Crisp white · slate & deep navy | Libertinus Serif, Sans & DejaVu Mono | Executive briefs & formal filings |
| **`ledger-leaf`** | Book stock · burgundy & ochre + vector botanicals | Libertinus Serif, Sans & procedural art | Flagship monographs & long-form editions |
| **`saffron`** | Warm parchment · editorial crimson & gold | Newsreader, Instrument Serif & JetBrains Mono | Wide-margin Tufte essays |
| **`riso`** | Warm print stock · two-ink pine & terracotta | Newsreader, Instrument Serif & JetBrains Mono | Research papers, benchmarks & reader editions |

---

## Digital Paper Styles & Monochrome Print

Pair `palette: riso` and `contents: false` with `NC_WRITING_STYLE` for instant publication-ready papers — or pass `--profile print` for press-safe monochrome links and grays:

![Comparison of Horizon Sunrise, Horizon Blue Hour, Index Swiss Sans, and Print Profile](docs/images/writing-styles.png)

```bash
# Panoramic Horizon opening (scenes: sunrise | ember | blue-hour | mountain-mist)
NC_WRITING_STYLE=horizon NC_WRITING_SCENE=sunrise \
  uv run next-chapter build --profile digital examples/04-digital-paper/paper.md build/paper-horizon.pdf

# Crisp Swiss Index opening (Instrument Sans Bold + terracotta mark)
NC_WRITING_STYLE=index \
  uv run next-chapter build --profile digital examples/04-digital-paper/paper.md build/paper-index.pdf

# Monochrome print-ready PDF (black links & print-safe grays)
uv run next-chapter build --profile print examples/02-executive-report/report.md build/report-print.pdf
```

---

## Semantic Markdown That Reads Like Prose

Write clean Markdown; Next Chapter handles margin geometry, semantic ink, botanical plates, table continuation headers, and landscape figure rotation automatically:

```markdown
---
title: "Small Systems, Long Lives"
subtitle: "Plain-text publishing, legible margins, and documents built to outlast their tools"
eyebrow: "Editorial Essay"
date: "December 2026"
palette: riso
edition: reader
tables: flow
---

## Why Plain Text Endures {#plain-text desc="Separate meaning from presentation."}

[Side notes sit directly beside the paragraph they illuminate — no jumping to
page bottoms.]{.aside} Plain Markdown stays diffable in Git and lets semantic
spans signal a [measurable gain (+18.4 percent)]{.gain}, a
[regression (−4.2 percent)]{.loss}, or a [✓ Promoted]{.verdict-pass} verdict
without hard-coding hex colors in prose.

::: {.callout title="Core editorial principle"}
**Meaning lives in Markdown; appearance lives in tokens.**
:::
```

![Editorial features: semantic ink and margin notes, botanical part opener plate, and explicit-layout landscape vector diagram](docs/images/editorial-features.png)

---

## Modifying the Look of Your Documents

Next Chapter is engineered to be customized cleanly at five progressively deeper levels. Full copy-pasteable recipes live in the **[Customization Cookbook (`docs/CUSTOMIZING.md`)](docs/CUSTOMIZING.md)** and runnable **[`examples/05-custom-theme/`](examples/05-custom-theme/README.md)**.

| Level | What You Change | How |
| :--- | :--- | :--- |
| **1. Front matter** | Palette, paper size (`letter`/`a4`), `edition: reader`, `art: full\|marks\|none`, `tables: flow`, `contents: false` | Edit 1 line of YAML or pass `--palette` / `--paper` |
| **2. Writing style & profile** | Panoramic `horizon` scenes, Swiss `index`, `digital`, `print`, or tagged `accessible` PDF/UA-2 | Set `NC_WRITING_STYLE` / `NC_WRITING_SCENE` or `--profile` |
| **3. Color tokens** | Customize existing inks or add a brand-new palette across PDF, HTML5 CSS, Mermaid, and diagrams | Edit [`tokens/colors.json`](tokens/colors.json), then run `uv run next-chapter tokens` |
| **4. Typography & geometry** | Type scale, leading, text column width, margin-note width, and bundled fonts | Edit [`tokens/type.json`](tokens/type.json) / [`tokens/layout.json`](tokens/layout.json) and `pandoc/fonts/` |
| **5. Explicit vector diagrams** | Node positions (`Place`), orthogonal connector routes (`Route`), and semantic categories | Copy [`examples/05-custom-theme/custom_diagram.py`](examples/05-custom-theme/custom_diagram.py) |

### Design Token Single Source of Truth

Every color token compiles from JSON to all 17 downstream targets in one deterministic command — never hand-edit generated CSS or TeX token blocks:

```bash
# Edit tokens/colors.json, then regenerate all 17 LaTeX, CSS, Mermaid & Python outputs
uv run next-chapter tokens

# Verify zero drift between tokens/ and generated files (enforced in CI)
uv run next-chapter tokens --check
```

Every run automatically reports **WCAG contrast ratios**, **color-vision deficiency separation (CIEDE2000 for protanopia, deuteranopia, tritanopia)**, and **FOGRA39L CMYK print-gamut shifts**.

---

## Automated Quality Gates

A PDF that compiles without LaTeX errors can still ship clipped tables, stranded headings, or substituted system fonts. Next Chapter gates every stage:

| Gate | Command | What It Catches |
| :--- | :--- | :--- |
| **AST & dialect lint** | `uv run next-chapter lint <doc.md>` | Missing front matter, stray `# H1`, heading level jumps, broken `#id` links, raw LaTeX, unsupported emoji glyphs, numeric code spans in Tufte palettes |
| **PDF QA suite** | `uv run next-chapter qa <doc.md>` | Overfull `\hbox` (> 2 pt), unembedded or Type 3 fonts, near-blank pages, orphan headings, broken table continuation headers, missing link destinations |
| **Tagged PDF/UA-2** | `uv run next-chapter qa --profile accessible <doc.md>` | Validates structure tree and accessibility conformance via `veraPDF` (`ua2`) |
| **HTML content parity** | `uv run next-chapter html --check <doc.md>` | Verifies every source heading, table caption, and figure caption survives into the self-contained HTML5 file |
| **Diagram geometry** | `.venv/bin/python scripts/check_diagram_layout.py` | Overlapping labels, text outside frame, connector-over-text crossings, misaligned port steps, SVG/PDF parity, minimum placed font size |
| **Dual-header parity** | `.venv/bin/python scripts/check_header_macros.py` | Ensures every LaTeX macro emitted by Lua filters exists in both standard and accessible PDF preambles |

---

## CLI Reference

```text
next-chapter <command> [options]

Commands:
  build     Compile Markdown to PDF (--engine, --profile, --palette, --paper)
  html      Compile Markdown to a self-contained HTML5 preview (--check, --palette)
  lint      Lint Semantic Markdown AST & style rules
  qa        Run automated PDF QA gates (--profile, --paper a4|letter|both)
  tokens    Regenerate or verify design tokens (--check)
  palettes  List available palettes, writing styles, and PDF profiles
  init      Scaffold a starter Markdown document (--palette, --edition)
```

Direct command aliases are also installed: `next-chapter-build`, `next-chapter-html`, `next-chapter-lint`, and `next-chapter-qa`.

---

## Examples Gallery

All examples live in [`examples/`](examples/README.md) and are lint-tested in CI:

- **[`01-editorial-essay/`](examples/01-editorial-essay/essay.md)** — Two-ink `riso` Tufte reader edition with wide margin notes, semantic ink spans, and callout tones.
- **[`02-executive-report/`](examples/02-executive-report/report.md)** — Full cover page, annotated contents, multi-part navigation, `.story-sequence` cards, `.gate` blocks, operational tables, and landscape vector diagrams.
- **[`03-botanical-monograph/`](examples/03-botanical-monograph/monograph.md)** — `ledger-leaf` monograph with procedural cardamom, pepper, and saffron vector plates and section sprigs.
- **[`04-digital-paper/`](examples/04-digital-paper/paper.md)** — Digital paper rendered in panoramic `horizon` (`sunrise` / `blue-hour`) and Swiss `index` styles with decimal-aligned benchmark tables.
- **[`05-custom-theme/`](examples/05-custom-theme/README.md)** — One-command comparison script building all 9 visual looks from one Markdown file + runnable custom diagram script.

---

## Requirements

| Capability | Required Tools |
| :--- | :--- |
| Core setup & Python checks | [`uv`](https://docs.astral.sh/uv/) and Python 3.12+ (`uv sync`) |
| Markdown AST lint & HTML5 preview | Pandoc 3.8+ (tested on 3.14; optional: `markdownlint-cli2` for line-level Markdown checks) |
| Local & print PDF builds | Pandoc + Tectonic or XeLaTeX (`--engine`) |
| Digital delivery PDFs | XeLaTeX or LuaLaTeX + Ghostscript (`gs`) + Poppler (`pdffonts`) |
| Tagged PDF/UA-2 (`--profile accessible`) | LuaLaTeX with LaTeX PDF tagging support (optional: `veraPDF` for automated `ua2` validation) |
| Full PDF QA (`next-chapter qa`) | Bash 5, Poppler (`pdffonts`, `pdfinfo`, `pdftoppm`, `pdftotext`), Mermaid CLI (`mmdc`) |
| Native vector diagrams | XeLaTeX with PGF/TikZ and bundled fonts in `pandoc/fonts/` |

---

## Documentation

| Guide | Purpose |
| :--- | :--- |
| [Author Guide (`docs/CONVENTIONS.md`)](docs/CONVENTIONS.md) | Complete Semantic Markdown dialect, front matter, margin notes, tables, callouts, and glyphs |
| [Customization Cookbook (`docs/CUSTOMIZING.md`)](docs/CUSTOMIZING.md) | Modifying palettes, writing styles, design tokens, typography, margins, and diagrams |
| [Explicit-Layout Diagrams (`docs/DIAGRAM-LAYOUT.md`)](docs/DIAGRAM-LAYOUT.md) | Authoring deterministic glyph-measured TikZ/PDF + SVG architecture diagrams |
| [External Author Guide (`docs/EXTERNAL-AUTHOR.md`)](docs/EXTERNAL-AUTHOR.md) | Using Next Chapter from another repository with document-relative assets |
| [Examples Gallery (`examples/README.md`)](examples/README.md) | Five runnable example documents and build recipes |
| [Contributing (`CONTRIBUTING.md`)](CONTRIBUTING.md) | Local dev setup, invariants, and pull request checklist |
| [Agent & Architecture Guide (`AGENTS.md`)](AGENTS.md) | Repository map, invariants, and verification commands |

---

## License

Next Chapter is released under the **[MIT License](LICENSE)**.
Bundled open-source fonts (Libertinus, Newsreader, Instrument Serif, Instrument Sans, JetBrains Mono, Noto Sans Symbols 2, and DejaVu Sans Mono) retain their respective SIL OFL 1.1 and DejaVu licenses; see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
