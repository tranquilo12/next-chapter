# Customizing the Look of Your Documents

Next Chapter separates **what you write** (Semantic Markdown) from **how it looks** (palettes, writing styles, design tokens, and build profiles). You can transform the look of any document at five levels — from a one-line YAML change to a full custom color system and typographic scale.

---

## Level 1: Zero-Code Front-Matter Switches

Change the look of any document in seconds by editing its YAML front matter — no LaTeX or CSS required:

```yaml
---
title: "Quarterly Architecture Review"
subtitle: "Reliability, throughput, and operating margins"
eyebrow: "Technical Brief"
date: "December 2026"
author: "Systems Team"
palette: riso        # default | conservative | ledger-leaf | saffron | riso
edition: reader      # optional compact Tufte layout (for saffron or riso)
art: full            # full | marks | none (for ledger-leaf)
paper: letter        # letter | a4
tables: flow         # allow tall tables to continue with repeated headers
contents: true       # set false to omit the Table of Contents
---
```

### Built-in palettes

| Palette | Character | Ground & Accent | Typography |
| :--- | :--- | :--- | :--- |
| `default` | Classic editorial report | Crisp white ground, warm paprika & gold rules | Libertinus Serif + Sans + DejaVu Sans Mono |
| `conservative` | Executive & legal brief | Crisp white ground, muted slate & deep navy | Libertinus Serif + Sans + DejaVu Sans Mono |
| `ledger-leaf` | Botanical monograph edition | Clean book stock, deep burgundy & ochre + vector botanical plates/sprigs | Libertinus Serif + Sans + deterministic art |
| `saffron` | Wide-margin Tufte essay | Warm parchment stock, editorial crimson & gold rule | Newsreader + Instrument Serif + JetBrains Mono |
| `riso` | Two-ink print editorial | Warm print stock, forest pine & terracotta two-ink system | Newsreader + Instrument Serif + JetBrains Mono |

You can also override front matter from the CLI without editing the Markdown file:

```bash
uv run next-chapter build --palette ledger-leaf report.md build/report-monograph.pdf
uv run next-chapter build --palette riso --paper a4 report.md build/report-riso-a4.pdf
uv run next-chapter build --profile print report.md build/report-print.pdf
```

---

## Level 2: Digital Paper Writing Styles (`horizon` & `index`)

When compiling a `palette: riso` document with `contents: false` and `--profile digital`, two editorial paper styles transform the opening cover header and palette tone:

### Horizon — Panoramic editorial header

Uses **Instrument Serif** display type, warm twilight/paper ink tones, and a full-bleed panoramic artwork strip (`sunrise`, `ember`, `blue-hour`, or `mountain-mist`):

```bash
NC_WRITING_STYLE=horizon NC_WRITING_SCENE=sunrise \
  uv run next-chapter build --profile digital paper.md build/paper-sunrise.pdf

NC_WRITING_STYLE=horizon NC_WRITING_SCENE=blue-hour \
  uv run next-chapter build --profile digital paper.md build/paper-blue-hour.pdf
```

To use your own custom panoramic banner image, replace or add a landscape JPEG in `pandoc/art/horizon-<scene>.jpg` (2400 × 600 px recommended) and update the scene map in `pandoc/writing-horizon.tex`.

### Index — Swiss modernist header

Uses **Instrument Sans Bold**, stark high-contrast monochrome ink, terracotta rule accents, and a geometric square opener mark:

```bash
NC_WRITING_STYLE=index \
  uv run next-chapter build --profile digital paper.md build/paper-index.pdf
```

---

## Level 3: Build Profiles (`compatibility`, `digital`, `print`, `accessible`)

Change output behavior for screen, physical press, or assistive readers without touching your Markdown:

| Profile | Command Flag | Visual & Technical Effect |
| :--- | :--- | :--- |
| `compatibility` | `--profile compatibility` | Fast local builds with Tectonic or XeLaTeX; font fallbacks permitted. |
| `digital` | `--profile digital` | Client/screen delivery; enforces real embedded fonts and Ghostscript vector flattening. |
| `print` | `--profile print` | Converts colored links to print-safe black ink and shifts chrome to print-tested grays. |
| `accessible` | `--profile accessible` | Emits tagged **PDF/UA-2** structure trees via LuaLaTeX (`\DocumentMetadata{tagging=on}`), validated by `veraPDF`. |

---

## Level 4: Customizing Colors, Typography & Margins via Design Tokens

Every color, font size, and page dimension in Next Chapter flows from **three JSON Single Sources of Truth** under `tokens/`:

