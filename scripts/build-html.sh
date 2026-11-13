#!/usr/bin/env bash
#
# nc-html — render a Next Chapter Markdown document to a self-contained HTML preview.
#
#   ./scripts/build-html.sh [--check] [--palette NAME] <input.md> [output.html] [asset-dir]
#
# The HTML preview is a supported SECONDARY artifact (the PDF is primary). It is
# produced by a second pandoc invocation through the SAME defaults file and the
# same semantic filters as the PDF build, so it carries the same content:
#   * the mermaid/figure filter's HTML branch renders each diagram to an <img>
#     (mermaid to SVG; a .pdf asset is swapped to its .svg sibling),
#   * the story-style and table filters no-op under HTML (FORMAT-guarded), so
#     .aside spans, .story-sequence / .gate divs and native tables survive to
#     the writer and are styled by pandoc/preview-<palette>.css.
# --embed-resources inlines the CSS and the SVGs, so the output is one file.
#
# --check parses the source and the rendered HTML and asserts every source
# heading and figure/table caption is present in the HTML (the Phase-1 gate
# "HTML contains all source content"). It exits non-zero if content is missing.
#
set -uo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEFAULTS_FILE="$ROOT_DIR/defaults/next-chapter.yaml"

CHECK=0
PALETTE_OPT="${NC_PALETTE:-}"
declare -a POS=()
while [ $# -gt 0 ]; do
    case "$1" in
        --check) CHECK=1; shift ;;
        --palette) [ $# -ge 2 ] || exit 2; PALETTE_OPT="$2"; shift 2 ;;
        --palette=*) PALETTE_OPT="${1#*=}"; shift ;;
        -h|--help)
            echo "Usage: build-html.sh [--check] [--palette NAME] <input.md> [output.html] [asset-dir]" >&2
            exit 2 ;;
        --) shift; while [ $# -gt 0 ]; do POS+=("$1"); shift; done ;;
        -*) echo "Unknown option: $1" >&2; exit 2 ;;
        *) POS+=("$1"); shift ;;
    esac
done

[ ${#POS[@]} -ge 1 ] || { echo "Usage: build-html.sh [--check] <input.md> [output.html] [asset-dir]" >&2; exit 2; }
case "$PALETTE_OPT" in
    ''|default|nc-default|conservative) ;;
    *) echo "Unknown palette: $PALETTE_OPT" >&2; exit 2 ;;
esac
export NC_PALETTE="$PALETTE_OPT"
INPUT_PATH="${POS[0]}"
[ -f "$INPUT_PATH" ] || { echo "Input not found: $INPUT_PATH" >&2; exit 1; }
OUTPUT_PATH="${POS[1]:-${INPUT_PATH%.*}.html}"
ASSET_DIR="${POS[2]:-$(dirname "$OUTPUT_PATH")/html-assets}"

command -v pandoc >/dev/null 2>&1 || { echo "Missing required command: pandoc" >&2; exit 1; }

# The front-matter palette is normalised as metadata.lua does. The default and
# nc-default names select the same generated files.
front_matter_palette() {
    local template name
    template="$(mktemp)"
    printf '%s\n' '$palette$' > "$template"
    name="$(pandoc "$1" --from markdown --to plain --template "$template" 2>/dev/null \
        | tr -d '[:space:]' | tr '[:upper:]' '[:lower:]')" || name=""
    rm -f "$template"
    case "$name" in
        ''|default|nc-default) name="default" ;;
        conservative) ;;
        *) echo "Unknown palette: $name" >&2; return 2 ;;
    esac
    printf '%s\n' "$name"
}

mkdir -p "$(dirname "$OUTPUT_PATH")" "$ASSET_DIR"
export NC_SOURCE_DIR="$(cd "$(dirname "$INPUT_PATH")" && pwd -P)"
export NC_MERMAID_ASSET_DIR="$ASSET_DIR"
if [ -n "$PALETTE_OPT" ]; then
    PALETTE="$PALETTE_OPT"
    [ "$PALETTE" != nc-default ] || PALETTE=default
