#!/usr/bin/env bash
# shellcheck shell=bash
#
# next-chapter — shell functions that more than one toolkit script uses.
#
# Source this file. Do not run it. Each script finds it from its own location,
# so a call from any working folder works:
#
#   source "$TOOLKIT_DIR/scripts/lib.sh" || exit 1
#
# The file only defines functions. It sets no shell option and no variable, so
# each caller keeps its own `set` flags (build-pdf.sh and qa-pdf.sh use -e;
# build-html.sh and nc-lint.sh do not). The lists of profiles, papers and
# palettes, and the export block, stay in the scripts.

# require_cmd NAME
# Stop the calling shell with exit 1 when NAME is not on PATH.
require_cmd() {
    command -v "$1" >/dev/null 2>&1 || { echo "Missing required command: $1" >&2; exit 1; }
}

# front_matter_palette FILE
# Print the palette that the front matter of FILE selects: "default",
# "conservative" or "ledger-leaf". The front-matter palette is normalised as
# metadata.lua does. The default and nc-default names select the same generated
# files. ledger-leaf has its own generated files (Mermaid config and preview
# style sheet). An unknown name prints "Unknown palette: NAME" to stderr and
# returns 2.
front_matter_palette() {
    local template name
    template="$(mktemp)"
    printf '%s\n' '$palette$' > "$template"
    name="$(pandoc "$1" --from markdown --to plain --template "$template" 2>/dev/null \
        | tr -d '[:space:]' | tr '[:upper:]' '[:lower:]')" || name=""
    rm -f "$template"
    case "$name" in
        ''|default|nc-default) name="default" ;;
        ledger-leaf|conservative|saffron|riso) ;;
        *) echo "Unknown palette: $name" >&2; return 2 ;;
    esac
    printf '%s\n' "$name"
}
