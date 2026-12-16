# Example 05 — Modifying the Look

This folder demonstrates how Next Chapter separates prose from visual styling. The single file [`source.md`](source.md) compiles into **nine distinct visual editions** without changing a single word of Markdown.

## 1. Build All Nine Looks Side by Side

```bash
bash examples/05-custom-theme/build-all-looks.sh
```

This writes nine PDFs into `build/examples/custom-theme/`:

- `specimen-default.pdf` — Classic warm charcoal & paprika
- `specimen-conservative.pdf` — Executive slate & navy
- `specimen-ledger-leaf.pdf` — Archival cream & forest green
- `specimen-saffron.pdf` — Tufte crimson editorial
- `specimen-riso.pdf` — Two-ink pine & terracotta print editorial
- `specimen-print.pdf` — Monochrome press-safe links and grays
- `specimen-horizon-sunrise.pdf` — Panoramic Sunrise + Instrument Serif
- `specimen-horizon-blue-hour.pdf` — Panoramic Blue Hour + Instrument Serif
- `specimen-index.pdf` — Swiss Instrument Sans Bold + square mark

## 2. Generate a Custom Explicit-Layout Vector Diagram

Edit node positions (`Place`) or routes (`Route`) inside [`custom_diagram.py`](custom_diagram.py) and run:

```bash
PYTHONPATH=scripts .venv/bin/python examples/05-custom-theme/custom_diagram.py
```

The renderer outputs identical glyph-measured `token-flow.pdf` and `token-flow.svg` files into `build/examples/custom-diagram/`.

## 3. Go Deeper: Custom Palettes & Design Tokens

See [`docs/CUSTOMIZING.md`](../../docs/CUSTOMIZING.md) for recipes covering:

- Editing `tokens/colors.json`, `tokens/type.json`, and `tokens/layout.json`
- Regenerating all 17 downstream outputs with `uv run next-chapter tokens`
- Auditing WCAG contrast, colorblind separation, and CMYK print shift automatically
- Bundling custom `.otf` / `.ttf` typography
