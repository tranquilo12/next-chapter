#!/usr/bin/env bash
#
# flatten-pdf.sh — convert the text in a diagram/mermaid asset PDF to vector
# paths, in place, so the combined report embeds only its real body-text fonts.
#
#   scripts/flatten-pdf.sh <asset.pdf> [pdf-version]
#
# Why: rsvg-convert / cairo (behind mermaid-cli) emit one font subset per
# converted asset PLUS an empty Type 3 glyph for every text element containing
# a space. Across a report with many diagrams this fragments the font set into
# dozens of Arial subsets and dozens of blank Type 3 fonts. Ghostscript's
# -dNoOutputFonts renders each glyph as a filled path, so the asset carries no
# fonts at all; the diagram is pixel-identical and its label text is preserved
# as the figure's alt text in the Markdown source (figure-meta / accTitle).
#
# This is deliberately scoped to DIAGRAM ASSETS ONLY. Body text is never
# flattened, so the report stays selectable, searchable, and copy/paste-clean.
#
# Ghostscript is an optional dependency: if `gs` is absent this is a no-op with
# a warning, so the toolkit still builds (the un-flattened asset just keeps its
# fonts). The `digital` build profile can require it via preflight.
set -euo pipefail

PDF="${1:?usage: flatten-pdf.sh <asset.pdf> [pdf-version]}"
PDFVER="${2:-1.5}"

[ -f "$PDF" ] || { echo "flatten-pdf: not found: $PDF" >&2; exit 1; }

if ! command -v gs >/dev/null 2>&1; then
    echo "flatten-pdf: ghostscript (gs) not found; leaving $PDF with embedded diagram fonts" >&2
    exit 0
fi

TMP="$(mktemp -t flatten-pdf.XXXXXX.pdf)"
trap 'rm -f "$TMP"' EXIT

# -dNoOutputFonts: text -> paths.  Preserve the exact MediaBox (the mermaid
# filter parses it for aspect/layout) by NOT rescaling; pdfwrite keeps it.
if gs -q -dNOPAUSE -dBATCH -dSAFER -sDEVICE=pdfwrite \
      -dNoOutputFonts \
      -dCompatibilityLevel="$PDFVER" \
      -dAutoRotatePages=/None \
      -o "$TMP" "$PDF" 2>/dev/null && [ -s "$TMP" ]; then
    mv "$TMP" "$PDF"
else
    echo "flatten-pdf: gs failed on $PDF; keeping original" >&2
    exit 0
fi
