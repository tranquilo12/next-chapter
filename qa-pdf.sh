#!/usr/bin/env bash
#
# Build one or more Markdown fixtures through next-chapter and gate the result:
#   - overfull \hbox above a small tolerance (layout bleeds past the margin),
#   - unapproved / non-embedded / Type 3 / non-Unicode-map fonts (font-set regressions),
#   - PDF version / page-size sanity,
#   - near-blank pages,
#   - page flow against the source (scripts/check_pdf_flow.py),
# then render page PNGs for visual review. Any gate failure exits non-zero.
# The color check (scripts/check_colors.py) runs in report-only mode and does not
# change the exit status: tests 1 to 4 (tokens and sources) on the fixture run,
# test 5 (link cue) only on each document that the caller gives.
#
# Usage:
#   ./qa-pdf.sh [--out-dir DIR] [--profile P] [--engine E] [--overfull-tol PT] [doc.md ...]
#
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$ROOT_DIR/scripts/lib.sh" || exit 1   # require_cmd
OUT_DIR="$ROOT_DIR/build/qa"
FONT_ALLOWLIST="$ROOT_DIR/fixtures/qa-font-allowlist.txt"
OVERFULL_TOL="2.0"          # pt; overfull boxes wider than this fail the gate
declare -a DOCS=()
declare -a BUILD_OPTS=()    # forwarded to build-pdf.sh (e.g. --profile print)
declare -a PAPERS=("")      # paper sizes to build each fixture at; "" = front matter

usage() {
    cat >&2 <<EOF
Usage: qa-pdf.sh [--out-dir DIR] [--profile P] [--engine E] [--overfull-tol PT] [doc.md ...]

Options:
  --out-dir DIR       Where to write PDFs, PNGs and the QA summary.
  --profile P         Forwarded to build-pdf.sh
                      (compatibility | digital | print | accessible). The
                      accessible profile additionally runs the veraPDF PDF/UA-2
                      gate (requires veraPDF on PATH; skipped with a note if absent).
  --engine E          Forwarded to build-pdf.sh (tectonic | xelatex | lualatex).
  --paper P           a4 | letter | both. Build each fixture at this paper size,
                      overriding front matter. 'both' runs the A4xLetter matrix
                      (paper-suffixed outputs). Default: unset (front matter wins).
  --overfull-tol PT   Overfull \\hbox tolerance in points (default: $OVERFULL_TOL).

If no docs are provided, the script builds:
  - next-chapter/fixtures/layout-qa.md
  - ../GAutomations/Spice-Devis-Automation-Master-Plan.md (if present)

Color check (report-only; it does not change the exit status):
  - no docs: tests 1 to 4 on tokens/colors.json -> DIR/color-check.json
  - with docs: test 5 (link cue) on each PDF -> DIR/<name>-colors.json
EOF
    exit 2
}

