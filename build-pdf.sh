#!/usr/bin/env bash
#
# next-chapter — render a Markdown document to a Next Chapter-styled PDF.
#
#   ./build-pdf.sh <input.md> [output.pdf] [asset-dir]
#
# The design system lives in ./pandoc (LaTeX header + Lua filters + Mermaid
# theme) and is document-agnostic: title, subtitle, date and footer all come
# from the document's own YAML front matter. See docs/CONVENTIONS.md for the
# markdown conventions and templates/starter.md for a skeleton to copy.
#
set -euo pipefail

TOOLKIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PANDOC_DIR="$TOOLKIT_DIR/pandoc"

usage() {
    cat >&2 <<EOF
Usage: build-pdf.sh <input.md> [output.pdf] [asset-dir]

  input.md    Markdown source (see docs/CONVENTIONS.md for the expected format).
  output.pdf  Output path. Default: same folder + basename as input, ".pdf".
  asset-dir   Cache for rendered Mermaid diagrams.
              Default: <output-dir>/pdf-assets.
EOF
    exit 2
}

[ $# -ge 1 ] || usage
INPUT_PATH="$1"
[ -f "$INPUT_PATH" ] || { echo "Input not found: $INPUT_PATH" >&2; exit 1; }

DEFAULT_OUT="${INPUT_PATH%.*}.pdf"
OUTPUT_PATH="${2:-$DEFAULT_OUT}"
ASSET_DIR="${3:-$(dirname "$OUTPUT_PATH")/pdf-assets}"

require_cmd() {
    command -v "$1" >/dev/null 2>&1 || { echo "Missing required command: $1" >&2; exit 1; }
}
require_cmd pandoc
require_cmd mmdc   # mermaid-cli; must support --pdfFit and needs headless Chromium

if command -v tectonic >/dev/null 2>&1; then
    PDF_ENGINE="tectonic"
elif command -v xelatex >/dev/null 2>&1; then
    PDF_ENGINE="xelatex"
else
    echo "Missing required command: tectonic or xelatex" >&2
    exit 1
fi

mkdir -p "$(dirname "$OUTPUT_PATH")" "$ASSET_DIR"
export NC_MERMAID_ASSET_DIR="$ASSET_DIR"
export NC_MERMAID_CONFIG="$PANDOC_DIR/mermaid-config.json"

# --- Per-document title-page fields -----------------------------------------
# pandoc includes header files verbatim (no variable interpolation), so the
# LaTeX header can't read $subtitle$/$footer$ directly. We pull them out of the
# front matter here and inject them as LaTeX \renewcommand overrides. `title`
# and `date` need no help — the header reads them via titling's \thetitle /
# \thedate, which pandoc populates from the front matter.
WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

# Read a single front-matter scalar via a tiny pandoc template (portable across
# pandoc versions; the template file needs a real extension so pandoc doesn't
# append the writer's default one).
meta_var() {
    local name="$1" tpl="$WORK_DIR/var.txt"
    printf '$%s$' "$name" > "$tpl"
    pandoc "$INPUT_PATH" -t plain --template "$tpl" 2>/dev/null || true
}

# Escape the LaTeX specials that plausibly appear in a title/subtitle/footer.
# (Backslashes and braces are treated as literal text — keep these fields plain.)
latex_escape() {
    printf '%s' "$1" | sed \
        -e 's/&/\\&/g'  -e 's/%/\\%/g'  -e 's/#/\\#/g' \
        -e 's/\$/\\$/g' -e 's/_/\\_/g'  -e 's/{/\\{/g' -e 's/}/\\}/g'
}

SUBTITLE="$(meta_var subtitle)"
AUTHOR="$(meta_var author)"
EYEBROW="$(meta_var eyebrow)"
FOOTER="$(meta_var footer)"
CONTENTSINTRO="$(meta_var contentsintro)"
CONTENTS="$(meta_var contents | tr '[:upper:]' '[:lower:]' | tr -d '[:space:]')"
# Footer defaults to the title. We inject it as a literal rather than lean on
# the header's \thetitle fallback, because the titling package clears \thetitle
# after the title page (so it would be blank in the running footer otherwise).
[ -n "$FOOTER" ] || FOOTER="$(meta_var title)"

META_TEX="$WORK_DIR/frontmatter.tex"
: > "$META_TEX"
[ -n "$SUBTITLE" ] && printf '\\renewcommand{\\ncsubtitle}{%s}\n' "$(latex_escape "$SUBTITLE")" >> "$META_TEX"
[ -n "$AUTHOR"   ] && printf '\\renewcommand{\\ncauthor}{%s}\n'   "$(latex_escape "$AUTHOR")"   >> "$META_TEX"
[ -n "$EYEBROW"  ] && printf '\\renewcommand{\\nceyebrow}{%s}\n'  "$(latex_escape "$EYEBROW")"  >> "$META_TEX"
[ -n "$FOOTER"   ] && printf '\\renewcommand{\\ncfooter}{%s}\n'   "$(latex_escape "$FOOTER")"   >> "$META_TEX"
[ -n "$CONTENTSINTRO" ] && printf '\\renewcommand{\\nccontentsintro}{%s}\n' "$(latex_escape "$CONTENTSINTRO")" >> "$META_TEX"
case "$CONTENTS" in
    false|no|0|off) printf '\\ncshowcontentsfalse\n' >> "$META_TEX" ;;
esac

# --- Render -----------------------------------------------------------------
# Flag notes:
#   --shift-heading-level-by=-1  "## N. Title" becomes a top-level \section
#                                (the H1/title lives on the title page).
#   --number-sections + secnumdepth=1  number sections only; the manual "N."
#                                prefixes are stripped by story-style.lua.
#   No --toc: the title page + optional styled contents come from pdf-header.tex.
#   -tex_math_dollars: treat $ as a literal dollar sign, not math. Business
#                      docs use $ for currency far more than for math, and the
#                      default would mis-parse amounts like "$20 ... $200" as math.
#   Two --include-in-header: the design system, then the per-document overrides.
pandoc "$INPUT_PATH" \
    --from markdown+pipe_tables+grid_tables+fenced_divs+table_captions-tex_math_dollars \
    --to pdf \
    --standalone \
    --number-sections \
    --shift-heading-level-by=-1 \
    --pdf-engine="$PDF_ENGINE" \
    --variable secnumdepth=1 \
    --variable colorlinks=true \
    --lua-filter "$PANDOC_DIR/story-style.lua" \
    --lua-filter "$PANDOC_DIR/mermaid-to-pdf.lua" \
    --lua-filter "$PANDOC_DIR/latex-table-layout.lua" \
    --include-in-header "$PANDOC_DIR/pdf-header.tex" \
    --include-in-header "$META_TEX" \
    --output "$OUTPUT_PATH"

echo "Generated PDF: $OUTPUT_PATH"