else
    PALETTE="$(front_matter_palette "$INPUT_PATH" "$ROOT_DIR/pandoc")" || exit 2
fi
CSS_FILE="$ROOT_DIR/pandoc/preview-$PALETTE.css"
export NC_MERMAID_CONFIG="$ROOT_DIR/pandoc/mermaid-config-$PALETTE.json"
export NC_TOOLKIT_DIR="$ROOT_DIR"

# A small banner makes clear this is a preview, not the deliverable PDF.
BANNER='<div class="nc-preview-banner">Next Chapter HTML preview — the PDF is the primary deliverable.</div>'

pandoc "$INPUT_PATH" \
    --defaults "$DEFAULTS_FILE" \
    --to html5 \
    --standalone \
    --embed-resources \
    --metadata document-css=false \
    --css "$CSS_FILE" \
    --shift-heading-level-by=0 \
    --include-before-body <(printf '%s' "$BANNER") \
    --output "$OUTPUT_PATH" || { echo "HTML build failed for $INPUT_PATH" >&2; exit 1; }

echo "Generated HTML preview: $OUTPUT_PATH" >&2

# --- Content-presence check --------------------------------------------------
if [ "$CHECK" -eq 1 ]; then
    # Extract every source heading + figure/table caption as plain text, and the
    # rendered HTML as plain text, then assert each source item appears. This is
    # the Phase-1 gate: the preview may style more simply, but content must not
    # disappear.
    tmp_items="$(mktemp)"; tmp_html="$(mktemp)"
    trap 'rm -f "$tmp_items" "$tmp_html"' EXIT

    # Source headings + captions, one normalised line each (via a tiny filter).
    pandoc "$INPUT_PATH" --defaults "$DEFAULTS_FILE" --to native --shift-heading-level-by=0 \
        --lua-filter "$ROOT_DIR/pandoc/nc-extract-text.lua" --output /dev/null 2>"$tmp_items" || { cat "$tmp_items" >&2; exit 1; }

    # Rendered HTML as normalised visible text. We strip tags ourselves rather
    # than round-trip through `pandoc -f html -t plain`, because that writer
    # drops <figcaption> content (so figure captions would look "missing"). We
    # first remove data: URIs and <style>/<script> blocks so their contents
    # never masquerade as body text, then strip the remaining tags and decode
    # the handful of entities that appear in headings/captions.
    # Compare on an alphanumeric-only, lowercased basis so pandoc's smart
    # typography (-- -> en-dash, straight -> curly quotes), inline-code
    # formatting, and entity encoding never cause a false "missing" — only real
    # dropped content should fail the check.
    norm() { tr '[:upper:]' '[:lower:]' | tr -cd '[:alnum:]'; }

    sed -E \
        -e 's/(src|href)="data:[^"]*"//g' \
        -e 's#<style[^>]*>.*</style>##g' \
        -e 's#<script[^>]*>.*</script>##g' \
        "$OUTPUT_PATH" \
        | tr '\n' ' ' \
        | sed -E 's/<[^>]+>/ /g' \
        | python3 -c 'import html, sys; sys.stdout.write(html.unescape(sys.stdin.read()))' \
        | norm > "$tmp_html"

    missing=0
    while IFS= read -r item; do
        [ -n "$item" ] || continue
        item_norm="$(printf '%s' "$item" | norm)"
        [ -n "$item_norm" ] || continue
        if ! grep -qF -- "$item_norm" "$tmp_html"; then
            echo "  MISSING from HTML: $item" >&2
            missing=$((missing + 1))
        fi
    done < "$tmp_items"

    if [ "$missing" -gt 0 ]; then
        echo "nc-html --check: $missing source item(s) missing from the HTML preview." >&2
        exit 1
    fi
    echo "nc-html --check: all source headings and captions present in the HTML." >&2
fi
