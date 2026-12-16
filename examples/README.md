# Next Chapter Examples Gallery

Every example in this directory is a real, self-contained Semantic Markdown document that lints cleanly and builds both a typeset PDF and a self-contained HTML5 preview.

## Examples at a Glance

| Example | Style / Features Highlighted | Build Command |
| :--- | :--- | :--- |
| [`01-editorial-essay/`](01-editorial-essay/essay.md) | `palette: riso` + `edition: reader` — Tufte margin notes, full-row headings, semantic `.gain`/`.loss`/`.verdict-*` ink spans, callout tones | `uv run next-chapter build --profile digital examples/01-editorial-essay/essay.md build/examples/essay.pdf` |
| [`02-executive-report/`](02-executive-report/report.md) | `palette: default` — Full cover page, annotated TOC, multi-part navigation, `.story-sequence`, `.gate`, landscape vector diagrams, operational tables | `uv run next-chapter build --profile digital examples/02-executive-report/report.md build/examples/report.pdf` |
| [`03-botanical-monograph/`](03-botanical-monograph/monograph.md) | `palette: ledger-leaf` + `art: full` — Warm archival stock, botanical cover/part plates, sprigs, tailpieces, portrait lifecycle diagram | `uv run next-chapter build --profile digital examples/03-botanical-monograph/monograph.md build/examples/monograph.pdf` |
| [`04-digital-paper/`](04-digital-paper/paper.md) | `NC_WRITING_STYLE=horizon` (4 panoramic scenes) & `index` — Instrument Serif / Instrument Sans headers, decimal-aligned numeric tables | `NC_WRITING_STYLE=horizon uv run next-chapter build --profile digital examples/04-digital-paper/paper.md build/examples/paper-horizon.pdf` |
| [`05-custom-theme/`](05-custom-theme/README.md) | **Modifying the Look** — Compiles one Markdown file across all 5 palettes + print + Horizon + Index, plus a runnable custom diagram script | `bash examples/05-custom-theme/build-all-looks.sh` |

## Build & Verify All Examples

```bash
# Lint every example source
uv run next-chapter lint \
  examples/01-editorial-essay/essay.md \
  examples/02-executive-report/report.md \
  examples/03-botanical-monograph/monograph.md \
  examples/04-digital-paper/paper.md \
  examples/05-custom-theme/source.md

# Build all 9 visual variations of the customization specimen
bash examples/05-custom-theme/build-all-looks.sh

# Build a checked HTML5 preview for any example
uv run next-chapter html --check examples/02-executive-report/report.md build/examples/report.html
```

Want to create your own custom theme, adjust margins, or add a brand palette? Read the [Customization Cookbook](../docs/CUSTOMIZING.md).
