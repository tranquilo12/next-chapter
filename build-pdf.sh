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
Usage: build-pdf.sh [--engine ENGINE] [--profile PROFILE] <input.md> [output.pdf] [asset-dir]

  input.md    Markdown source (see docs/CONVENTIONS.md for the expected format).
  output.pdf  Output path. Default: same folder + basename as input, ".pdf".
  asset-dir   Cache for rendered Mermaid diagrams.
              Default: <output-dir>/pdf-assets.

Options:
  --engine ENGINE    tectonic | xelatex | lualatex.
                     Default: auto (prefers tectonic, then xelatex).
  --profile PROFILE  compatibility | digital.  Default: compatibility.
                       compatibility  Minimal local build. TeX Gyre fonts are an
                                      accepted substitute; no font is required.
                       digital        Client build. The preferred Libertinus
                                      faces MUST be present for the chosen
                                      engine, or the build fails (no silent
                                      fallback to a different design). Requires
                                      ghostscript for clean diagram fonts.
EOF
    exit 2
}

ENGINE_OPT=""
PROFILE="compatibility"
declare -a POS=()
while [ $# -gt 0 ]; do
    case "$1" in
        --engine)  [ $# -ge 2 ] || usage; ENGINE_OPT="$2"; shift 2 ;;
        --engine=*) ENGINE_OPT="${1#*=}"; shift ;;
        --profile) [ $# -ge 2 ] || usage; PROFILE="$2"; shift 2 ;;
        --profile=*) PROFILE="${1#*=}"; shift ;;
        -h|--help) usage ;;
        --) shift; while [ $# -gt 0 ]; do POS+=("$1"); shift; done ;;
        -*) echo "Unknown option: $1" >&2; usage ;;
        *) POS+=("$1"); shift ;;
    esac
done

[ ${#POS[@]} -ge 1 ] || usage
INPUT_PATH="${POS[0]}"
[ -f "$INPUT_PATH" ] || { echo "Input not found: $INPUT_PATH" >&2; exit 1; }

DEFAULT_OUT="${INPUT_PATH%.*}.pdf"
OUTPUT_PATH="${POS[1]:-$DEFAULT_OUT}"
ASSET_DIR="${POS[2]:-$(dirname "$OUTPUT_PATH")/pdf-assets}"

case "$PROFILE" in
    compatibility|digital) ;;
    *) echo "Unknown --profile '$PROFILE' (expected: compatibility | digital)" >&2; exit 2 ;;
esac

require_cmd() {
    command -v "$1" >/dev/null 2>&1 || { echo "Missing required command: $1" >&2; exit 1; }
}
require_cmd pandoc
require_cmd mmdc   # mermaid-cli; must support --pdfFit and needs headless Chromium

# Engine selection. Explicit --engine always wins. Otherwise the default
# depends on the profile, because the two profiles want different things:
#   compatibility -> tectonic (hermetic, reproducible, self-contained bundle).
#   digital       -> xelatex/lualatex. The digital promise is that the intended
#                    Libertinus faces are actually embedded, and those live in
#                    the local texmf tree (~/Library/texmf). xelatex/lualatex
#                    find them there by filename; tectonic's sealed bundle does
#                    NOT, so it silently ships TeX Gyre. Auto-selecting tectonic
#                    for a digital build would guarantee the wrong typeface, so
#                    digital defaults to a kpathsea engine instead.
if [ -n "$ENGINE_OPT" ]; then
    case "$ENGINE_OPT" in
        tectonic|xelatex|lualatex) ;;
        *) echo "Unknown --engine '$ENGINE_OPT' (expected: tectonic | xelatex | lualatex)" >&2; exit 2 ;;
    esac
    require_cmd "$ENGINE_OPT"
    PDF_ENGINE="$ENGINE_OPT"