while [ $# -gt 0 ]; do
    case "$1" in
        --out-dir)
            [ $# -ge 2 ] || usage
            OUT_DIR="$2"
            shift 2
            ;;
        --profile)
            [ $# -ge 2 ] || usage
            BUILD_OPTS+=(--profile "$2")
            shift 2
            ;;
        --engine)
            [ $# -ge 2 ] || usage
            BUILD_OPTS+=(--engine "$2")
            shift 2
            ;;
        --paper)
            [ $# -ge 2 ] || usage
            case "$2" in
                a4|letter) PAPERS=("$2") ;;
                both) PAPERS=("letter" "a4") ;;
                *) echo "Unknown --paper '$2' (expected: a4 | letter | both)" >&2; usage ;;
            esac
            shift 2
            ;;
        --overfull-tol)
            [ $# -ge 2 ] || usage
            OVERFULL_TOL="$2"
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
require_cmd pdffonts

# Both PDF headers must define every LaTeX name that a filter writes. A missing
# name stops each build that uses the feature, in one profile only.
QA_PYTHON="$ROOT_DIR/.venv/bin/python"
[ -x "$QA_PYTHON" ] || QA_PYTHON="python3"
"$QA_PYTHON" "$ROOT_DIR/scripts/check_header_macros.py" >&2 || {
    echo "QA stopped: a PDF header does not define a name that a filter writes." >&2
    exit 1
}

# --- Gate helpers ------------------------------------------------------------
# Each prints a short status token (used in the summary) and returns non-zero on
# violation. They read from the build log / PDF produced for one document.

# Overfull \hbox gate. tectonic and xelatex both emit
#   "Overfull \hbox (123.45pt too wide) in ..." on stderr; we keep the build log
# and fail on any box wider than OVERFULL_TOL. Underfull boxes are ignored (they
# never bleed past the margin — they are loose spacing, not overflow).
overfull_gate() {
    local log="$1" tol="$2"
    # Extract the pt magnitude of every overfull hbox, keep those over tolerance.
    local worst
    worst="$(grep -oE 'Overfull \\hbox \(([0-9]+\.?[0-9]*)pt' "$log" 2>/dev/null \
        | grep -oE '[0-9]+\.?[0-9]*' \
        | awk -v tol="$tol" '$1 > tol {print}' \
        | sort -gr | head -1)"
    if [ -n "$worst" ]; then
        echo "FAIL:${worst}pt>${tol}pt"
        return 1
    fi
    echo "ok"
    return 0
}

# Page flow gate. Compare the source with the visible pages: table rows and their
# order, column labels on each data page, headings with their first body lines,
# link destinations, and text outside the body area. A text search cannot see
# these faults, because a row below the paper still extracts as text.
flow_gate() {
    local doc="$1" pdf="$2" report="$3" python="$ROOT_DIR/.venv/bin/python"
    [ -x "$python" ] || python="python3"
    if "$python" "$ROOT_DIR/scripts/check_pdf_flow.py" "$doc" "$pdf" --json "$report" \
        >"$report.txt" 2>&1; then
        echo "ok"
        return 0
    fi
    echo "FAIL:see $(basename "$report").txt"
    return 1
}

# Font gate.
# Every embedded face must:
#   (a) be embedded,
#   (b) not be Type 3,
#   (c) include a Unicode map,
#   (d) match a family in the reviewed allowlist.
# Catches Arial/Type 3 regressions and unapproved or unmapped faces.
font_gate() {
    local pdf="$1" allowlist="$2"
    local report
    report="$(pdffonts "$pdf" 2>/dev/null)"

    # Type 3 faces (cairo empty-glyph clutter) are never acceptable in output.
    # pdffonts prints the type as "Type 3" (two tokens) in the column after $1.
    local type3
    type3="$(printf '%s\n' "$report" | awk 'NR>2 && $2=="Type" && $3=="3"{c++} END{print c+0}')"
    if [ "$type3" -gt 0 ]; then
        echo "FAIL:${type3}xType3"
        return 1
    fi

    # Build the approved-substring list (strip comments/blank lines).
    local -a allow=()
    if [ -f "$allowlist" ]; then
        while IFS= read -r line; do
            line="${line%%#*}"; line="$(printf '%s' "$line" | tr -d '[:space:]')"
            [ -n "$line" ] && allow+=("$line")
        done < "$allowlist"
    fi

    # Walk each embedded font and extract:
    # - name
    # - emb (first yes/no token)
    # - uni (third yes/no token)
    # pdffonts columns are name, type, encoding, emb, sub, uni, object, ID — but
    # "type" can span tokens ("CID Type 0C", "Type 3", "TrueType"), so we detect
    # emb/uni positions by yes/no tokens instead of fixed columns.
    local bad=""
    while read -r fname femb funi; do
        [ -n "$fname" ] || continue
        local base="${fname#*+}"                 # strip "ABCDEF+" subset tag
        if [ "$femb" != "yes" ]; then
            bad="${bad:+$bad, }${base}(not-embedded)"; continue
        fi
        if [ "$funi" != "yes" ]; then
            bad="${bad:+$bad, }${base}(no-unicode-map)"; continue
        fi
        local ok=0 a
        for a in "${allow[@]}"; do
            case "${base,,}" in *"${a,,}"*) ok=1; break;; esac
        done
        [ "$ok" -eq 1 ] || bad="${bad:+$bad, }${base}(unapproved)"
    done < <(printf '%s\n' "$report" | awk 'NR>2 {
    n=split($0, f, /[[:space:]]+/)
    if (n < 2 || f[1] == "") next
    name=f[1]
    yesno=0
    emb=""; uni=""
    for (i=2; i<=n; i++) {
        if (f[i] == "yes" || f[i] == "no") {
            yesno++
            if (yesno == 1) emb = f[i]
            else if (yesno == 3) { uni = f[i]; break }
        }
    }
    if (emb != "") {
        if (uni == "") uni = "no"
        print name " " emb " " uni
    }
    }')

    if [ -n "$bad" ]; then
        echo "FAIL:${bad}"
        return 1
    fi
    echo "ok"
    return 0
}

