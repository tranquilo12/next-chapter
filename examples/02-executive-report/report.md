---
title: "Deterministic Document Publishing at Scale"
subtitle: "Reference architecture, design-token pipeline, and automated verification gates"
eyebrow: "Technical Report"
date: "December 2026"
author: "Next Chapter Architecture Group"
organization: "Next Chapter Open-Source Project"
docnumber: "NC-TR-01"
contact: "github.com/tranquilo12/next-chapter"
footer: "Deterministic Document Publishing at Scale"
palette: default
paper: letter
tables: flow
contentsintro: "Part I describes the end-to-end publishing architecture from Markdown source to PDF and HTML5 outputs. Part II specifies the verification gates and operational checklist used before delivery."
---

::: {.callout title="Executive summary"}

**Single source of truth.** Next Chapter compiles one semantic Markdown file into both a publication-grade PDF and a self-contained HTML5 preview using the same Pandoc AST and Lua filter chain.

**Zero silent fallbacks.** Automated gates check AST syntax, embedded typography, page-break flow, diagram label geometry, and optional PDF/UA-2 accessibility before any document ships.

:::

## System Architecture {#architecture desc="Trace how Markdown and design tokens flow into PDF, HTML5, and QA outputs." part="Part I — Publishing Architecture"}

[All three tools — build, lint, and HTML preview — share `defaults/next-chapter.yaml` so every stage inspects the identical AST.]{.aside} Separating semantic content from typographic presentation eliminates manual layout drift. Authors write Markdown using documented extensions; Lua filters transform those semantic elements into balanced LaTeX environments or clean HTML5 markup.

![One Markdown source and design token set drive typeset PDF, self-contained HTML5, and automated QA gates.](../../fixtures/diagram-assets/pipeline-architecture.pdf){#fig-pipeline alt="Markdown source and design tokens enter the Pandoc AST and Lua filter pipeline, producing typeset PDF and HTML5 previews verified by automated QA gates." layout="landscape"}

### Filter stages in deterministic order

Four Lua filters run in a fixed sequence so each stage builds cleanly on the last:

::: {.story-sequence}

1. **Semantic blocks (`story-style.lua`).** Converts `.aside` margin notes, `.callout` panels, `.story-sequence` narratives, `.gate` command blocks, and semantic ink spans.
2. **Vector figures (`mermaid-to-pdf.lua`).** Places native PDF/SVG figure pairs with captions, alt text, and optional landscape rotation; renders Mermaid fences when needed.
3. **Adaptive tables (`latex-table-layout.lua`).** Computes content-weighted column widths, applies editorial or operational styling, repeats headers across page breaks, and escalates overly wide tables cleanly to landscape.
4. **Reader navigation (`navigation.lua`).** Generates chapter navigation strips, stage lines, and cross-referenced figure indexes.

:::

## Design Token Propagation {#design-tokens desc="Generate LaTeX, CSS, Mermaid, and Python palettes from one JSON specification."}

[Never hand-edit generated stylesheets or token blocks. Update `tokens/colors.json` and run `next-chapter tokens`.]{.aside} Visual consistency across PDF chrome, HTML previews, and vector diagrams comes from a single JSON token tree (`tokens/colors.json`, `tokens/type.json`, and `tokens/layout.json`). Running the generator refreshes all seventeen downstream files atomically and audits contrast and color-vision separation.

| Output Target | Generated Artifact | Consumers |
|:--------------|:-------------------|:----------|
| LaTeX headers | `pandoc/header/shared.tex`, `pandoc/pdf-header*.tex`, `pandoc/writing-colors.tex` | Compatibility, digital, print, and accessible PDF profiles |
| HTML5 previews | `pandoc/preview-*.css` (5 palettes) | Self-contained HTML preview builds |
| Mermaid themes | `pandoc/mermaid-config-*.json` (5 palettes) | Embedded diagram rendering |
| Python renderers | `scripts/palette.py` | Native TikZ/SVG diagrams, botanical art, and color QA |

: Generated outputs synchronized by the design-token compiler (`scripts/gen_tokens.py`). {#tbl-tokens width="full"}

## Automated Verification Loop {#verification-loop desc="Gate every release on AST hygiene, page flow, typography, and accessibility." part="Part II — Quality Assurance"}

Every document passes through a deterministic five-stage verification loop before delivery. Any gate failure reports the exact offending page, table, or source line so authors fix the root cause in Markdown rather than patching output PDFs manually.

![An author-to-delivery verification loop routing lint and QA failures back to the Markdown source.](../../fixtures/diagram-assets/publishing-loop.pdf){#fig-loop alt="Five stages from Author through Lint AST, Typeset, Verify QA, to Deliver, with failed verification routing back to Author." layout="landscape"}

### Gate matrix across build profiles

Select the build profile that matches the delivery channel. See [System Architecture](#architecture) for how engine selection binds automatically to each profile.

| Profile | Engine Default | Font Preflight | Link Style | PDF/UA-2 Tagging | Primary Use |
|:--------|:---------------|:---------------|:-----------|:-----------------|:------------|
| `compatibility` | Tectonic / XeLaTeX | Optional | Palette ink | No | Fast local drafts |
| `digital` | XeLaTeX / LuaLaTeX | Enforced | Palette ink | No | Client & screen delivery |
| `print` | Tectonic / XeLaTeX | Optional | Black ink | No | Physical printing |
| `accessible` | LuaLaTeX (required) | Enforced | Palette ink | Yes (`veraPDF`) | Accessible publishing |

: Build profile matrix comparing engine selection, font verification, and PDF/UA-2 tagging. {#tbl-profiles width="full" variant="operational"}

### Release verification gate

Run the lint, build, HTML parity check, and PDF QA gate as a single reproducible sequence:

::: {.gate}

```bash
next-chapter lint report.md
next-chapter build --profile digital report.md build/report.pdf
next-chapter html --check report.md build/report.html
next-chapter qa --profile digital report.md
```

:::
