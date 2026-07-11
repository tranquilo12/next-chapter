#!/usr/bin/env bash
#
# nc-lint — AST-aware linter for the Next Chapter Markdown dialect.
#
#   ./scripts/nc-lint.sh <doc.md> [doc2.md ...]
#
# It parses each document with the EXACT production reader (defaults/next-chapter.yaml)
# so it sees the same AST the PDF build sees, then walks it with
# pandoc/nc-lint.lua to reject invalid dialect. Two deliberate choices:
#
#   * `--to native` makes the three design-system filters in the defaults file
#     no-op (they are FORMAT-guarded to latex/html), so the linter inspects the
#     UN-transformed semantic AST — the .aside spans, .story-sequence divs, and
#     native figures/tables as authored.
#   * `--shift-heading-level-by=0` overrides the production shift of -1. Under
#     the shift, a stray authored "# H1" is absorbed into the document title and
#     disappears from the block list; the linter must see authored heading
#     levels as written to reject body H1s and heading-level jumps.
#
# markdownlint-cli2 (if installed) runs first as a complementary line-precise
# check for whitespace/fence/heading mechanics. Any failure of either tool makes
# the whole run exit non-zero.
#
set -uo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEFAULTS_FILE="$ROOT_DIR/defaults/next-chapter.yaml"
LINT_FILTER="$ROOT_DIR/pandoc/nc-lint.lua"
MDLINT_CONFIG="$ROOT_DIR/.markdownlint-cli2.yaml"

usage() {
    cat >&2 <<EOF
Usage: nc-lint.sh <doc.md> [doc2.md ...]

Lints one or more Next Chapter Markdown documents against the production AST.
Exits non-zero if any document has an error-level finding.
EOF
    exit 2
}

[ $# -ge 1 ] || usage
command -v pandoc >/dev/null 2>&1 || { echo "Missing required command: pandoc" >&2; exit 1; }

# NC_MERMAID_NO_RENDER keeps any accidental filter render inert; the design
# filters no-op under --to native anyway, but this is belt-and-braces.
export NC_MERMAID_NO_RENDER=1

have_mdlint=0
if command -v markdownlint-cli2 >/dev/null 2>&1; then have_mdlint=1; fi

status=0
for doc in "$@"; do
    if [ ! -f "$doc" ]; then
        echo "nc-lint: file not found: $doc" >&2
        status=1
        continue
    fi
    echo "── linting $doc ──────────────────────────────────────────" >&2

    # 1) markdownlint-cli2 (complementary, line-precise). Non-fatal-config
    #    friendly: if it is absent we simply skip it.
    if [ "$have_mdlint" -eq 1 ]; then
        if [ -f "$MDLINT_CONFIG" ]; then
            markdownlint-cli2 --config "$MDLINT_CONFIG" "$doc" >&2 || status=1
        else
            markdownlint-cli2 "$doc" >&2 || status=1
        fi
    fi

    # 2) The Next Chapter AST linter. The lint filter prints findings and calls
    #    os.exit(1) on any error-level finding, which becomes pandoc's exit code.
    pandoc "$doc" \
        --defaults "$DEFAULTS_FILE" \
        --to native \
        --shift-heading-level-by=0 \
        --lua-filter "$LINT_FILTER" \
        --output /dev/null || status=1
done

if [ "$status" -ne 0 ]; then
    echo "nc-lint: FAILED (see findings above)." >&2
else
    echo "nc-lint: all documents clean." >&2
fi
exit "$status"