```text
tokens/
├── colors.json   → Named inks, 5 palette chrome maps, HTML preview & Mermaid themes, writing styles
├── type.json     → Type scale (cover title, section headings, body, notes, micro labels)
└── layout.json   → Page margins, text measure, wide margin width, and vertical rhythm
```

**Never hand-edit generated files** (`scripts/palette.py`, `pandoc/preview-*.css`, `pandoc/mermaid-config-*.json`, `pandoc/writing-colors.tex`, or `% BEGIN GENERATED TOKENS` blocks in `pandoc/*.tex`). Instead, edit `tokens/*.json` and compile all 17 downstream outputs in one command:

```bash
uv run next-chapter tokens          # Regenerates all 17 files + runs WCAG/CVD/CMYK audit
uv run next-chapter tokens --check  # Verifies every generated output is in sync
```

### Recipe A: Tweak an existing palette's inks

1. Open `tokens/colors.json` and locate the named ink under `"inks"` (for example `"riso_pine"` or `"paprika"`), or modify the palette's `"chrome"` and `"preview"` roles under `"palettes.<name>"`.
2. Regenerate all downstream files:

   ```bash
   uv run next-chapter tokens
   ```

3. Inspect the automatic color report printed by `scripts/check_colors.py`:
   - **WCAG contrast** (4.5:1 text / 3.0:1 graphical rules)
   - **Color-vision deficiency separation** (CIEDE2000 under protanopia, deuteranopia, tritanopia)
   - **CMYK print gamut shift** (FOGRA39L coated profile)
4. Rebuild your PDF and HTML preview — both automatically pick up the new inks!

### Recipe B: Add a brand-new palette (e.g., `nordic-slate`)

1. Add your named inks to `"inks"` in `tokens/colors.json`:

   ```json
   "nordic_ground": "#F7F9FB",
   "nordic_ink": "#16202A",
   "nordic_accent": "#1E5F74",
   "nordic_muted": "#516272",
   "nordic_rule": "#8FA0B0"
   ```

2. Copy one of the entries under `"palettes"` (such as `"conservative"` or `"riso"`) to `"nordic-slate"` and point its `$ref` entries to your new inks.
3. Register `"nordic-slate"` in:
   - `scripts/gen_tokens.py` (so `preview-nordic-slate.css`, `mermaid-config-nordic-slate.json`, and header tokens are generated)
   - `scripts/lib.sh`, `build-pdf.sh`, `scripts/build-html.sh`, `pandoc/metadata.lua`, and `pandoc/nc-lint.lua` (valid palette list)
4. Run the verification triplet:

   ```bash
   uv run next-chapter tokens
   .venv/bin/python scripts/check_header_macros.py
   uv run pytest
   ```

### Recipe C: Adjust typography scale or margin proportions

- **Font scale:** Edit `tokens/type.json` (`body`, `section`, `title`, `aside`, `micro`) to adjust point sizes and leading across both standard and accessible headers.
- **Margins & column widths:** Edit `tokens/layout.json` to adjust text column width (`textwidth`), margin note width (`marginparwidth`), and gutter separation (`marginparsep`).
- **Custom fonts:** Drop `.otf` or `.ttf` font files (plus their license file) into `pandoc/fonts/`, reference them in `pandoc/header/shared.tex` or `pandoc/pdf-header.tex`, and add the font family substring to `fixtures/qa-font-allowlist.txt` so `next-chapter qa` approves them.

---

## Level 5: Custom Explicit-Layout Vector Diagrams

For architectural diagrams, state machines, and process flows, Next Chapter ships a deterministic TikZ/PDF + SVG renderer (`scripts/diagram_graph.py` and `scripts/diagram_layout.py`) where you declare exact coordinates in PDF points:

```bash
PYTHONPATH=scripts .venv/bin/python examples/05-custom-theme/custom_diagram.py
```

Open [`examples/05-custom-theme/custom_diagram.py`](../examples/05-custom-theme/custom_diagram.py) to tweak node coordinates (`Place(x, y, width)`), category colors (`palette="commercial" | "execution" | "regulatory" | "decision" | "asset"`), and orthogonal connector lanes (`Route("east", "west", via=(...))`). Every render automatically rejects text overlaps, frame overflows, and short misaligned steps.

See [Diagrams with explicit positions](DIAGRAM-LAYOUT.md) for the complete layout API.

---

## Try the Side-by-Side Comparison Script

Render the exact same Markdown document across all 5 palettes, both digital paper styles, and the monochrome print profile in one command:

```bash
bash examples/05-custom-theme/build-all-looks.sh
```

All 9 rendered PDFs appear in `build/examples/custom-theme/`.
