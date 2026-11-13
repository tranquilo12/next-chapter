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
DEFAULTS_FILE="$TOOLKIT_DIR/defaults/next-chapter.yaml"

usage() {
    cat >&2 <<EOF
Usage: build-pdf.sh [--engine ENGINE] [--profile PROFILE] [--palette NAME] <input.md> [output.pdf] [asset-dir]

  input.md    Markdown source (see docs/CONVENTIONS.md for the expected format).
  output.pdf  Output path. Default: same folder + basename as input, ".pdf".
  asset-dir   Cache for rendered Mermaid diagrams.
              Default: <output-dir>/pdf-assets.

Options:
  --engine ENGINE    tectonic | xelatex | lualatex.
                     Default: auto (prefers tectonic, then xelatex).
  --palette NAME     nc-default | default | conservative. Overrides NC_PALETTE
                     and the palette in the document front matter.
  --paper PAPER      a4 | letter.  Overrides the document's front-matter
                     'paper:' key (used by QA to build one source at both
                     paper sizes). Default: unset (front matter wins; else
                     letter).
  --profile PROFILE  compatibility | digital | print | accessible.
                     Default: compatibility.
                       compatibility  Minimal local build. TeX Gyre fonts are an
                                      accepted substitute; no font is required.
                        digital        Client build. The preferred Libertinus
                                      faces MUST be present for the chosen
                                      engine, or the build fails (no silent
                                      fallback to a different design). Requires
                                      ghostscript for clean diagram fonts.
                       print          Client-ready print profile, with restrained
                                      color and black links.
                       accessible     Tagged-PDF pilot (PDF/UA-2). LuaLaTeX-only:
                                      emits \\DocumentMetadata + a structure tree
                                      via a tagging-safe preamble subset. Opt-in;
                                      not promoted to default. Validate with
                                      veraPDF.
EOF
    exit 2
}

ENGINE_OPT=""
PROFILE="compatibility"
PAPER_OPT=""
PALETTE_OPT="${NC_PALETTE:-}"
declare -a POS=()
while [ $# -gt 0 ]; do
    case "$1" in
        --engine)  [ $# -ge 2 ] || usage; ENGINE_OPT="$2"; shift 2 ;;
        --engine=*) ENGINE_OPT="${1#*=}"; shift ;;
        --profile) [ $# -ge 2 ] || usage; PROFILE="$2"; shift 2 ;;
        --profile=*) PROFILE="${1#*=}"; shift ;;
        --paper) [ $# -ge 2 ] || usage; PAPER_OPT="$2"; shift 2 ;;
        --paper=*) PAPER_OPT="${1#*=}"; shift ;;
        --palette) [ $# -ge 2 ] || usage; PALETTE_OPT="$2"; shift 2 ;;
        --palette=*) PALETTE_OPT="${1#*=}"; shift ;;
        -h|--help) usage ;;
        --) shift; while [ $# -gt 0 ]; do POS+=("$1"); shift; done ;;
        -*) echo "Unknown option: $1" >&2; usage ;;
        *) POS+=("$1"); shift ;;
    esac
done

[ ${#POS[@]} -ge 1 ] || usage
case "$PALETTE_OPT" in
    ''|default|nc-default|conservative) ;;
    *) echo "Unknown palette: $PALETTE_OPT" >&2; exit 2 ;;
esac
export NC_PALETTE="$PALETTE_OPT"
INPUT_PATH="${POS[0]}"
[ -f "$INPUT_PATH" ] || { echo "Input not found: $INPUT_PATH" >&2; exit 1; }

DEFAULT_OUT="${INPUT_PATH%.*}.pdf"
OUTPUT_PATH="${POS[1]:-$DEFAULT_OUT}"
ASSET_DIR="${POS[2]:-$(dirname "$OUTPUT_PATH")/pdf-assets}"

case "$PROFILE" in
    compatibility|digital|print|accessible) ;;
    *) echo "Unknown --profile '$PROFILE' (expected: compatibility | digital | print | accessible)" >&2; exit 2 ;;
esac

# Optional paper override. When set, metadata.lua prefers NC_PAPER over the
# front-matter 'paper:' key, so QA can build one source at both paper sizes.
if [ -n "$PAPER_OPT" ]; then
    case "$PAPER_OPT" in
        a4|letter) ;;
        *) echo "Unknown --paper '$PAPER_OPT' (expected: a4 | letter)" >&2; exit 2 ;;
    esac
fi

require_cmd() {
    command -v "$1" >/dev/null 2>&1 || { echo "Missing required command: $1" >&2; exit 1; }
}
require_cmd pandoc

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
elif [ "$PROFILE" = "accessible" ]; then
    # The accessible profile produces a tagged PDF/UA-2 document. LaTeX's tagging
    # engine (\DocumentMetadata{tagging=on}) is only supported under LuaLaTeX, so
    # this profile REQUIRES lualatex — it must never fall through to the tectonic
    # default below (which would silently ship an untagged PDF). Hard-fail instead.
    if command -v lualatex >/dev/null 2>&1; then
        PDF_ENGINE="lualatex"
    else
        echo "Profile 'accessible' requires lualatex: LaTeX PDF tagging" >&2
        echo "(\\DocumentMetadata{tagging=on}) is LuaLaTeX-only. Install lualatex" >&2
        echo "(TeX Live), or use --profile digital for an untagged client build." >&2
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
    PALETTE="$(front_matter_palette "$INPUT_PATH" "$PANDOC_DIR")"
fi
export NC_MERMAID_CONFIG="$PANDOC_DIR/mermaid-config-$PALETTE.json"
# Toolkit root so filters can find helper scripts (e.g. scripts/flatten-pdf.sh,
# which converts diagram text to paths to keep the report's font set clean).
export NC_TOOLKIT_DIR="$TOOLKIT_DIR"
export NC_PROFILE="$PROFILE"
# Paper override (optional). metadata.lua prefers this over the front-matter
# 'paper:' key when set; empty means "front matter decides (else letter)".
export NC_PAPER="$PAPER_OPT"

# --- Per-document metadata wiring --------------------------------------------
# Metadata and title-page overrides now move through a single pandoc Lua filter
# (`metadata.lua`) that injects both `pdf-header.tex` and the per-document
# macro overrides. This keeps metadata handling in pandoc instead of shell-side
# rewriting.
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

# --- Render -----------------------------------------------------------------
# The stable reader extensions, Lua filter order, section numbering, heading
# shift, and default variables now live in defaults/next-chapter.yaml (the single
# source of truth shared by build, lint, and the HTML preview). This invocation
# adds only the dynamic, per-build pieces:
#   --to pdf / --pdf-engine        the LaTeX target and chosen engine.
#   --lua-filter                   injects header include and per-document
#                                  metadata overrides (`metadata.lua`).
#   --output                       the resolved output path.
# See defaults/next-chapter.yaml for the reader extensions and filter order, including
# why the heading shift lives there and the linter overrides it.
pandoc "$INPUT_PATH" \
    --defaults "$DEFAULTS_FILE" \
    --to pdf \
    --pdf-engine="$PDF_ENGINE" \
    --lua-filter "$PANDOC_DIR/metadata.lua" \
    --output "$OUTPUT_PATH"

echo "Generated PDF: $OUTPUT_PATH"
