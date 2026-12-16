# Contributing to Next Chapter

Thank you for contributing to **Next Chapter**! Whether you are refining typography, adding a palette, improving Lua filters, or fixing documentation, this guide covers the setup and invariants that keep the toolkit dependable.

## Development Setup

```bash
git clone https://github.com/tranquilo12/next-chapter.git
cd next-chapter
uv sync
```

Ensure Pandoc 3.x and at least one XeTeX/LuaTeX engine (`tectonic`, `xelatex`, or `lualatex`) plus Poppler (`pdffonts`, `pdfinfo`, `pdftoppm`, `pdftotext`) are on your `PATH`.

## Verification Commands

Run these checks before opening a pull request:

```bash
# 1. Design tokens match all 17 generated files
uv run next-chapter tokens --check

# 2. Both PDF preambles (standard & accessible PDF/UA-2) define every macro emitted by Lua filters
.venv/bin/python scripts/check_header_macros.py

# 3. Sample diagram geometry & PDF/SVG parity
.venv/bin/python scripts/check_diagram_layout.py

# 4. Full pytest regression suite
uv run pytest

# 5. End-to-end fixture QA gates (optional when editing LaTeX/Lua layout)
uv run next-chapter qa
```

## Key Architecture Invariants

1. **Design tokens are the single source of truth.** Never hand-edit generated files (`scripts/palette.py`, `pandoc/preview-*.css`, `pandoc/mermaid-config-*.json`, `pandoc/writing-colors.tex`, or `% BEGIN GENERATED TOKENS` blocks in `pandoc/*.tex`). Edit `tokens/colors.json`, `tokens/type.json`, or `tokens/layout.json`, then run `uv run next-chapter tokens`.
2. **Dual-header macro parity.** Every LaTeX command or environment emitted by `pandoc/*.lua` must exist in both `pandoc/pdf-header.tex` and `pandoc/pdf-header-accessible.tex`. Shared blocks belong in `pandoc/header/shared.tex` (`% NC BLOCK ... % NC END ...`) with balanced braces.
3. **No duplicate helpers.** Put shared Lua helpers in `pandoc/nc-common.lua` and shared shell helpers in `scripts/lib.sh`.
4. **Keep the toolkit document-agnostic.** Document-specific sources and custom diagram layouts belong in `examples/` or in the document's own repository.

## Pull Request Checklist

- [ ] Changes are scoped and clearly explained in the PR description.
- [ ] `uv run next-chapter tokens --check` passes (if tokens or CSS/TeX headers changed).
- [ ] `.venv/bin/python scripts/check_header_macros.py` reports 0 problems.
- [ ] `uv run pytest` passes without regressions.
- [ ] Visual changes include before/after rendered page screenshots when applicable.
