---
title: "One Manuscript, Many Editions"
subtitle: "A compact specimen for comparing Next Chapter palettes, writing styles, and print profiles"
eyebrow: "Style Specimen"
date: "December 2026"
author: "Next Chapter Design System"
organization: "Theme Comparison Suite"
footer: "One Manuscript, Many Editions"
palette: default
contents: false
paper: letter
tables: flow
---

## Typography & Margin Rhythm {#rhythm desc="Observe how heading weight, margin width, and accent ink adapt per palette."}

[Margin notes shift automatically between generous Tufte columns (`riso`, `saffron`) and classic report proportions (`default`, `conservative`, `ledger-leaf`).]{.aside} Every word in this specimen stays unchanged across renders. Switching only `--palette`, `--profile`, or `NC_WRITING_STYLE` transforms typography, ground tint, rule hairlines, table chrome, and semantic ink while preserving identical document structure.

In editorial palettes (`riso` and `saffron`), inline semantic spans emphasize directional findings without hard-coding colors in Markdown: [throughput gained +24.8 percent]{.gain}, [tail latency regressed −3.1 ms]{.loss}, and release readiness moved to [✓ Promoted]{.verdict-pass}.

::: {.callout title="Zero-edit restyling"}

**Try it yourself.** Run `build-all-looks.sh` from the custom-theme folder to compile this exact Markdown source across all five palettes, both writing styles (`horizon` and `index`), and the monochrome `--profile print` build.

:::

## Comparative Data Table {#metrics desc="Inspect how editorial rules, alignment, and accents transform across looks."}

| Theme | Ground Tone | Primary Accent | Body Typeface | Best Fit |
|:------|:------------|:---------------|:--------------|:---------|
| `default` | Crisp white | Warm paprika & gold | Libertinus Serif | Technical & strategy reports |
| `conservative` | Crisp white | Deep slate navy | Libertinus Serif | Board packets & formal briefs |
| `ledger-leaf` | Crisp book stock | Deep burgundy & ochre | Libertinus Serif | Monographs & botanical editions |
| `saffron` | Warm parchment | Editorial crimson | Newsreader | Long-form Tufte essays |
| `riso` | Warm print paper | Two-ink pine & terracotta | Newsreader | Research papers & digital prints |

: Palette comparison showing how one source adapts to five distinct editorial identities. {#tbl-looks width="full"}

### Structural cues in prose

::: {.story-sequence}

1. **Front-matter switches.** Set `palette:`, `edition:`, `art:`, `paper:`, or `tables:` at the top of any document.
2. **Design-token customization.** Edit `tokens/colors.json`, `tokens/type.json`, or `tokens/layout.json`, then run `next-chapter tokens` to regenerate all LaTeX, CSS, and diagram outputs together.
3. **Automated contrast audit.** Every token update runs WCAG contrast, color-vision deficiency (CIEDE2000), and CMYK print-gamut checks automatically.

:::