elif [ "$PROFILE" = "digital" ]; then
    if command -v xelatex >/dev/null 2>&1; then
        PDF_ENGINE="xelatex"
    elif command -v lualatex >/dev/null 2>&1; then
        PDF_ENGINE="lualatex"
    else
        echo "Profile 'digital' needs xelatex or lualatex to embed the local Libertinus" >&2
        echo "fonts (tectonic's sealed bundle can't see ~/Library/texmf and would ship" >&2
        echo "TeX Gyre instead). Install xelatex, or use --profile compatibility." >&2
        exit 1
    fi
elif command -v tectonic >/dev/null 2>&1; then
    PDF_ENGINE="tectonic"
elif command -v xelatex >/dev/null 2>&1; then
    PDF_ENGINE="xelatex"
else
    echo "Missing required command: tectonic or xelatex (or pass --engine)" >&2
    exit 1
fi

# --- Resolved build environment (printed so a build is never a black box) ----
tool_version() { command -v "$1" >/dev/null 2>&1 && "$1" --version 2>/dev/null | head -1 || echo "(absent)"; }
{
    echo "next-chapter build"
    echo "  profile : $PROFILE"
    echo "  engine  : $PDF_ENGINE ($(tool_version "$PDF_ENGINE"))"
    echo "  pandoc  : $(tool_version pandoc)"
    echo "  mmdc    : $(tool_version mmdc)"
    echo "  gs      : $(tool_version gs)"
} >&2

# --- Font preflight: fail early instead of falling back silently -------------
# The `digital` profile promises the Libertinus faces are actually *embedded*.
# The LaTeX header silently substitutes TeX Gyre when Libertinus is unreachable,
# so a client PDF can look "built" while shipping the wrong typeface.
#
# We do NOT test font existence by name (\IfFontExistsTF): that is a poor proxy
# and it lied here in two ways — its \typeout markers land in the engine's LaTeX
# log (which tectonic discards by default, so the grep saw nothing and passed
# vacuously), and name/filename resolution does not prove the face survives into
# the PDF (a face whose bold-italic cut is missing resolves yet hard-errors at
# use). Instead we compile a tiny probe that loads the three Libertinus roles
# exactly as the header's filename branch does, then inspect the probe PDF with
# pdffonts and assert the Libertinus faces are genuinely embedded. This tests
# the artifact, not a name lookup: tectonic fails (bundle can't reach the OTFs),
# a broken face-set fails (no PDF is produced), and only a real Libertinus embed
# passes.
font_preflight() {
    local engine="$1"
    require_cmd pdffonts   # poppler; the probe is only meaningful if we can read it
    local probe_dir="$WORK_DIR/fontprobe"
    mkdir -p "$probe_dir"
    local probe="$probe_dir/probe.tex"
    # Mirror the header's second-tier (by-filename) load for each Libertinus role
    # and force each face onto the page so it must embed. Omit Libertinus Sans
    # bold-italic — that cut does not ship, matching pdf-header.tex.
    cat > "$probe" <<'TEX'
\documentclass{article}
\usepackage{fontspec}
\newfontfamily\probeserif{libertinusserif}[Extension=.otf,UprightFont=*-regular,%
  ItalicFont=*-italic,BoldFont=*-bold,BoldItalicFont=*-bolditalic]
\newfontfamily\probesans{libertinussans}[Extension=.otf,UprightFont=*-regular,%
  ItalicFont=*-italic,BoldFont=*-bold]
\newfontfamily\probedisplay{libertinusserifdisplay}[Extension=.otf,UprightFont=*-regular]
\begin{document}
{\probeserif Serif embed check.}\par
{\probesans Sans embed check.}\par
{\probedisplay Display embed check.}\par
\end{document}
TEX
    local log="$probe_dir/probe.log"
    local pdf="$probe_dir/probe.pdf"
    case "$engine" in
        tectonic) tectonic --chatter minimal --outdir "$probe_dir" "$probe" >"$log" 2>&1 || true ;;
        *)        ( cd "$probe_dir" && "$engine" -interaction=nonstopmode probe.tex ) >"$log" 2>&1 || true ;;
    esac

    # The probe must compile AND embed all three Libertinus roles.
    local fail_reason=""
    if [ ! -f "$pdf" ]; then
        fail_reason="the probe did not compile (see below)"
    else
        local embedded role
        embedded="$(pdffonts "$pdf" 2>/dev/null | awk 'NR>2{print $1}' | sed 's/^[A-Z]*+//')"
        for role in LibertinusSerif LibertinusSans LibertinusSerifDisplay; do
            printf '%s\n' "$embedded" | grep -qi "$role" || fail_reason="${fail_reason:+$fail_reason, }$role not embedded"
        done
    fi

    if [ -n "$fail_reason" ]; then
        cat >&2 <<EOF