# veraPDF tagged-PDF gate (accessible profile only). Validates the file against
# the declared PDF/UA-2 (ua2) machine-verifiable rule set. A "Tagged: yes" line is
# NOT conformance — this is the real gate. Returns non-zero on any veraPDF failure
# so a tagging regression fails CI. Prints a short token for the summary column.
verapdf_gate() {
    local pdf="$1"
    if ! which verapdf >/dev/null 2>&1; then
        echo "SKIP:verapdf-absent"
        return 0   # not installed: skip rather than fail (provisioning, not a regression)
    fi
    local report
    report="$(verapdf -f ua2 --format text "$pdf" 2>/dev/null)"
    case "$report" in
        PASS*) echo "ok"; return 0 ;;
        FAIL*) echo "FAIL:ua2"; return 1 ;;
        *)     echo "FAIL:verapdf-error"; return 1 ;;
    esac
}

# Is the requested build profile the accessible (tagged) one? The veraPDF gate
# only applies there; other profiles are intentionally untagged.
is_accessible_profile() {
    local i
    for ((i = 0; i < ${#BUILD_OPTS[@]}; i++)); do
        if [ "${BUILD_OPTS[$i]}" = "--profile" ] \
            && [ "${BUILD_OPTS[$((i+1))]:-}" = "accessible" ]; then
            return 0
        fi
    done
    return 1
}

# The caller's documents get the link cue test only; the fixture run gets tests 1 to 4.
AUTHOR_DOCS=${#DOCS[@]}

if [ ${#DOCS[@]} -eq 0 ]; then
    DOCS+=("$ROOT_DIR/fixtures/layout-qa.md")
    DOCS+=("$ROOT_DIR/fixtures/table-matrix.md")
    DOCS+=("$ROOT_DIR/fixtures/margin-density.md")
    DOCS+=("$ROOT_DIR/fixtures/table-continuation.md")
    DOCS+=("$ROOT_DIR/fixtures/table-tall-row.md")
    DOCS+=("$ROOT_DIR/fixtures/heading-flow.md")
    DOCS+=("$ROOT_DIR/fixtures/figure-lead.md")
    DOCS+=("$ROOT_DIR/fixtures/story-long.md")
    MASTER_PLAN="$ROOT_DIR/../GAutomations/Spice-Devis-Automation-Master-Plan.md"
    if [ -f "$MASTER_PLAN" ]; then
        DOCS+=("$MASTER_PLAN")
    fi
fi

mkdir -p "$OUT_DIR" "$OUT_DIR/png"
SUMMARY_TSV="$OUT_DIR/summary.tsv"
printf "fixture\tpdf\tpages\tpage_size\tpdf_version\toverfull\tfonts\tverapdf\tnear_blank_pages\tflow\n" > "$SUMMARY_TSV"

status=0

# Color check, tests 1 to 4 (report-only: the result does not change the status).
if [ "$AUTHOR_DOCS" -eq 0 ]; then
    if ! "$QA_PYTHON" "$ROOT_DIR/scripts/check_colors.py" --json "$OUT_DIR/color-check.json"; then
        echo "NOTE: the color check (tests 1 to 4) did not run." >&2
    fi
fi

for doc in "${DOCS[@]}"; do
    [ -f "$doc" ] || { echo "Fixture not found: $doc" >&2; exit 1; }

    base="$(basename "${doc%.*}")"

    # Build each fixture once per requested paper size. With no --paper, PAPERS
    # holds a single "" entry (front matter decides) and behaviour is unchanged.
    for paper in "${PAPERS[@]}"; do
        declare -a paper_opts=()
        if [ -n "$paper" ]; then
            name="$base-$paper"          # suffix so A4/Letter outputs don't collide
            paper_opts=(--paper "$paper")
        else
            name="$base"
            paper_opts=()
        fi

        pdf="$OUT_DIR/$name.pdf"
        assets="$OUT_DIR/$name-assets"
        png_prefix="$OUT_DIR/png/$name/page"
        page_tsv="$OUT_DIR/$name-page-text.tsv"
        build_log="$OUT_DIR/$name-build.log"

        mkdir -p "$assets" "$(dirname "$png_prefix")"
        # Keep the engine's stderr: the overfull gate reads the \hbox warnings from
        # it. A build failure here is itself a QA failure — report it and move on.
        if ! "$ROOT_DIR/build-pdf.sh" "${BUILD_OPTS[@]}" "${paper_opts[@]}" "$doc" "$pdf" "$assets" >"$build_log" 2>&1; then
            echo "BUILD FAILED for $doc${paper:+ ($paper)} (see $build_log)" >&2
            tail -8 "$build_log" >&2
            printf "%s\t%s\tBUILD_FAILED\t-\t-\t-\t-\t-\t-\t-\n" "$doc" "$pdf" >> "$SUMMARY_TSV"
            status=1
            continue
        fi

        # The art check compares the same source, engine, and paper without art.
        # Tectonic writes the Part-plate removal list for the next build.
        look="${NC_PALETTE:-$(front_matter_palette "$doc")}"
        if [ "$look" = "ledger-leaf" ]; then
            removal_file="$doc.art-removals.json"
            if [ -f "$removal_file" ]; then
                "$QA_PYTHON" -c 'import json,sys; d=json.load(open(sys.argv[1])); [print("Art removal: {} {}: {}".format(x["kind"], x["id"], x["rule"])) for x in d["removals"]]' "$removal_file"
            fi
            fill_file="$doc.art-fill.json"
            if [ -f "$fill_file" ]; then
                "$QA_PYTHON" "$ROOT_DIR/scripts/check_art.py" --print-fill "$fill_file"
            fi
            art_template="$(mktemp)"
            printf '%s\n' '$art$' > "$art_template"
            art_key="${NC_ART:-$(pandoc "$doc" --from markdown --to plain --template "$art_template" | tr -d '[:space:]')}"
            rm -f "$art_template"
            if [ "$art_key" = "full" ]; then
                plain_pdf="$OUT_DIR/$name-art-none.pdf"
                if NC_ART=none "$ROOT_DIR/build-pdf.sh" "${BUILD_OPTS[@]}" "${paper_opts[@]}" "$doc" "$plain_pdf" "$assets" >"$OUT_DIR/$name-art-none.log" 2>&1; then
                    # Each engine reads the source and its fill record. Only Tectonic writes them.
                    art_args=()
                    art_engine="$(sed -n 's/^  engine  : \([a-z]*\).*/\1/p' "$build_log" | head -1)"
                    case "$art_engine" in
                        tectonic|xelatex|lualatex) art_args=(--source "$doc" --engine "$art_engine") ;;
                    esac
                    if ! "$QA_PYTHON" "$ROOT_DIR/scripts/check_art.py" "$pdf" "$plain_pdf" "${art_args[@]}"; then
                        echo "Art check failed for $doc; review the removal list and rebuild." >&2
                        doc_path="$(cd "$(dirname "$doc")" && pwd -P)/$(basename "$doc")"
                        case "$doc_path" in
                            "$ROOT_DIR"/fixtures/*) status=1 ;;
                            *) echo "The art check is report-only for this document." >&2 ;;
                        esac
                    fi
                else
                    echo "Art-free build failed for $doc." >&2
                    status=1
                fi
            fi
        fi

        pages="$(pdfinfo "$pdf" | awk '/^Pages:/ {print $2}')"
        [ -n "$pages" ] || { echo "Could not determine page count for $pdf" >&2; exit 1; }
        page_size="$(pdfinfo "$pdf" 2>/dev/null | awk -F': +' '/^Page size:/ {print $2}')"
        pdf_version="$(pdfinfo "$pdf" 2>/dev/null | awk -F': +' '/^PDF version:/ {print $2}')"

        # --- Gate: overfull boxes ---
        overfull_status="$(overfull_gate "$build_log" "$OVERFULL_TOL")" || status=1

        # --- Gate: fonts (embedded, no Type 3, allowlisted) ---
        font_status="$(font_gate "$pdf" "$FONT_ALLOWLIST")" || status=1

        # --- Gate: veraPDF PDF/UA-2 (accessible profile only) ---
        # Other profiles are intentionally untagged, so the tagged-PDF gate only
        # runs for the accessible profile; elsewhere it records "n/a".
        if is_accessible_profile; then
            verapdf_status="$(verapdf_gate "$pdf")" || status=1
        else
            verapdf_status="n/a"
        fi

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

        # --- Gate: page flow (rows, labels, headings, links, body area) ---
        flow_status="$(flow_gate "$doc" "$pdf" "$OUT_DIR/$name-flow.json")" || status=1

        # Color check, test 5 (link cue) on the caller's documents. Report-only.
        if [ "$AUTHOR_DOCS" -gt 0 ]; then
            if ! "$QA_PYTHON" "$ROOT_DIR/scripts/check_colors.py" --pdf "$pdf" \
                --json "$OUT_DIR/$name-colors.json"; then
                echo "NOTE: the color check (link cue) did not run on $pdf." >&2
            fi
        fi

        printf "%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n" \
            "$doc" "$pdf" "$pages" "$page_size" "$pdf_version" \
            "$overfull_status" "$font_status" "$verapdf_status" "$blank_summary" "$flow_status" >> "$SUMMARY_TSV"
    done
done

echo "Wrote QA summary: $SUMMARY_TSV"
column -t -s $'\t' "$SUMMARY_TSV" 2>/dev/null || cat "$SUMMARY_TSV"
if [ "$status" -ne 0 ]; then
    echo "QA gates FAILED — see the 'overfull' / 'fonts' / 'verapdf' / 'near_blank_pages' / 'flow' columns above." >&2
fi
exit "$status"
