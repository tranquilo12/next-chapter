# Changelog

All notable changes to **Next Chapter** are documented in this file.

## [1.0.0] — 2026-12-16

### Highlights

- **Unified `next-chapter` CLI**: Single entry point (`next-chapter build | html | lint | qa | tokens | palettes | init`) alongside direct script aliases (`next-chapter-{build,html,lint,qa}`).
- **Five Curated Editorial Palettes**: `default`, `conservative`, `ledger-leaf` (with deterministic botanical vector artwork), `saffron` (Tufte wide-margin editorial), and `riso` (two-ink editorial with full-row headings and semantic ink spans).
- **Compact Reader Edition & Digital Paper Styles**: Support for `edition: reader`, plus `NC_WRITING_STYLE=horizon` (four panoramic scenes with Instrument Serif) and `NC_WRITING_STYLE=index` (Instrument Sans Bold).
- **Four Purpose-Built PDF Profiles**: `compatibility`, `digital` (enforced embedded fonts + Ghostscript diagram flattening), `print` (monochrome press-safe links), and `accessible` (LuaLaTeX tagged PDF/UA-2 with `veraPDF` validation).
- **Design-Token Single Source of Truth**: `tokens/{colors,type,layout}.json` compiles 17 downstream LaTeX, CSS, Mermaid, and Python outputs and automatically audits WCAG contrast, color-vision deficiency (CIEDE2000), and CMYK gamut shift.
- **Explicit-Layout Vector Diagrams**: Shared TikZ/PDF + SVG renderer (`scripts/diagram_graph.py`, `scripts/diagram_layout.py`) with real glyph-box measurement, orthogonal routing, and zero-overlap verification.
- **Automated AST Lint & PDF QA Gates**: Pandoc AST dialect linter (`nc-lint`) and PDF QA pipeline (`qa-pdf.sh`) verifying page flow, repeated table headers, embedded fonts, overfull boxes, and near-blank pages.
- **Examples & Customization Gallery**: Five runnable example projects and a step-by-step [Customization Cookbook](docs/CUSTOMIZING.md).