Font preflight FAILED for profile 'digital' with engine '$engine': $fail_reason.
  The 'digital' profile requires the Libertinus family to be genuinely embedded
  so the client PDF renders in the intended typeface rather than silently
  substituting TeX Gyre.
  Fix: build with an engine that can reach the Libertinus OTFs (xelatex or
  lualatex find them in the local texmf tree; tectonic's sealed bundle cannot),
  install the Libertinus fonts, or build with '--profile compatibility' (which
  accepts the TeX Gyre substitute).
EOF
        [ -f "$pdf" ] || { echo "  --- probe compile log (tail) ---" >&2; tail -12 "$log" >&2; }
        return 1
    fi
    echo "  fonts   : Libertinus Serif/Sans/Display embedded under '$engine'" >&2
    return 0
}

mkdir -p "$(dirname "$OUTPUT_PATH")" "$ASSET_DIR"
export NC_MERMAID_ASSET_DIR="$ASSET_DIR"
export NC_MERMAID_CONFIG="$PANDOC_DIR/mermaid-config.json"
# Toolkit root so filters can find helper scripts (e.g. scripts/flatten-pdf.sh,
# which converts diagram text to paths to keep the report's font set clean).
export NC_TOOLKIT_DIR="$TOOLKIT_DIR"

# --- Per-document title-page fields -----------------------------------------
# pandoc includes header files verbatim (no variable interpolation), so the
# LaTeX header can't read $subtitle$/$footer$ directly. We pull them out of the
# front matter here and inject them as LaTeX \renewcommand overrides. `title`
# and `date` need no help — the header reads them via titling's \thetitle /
# \thedate, which pandoc populates from the front matter.
WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

# The digital (client) profile must not silently ship the wrong typeface or a
# font-fragmented diagram set, so it enforces the preferred fonts and gs here.
if [ "$PROFILE" = "digital" ]; then
    font_preflight "$PDF_ENGINE" || exit 1
    command -v gs >/dev/null 2>&1 || {
        echo "Profile 'digital' requires ghostscript (gs) to flatten diagram fonts; install it or use --profile compatibility." >&2
        exit 1
    }
fi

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
ORGANIZATION="$(meta_var organization)"
DOCNUMBER="$(meta_var docnumber)"
CONFIDENTIAL="$(meta_var confidential)"
CONTACT="$(meta_var contact)"
PALETTE="$(meta_var palette | tr '[:upper:]' '[:lower:]' | tr -d '[:space:]')"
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
[ -n "$ORGANIZATION" ] && printf '\\renewcommand{\\ncorganization}{%s}\n' "$(latex_escape "$ORGANIZATION")" >> "$META_TEX"
[ -n "$DOCNUMBER"    ] && printf '\\renewcommand{\\ncdocnumber}{%s}\n'    "$(latex_escape "$DOCNUMBER")"    >> "$META_TEX"
[ -n "$CONFIDENTIAL" ] && printf '\\renewcommand{\\ncconfidential}{%s}\n' "$(latex_escape "$CONFIDENTIAL")" >> "$META_TEX"
[ -n "$CONTACT"      ] && printf '\\renewcommand{\\nccontact}{%s}\n'      "$(latex_escape "$CONTACT")"      >> "$META_TEX"
[ -n "$PALETTE"      ] && printf '\\renewcommand{\\ncpalette}{%s}\n'      "$(latex_escape "$PALETTE")"      >> "$META_TEX"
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
