#!/usr/bin/env bash
#
# Build one or more Markdown fixtures through next-chapter, flag near-blank pages,
# and render page PNGs for visual review.
#
# Usage:
#   ./qa-pdf.sh [--out-dir DIR] [doc.md ...]
#
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_DIR="$ROOT_DIR/build/qa"
declare -a DOCS=()

usage() {
    cat >&2 <<EOF
Usage: qa-pdf.sh [--out-dir DIR] [doc.md ...]

If no docs are provided, the script builds:
  - next-chapter/fixtures/layout-qa.md
  - ../GAutomations/Spice-Devis-Automation-Master-Plan.md (if present)
EOF
    exit 2
}

require_cmd() {
    which "$1" >/dev/null 2>&1 || { echo "Missing required command: $1" >&2; exit 1; }
}

while [ $# -gt 0 ]; do
    case "$1" in
        --out-dir)
            [ $# -ge 2 ] || usage
            OUT_DIR="$2"
            shift 2
            ;;
        -h|--help)
            usage
            ;;
        *)
            DOCS+=("$1")
            shift
            ;;
    esac
done

require_cmd pandoc
require_cmd mmdc
require_cmd pdftotext
require_cmd pdftoppm
require_cmd pdfinfo

if [ ${#DOCS[@]} -eq 0 ]; then
    DOCS+=("$ROOT_DIR/fixtures/layout-qa.md")
    MASTER_PLAN="$ROOT_DIR/../GAutomations/Spice-Devis-Automation-Master-Plan.md"
    if [ -f "$MASTER_PLAN" ]; then
        DOCS+=("$MASTER_PLAN")
    fi
fi

mkdir -p "$OUT_DIR" "$OUT_DIR/png"
SUMMARY_TSV="$OUT_DIR/summary.tsv"
printf "fixture\tpdf\tpages\tnear_blank_pages\n" > "$SUMMARY_TSV"

status=0

for doc in "${DOCS[@]}"; do
    [ -f "$doc" ] || { echo "Fixture not found: $doc" >&2; exit 1; }

    name="$(basename "${doc%.*}")"
    pdf="$OUT_DIR/$name.pdf"
    assets="$OUT_DIR/$name-assets"
    png_prefix="$OUT_DIR/png/$name/page"
    page_tsv="$OUT_DIR/$name-page-text.tsv"

    mkdir -p "$assets" "$(dirname "$png_prefix")"
    "$ROOT_DIR/build-pdf.sh" "$doc" "$pdf" "$assets" >/dev/null

    pages="$(pdfinfo "$pdf" | awk '/^Pages:/ {print $2}')"
    [ -n "$pages" ] || { echo "Could not determine page count for $pdf" >&2; exit 1; }

    blank_pages=()
    printf "page\tnonspace_chars\n" > "$page_tsv"
    for page in $(seq 1 "$pages"); do
        chars="$(pdftotext -f "$page" -l "$page" "$pdf" - | tr -d '[:space:]' | wc -c | tr -d ' ')"
        printf "%s\t%s\n" "$page" "$chars" >> "$page_tsv"
        if [ "$chars" -lt 8 ]; then
            blank_pages+=("$page")
        fi
    done

    pdftoppm -png "$pdf" "$png_prefix" >/dev/null

    blank_summary="ok"
    if [ ${#blank_pages[@]} -gt 0 ]; then
        blank_summary="$(IFS=,; echo "${blank_pages[*]}")"
        status=1
    fi

    printf "%s\t%s\t%s\t%s\n" "$doc" "$pdf" "$pages" "$blank_summary" >> "$SUMMARY_TSV"
done

echo "Wrote QA summary: $SUMMARY_TSV"
exit "$status"
