#!/usr/bin/env bash
# Compile the same Markdown source into every built-in palette, writing style,
# and print profile so you can compare the visual transformation side by side.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
SRC="$SCRIPT_DIR/source.md"
OUT="$ROOT_DIR/build/examples/custom-theme"
mkdir -p "$OUT"

for pal in default conservative ledger-leaf saffron riso; do
    echo "── Building palette: $pal ──"
    "$ROOT_DIR/build-pdf.sh" --profile digital --palette "$pal" "$SRC" "$OUT/specimen-$pal.pdf"
done

echo "── Building monochrome print profile ──"
"$ROOT_DIR/build-pdf.sh" --profile print --palette default "$SRC" "$OUT/specimen-print.pdf"

echo "── Building Horizon digital paper (sunrise & blue-hour) ──"
NC_WRITING_STYLE=horizon NC_WRITING_SCENE=sunrise \
    "$ROOT_DIR/build-pdf.sh" --profile digital --palette riso "$SRC" "$OUT/specimen-horizon-sunrise.pdf"
NC_WRITING_STYLE=horizon NC_WRITING_SCENE=blue-hour \
    "$ROOT_DIR/build-pdf.sh" --profile digital --palette riso "$SRC" "$OUT/specimen-horizon-blue-hour.pdf"

echo "── Building Index digital paper ──"
NC_WRITING_STYLE=index \
    "$ROOT_DIR/build-pdf.sh" --profile digital --palette riso "$SRC" "$OUT/specimen-index.pdf"

echo "Done! Rendered 9 editions into $OUT"
ls -lh "$OUT"/*.pdf
