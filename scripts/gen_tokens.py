#!/usr/bin/env python3
"""Generate the color, type and layout outputs of next-chapter from tokens.

Usage (from any folder):
    python3 scripts/gen_tokens.py           # write the outputs that are out of date
    python3 scripts/gen_tokens.py --check   # write nothing; exit 1 if an output is out of date

The check mode also prints the report of the color check (scripts/check_colors.py, tests 1
to 4, report-only mode). That report does not change the exit status.

The token file is the one color source. Each role has a "$ref" to a named ink
and a "usage". An ink holds "#RRGGBB", or an object with a "hex" field. A "gray" field
in that object makes the header use the LaTeX gray model. "usage" is text, graphic or decorative.

Outputs:
  - pandoc/pdf-header.tex and pandoc/pdf-header-accessible.tex: the lines between each
    "% BEGIN GENERATED TOKENS" and "% END GENERATED TOKENS" pair. The generator changes
    nothing outside the pairs. HEADER_BLOCKS gives the content of each pair, in order.
  - pandoc/mermaid-config-<palette>.json and pandoc/preview-<palette>.css for each palette.
    build-pdf.sh and scripts/build-html.sh select them with the front-matter palette key.
  - pandoc/mermaid-config.json and pandoc/preview.css: copies of the default palette files,
    kept for callers that use the old names.
  - scripts/palette.py: the token values as Python constants. DIAGRAM holds the diagram
    connector roles and inks of the "diagram" group. READER holds the reading-aid and saffron
    plate colors of the "reader" group (the reader overhaul).

The type and layout tokens also generate macros in pandoc/header/shared.tex.
Only the standard library is used, so the system python3 can run the script.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

from colorlib import tokens

ROOT = Path(__file__).resolve().parents[1]
TOKENS = ROOT / "tokens/colors.json"
BEGIN, END = "% BEGIN GENERATED TOKENS", "% END GENERATED TOKENS"
USAGES = ("text", "graphic", "decorative")
PALETTES = ("default", "conservative", "ledger-leaf", "saffron", "riso")

# The content of each marked block, in file order: (token group path, LaTeX name prefix,
# write the token description as a comment).
HEADER_BLOCKS = {
    "pandoc/pdf-header.tex": [
        (("palettes", "default", "chrome"), "nc", True),
        (("palettes", "conservative", "chrome"), "cons", False),
        (("profiles", "print", "chrome"), "print", False),
        (("data", "lane"), "lane", False),
        (("palettes", "ledger-leaf", "chrome"), "ledger", False),
        (("palettes", "ledger-leaf", "data"), "ledgerLane", False),
        (("palettes", "ledger-leaf", "wash"), "ledgerWash", False),
        (("profiles", "print", "ledger"), "ledgerPrint", False),
        (("palettes", "saffron", "chrome"), "saffron", False),
        (("profiles", "print", "saffron"), "saffronPrint", False),
        (("palettes", "riso", "chrome"), "riso", False),
        (("profiles", "print", "riso"), "risoPrint", False),
    ],
    "pandoc/pdf-header-accessible.tex": [
        (("palettes", "default", "chrome"), "nc", False),
        (("palettes", "conservative", "chrome"), "cons", False),
        (("profiles", "print", "chrome"), "print", False),
        (("data", "lane"), "lane", False),
        (("palettes", "ledger-leaf", "chrome"), "ledger", False),
        (("palettes", "ledger-leaf", "data"), "ledgerLane", False),
        (("palettes", "ledger-leaf", "wash"), "ledgerWash", False),
        (("profiles", "print", "ledger"), "ledgerPrint", False),
        (("palettes", "saffron", "chrome"), "saffron", False),
        (("profiles", "print", "saffron"), "saffronPrint", False),
        (("palettes", "riso", "chrome"), "riso", False),
        (("profiles", "print", "riso"), "risoPrint", False),
    ],
}

# {{name}} is the value of palettes.<palette>.mermaid.<name>.
MERMAID_TEMPLATE = r'''{
  "theme": "base",
  "themeVariables": {
    "background": "transparent",
    "fontFamily": "'Libertinus Sans', 'TeX Gyre Heros', 'Helvetica Neue', Helvetica, Arial, sans-serif",
    "fontSize": "17px",
    "primaryColor": "{{nodeFill}}",
    "primaryTextColor": "{{text}}",
    "primaryBorderColor": "{{nodeBorder}}",
    "secondaryColor": "{{clusterFill}}",
    "secondaryTextColor": "{{text}}",
    "secondaryBorderColor": "{{clusterBorder}}",
    "tertiaryColor": "{{tertiaryFill}}",
    "tertiaryTextColor": "{{text}}",
    "tertiaryBorderColor": "{{clusterBorder}}",
    "lineColor": "{{line}}",
    "textColor": "{{text}}",
    "mainBkg": "{{nodeFill}}",
    "nodeBorder": "{{nodeBorder}}",
    "clusterBkg": "{{clusterFill}}",
    "clusterBorder": "{{clusterBorder}}",
    "titleColor": "{{title}}",
    "edgeLabelBackground": "{{edgeLabelFill}}",
    "arrowheadColor": "{{line}}"
  },
  "flowchart": {
    "curve": "linear",
    "htmlLabels": true,
    "useMaxWidth": false,
    "diagramPadding": 14,
    "padding": 14,
    "nodeSpacing": 55,
    "rankSpacing": 62
  },
  "themeCSS": ".node rect,.node polygon,.node circle,.node ellipse,.node path{stroke-width:1.9px;} .cluster rect{stroke-width:1.5px;rx:8px;ry:8px;} .cluster-label .nodeLabel,.cluster-label text,.cluster span{fill:{{title}} !important;color:{{title}} !important;font-weight:700;} .edgeLabel,.edgeLabel p,.edgeLabel span{color:{{text}} !important;background-color:{{edgeLabelFill}} !important;} .flowchart-link{stroke:{{line}} !important;stroke-width:2.2px;} .marker,.arrowMarkerPath{fill:{{line}} !important;stroke:{{line}} !important;} .nodeLabel,.node .label{color:{{text}};font-weight:600;}"
}
'''

# {{name}} is the value of palettes.<palette>.preview.<name>.
PREVIEW_TEMPLATE = r'''/* preview.css — the Next Chapter HTML preview stylesheet.
 *
 * A supported SECONDARY artifact (the PDF is primary). It styles the same
 * semantic AST the PDF build uses — .aside spans, .story-sequence / .gate divs,
 * native figures and tables, callouts and lane-blocks — more simply than the
 * PDF, but so that NO content disappears. It is embedded into the standalone
 * HTML by build-html.sh, so the preview is a single self-contained file.
 *
 * Palette mirrors pandoc/pdf-header.tex (Next Chapter default palette). */

:root {
  --nc-primary: {{primary}};   /* paprika red */
  --nc-dark: {{dark}};      /* deep chili (headings) */
  --nc-accent: {{accent}};    /* saffron */
  --nc-ink: {{ink}};       /* body */
  --nc-rule: {{rule}};      /* taupe rule */
  --nc-rowshade: {{rowshade}};  /* table zebra */
  --nc-headbg: {{headbg}};    /* table header */
  --nc-tint: {{tint}};      /* callout tint */
  --nc-muted: {{muted}};     /* asides / muted */
  --measure: 42rem;
}

html { font-size: 17px; }
body {
  color: var(--nc-ink);
  background: #fff;
  font-family: "Palatino Linotype", Palatino, Georgia, "Times New Roman", serif;
  line-height: 1.6;
  margin: 0 auto;
  max-width: var(--measure);
  padding: 3rem 1.5rem 6rem;
}

/* ---- Title block (pandoc standalone header-includes: .title/.subtitle/.author) */
header#title-block-header { margin-bottom: 2.5rem; }
h1.title {
  font-family: "Avant Garde", "Century Gothic", "Trebuchet MS", sans-serif;
  font-weight: 700;
  font-size: 2.4rem;
  line-height: 1.15;
  color: var(--nc-dark);
  border-top: 3px solid var(--nc-accent);
  padding-top: 0.8rem;
  margin-bottom: 0.4rem;
}
p.subtitle {
  font-style: italic;
  font-size: 1.2rem;
  color: var(--nc-muted);
  margin-top: 0;
}
p.author, p.date { color: var(--nc-muted); font-size: 0.95rem; margin: 0.2rem 0; }

/* ---- Headings ---- */
h1, h2, h3, h4 {
  font-family: "Avant Garde", "Century Gothic", "Trebuchet MS", sans-serif;
  line-height: 1.2;
}
h2 {
  color: var(--nc-dark);
  font-size: 1.6rem;
  border-bottom: 2px solid var(--nc-accent);
  padding-bottom: 0.25rem;
  margin-top: 2.8rem;
}
h3 { color: var(--nc-dark); font-size: 1.22rem; margin-top: 2rem; }
h3::before {
  content: "";
  display: inline-block;
  width: 3px; height: 0.9em;
  background: var(--nc-accent);
  margin-right: 0.5rem;
  vertical-align: -0.05em;
}
h4 { color: var(--nc-primary); font-size: 1.05rem; }

a { color: var(--nc-primary); text-decoration-color: var(--nc-accent); }
a:hover { color: var(--nc-dark); }

/* ---- Aside (Tufte margin note; inline here since the layout is single-column) */
.aside {
  display: block;
  border-left: 3px solid var(--nc-accent);
  background: color-mix(in srgb, var(--nc-tint) 40%, #fff);
  color: var(--nc-muted);
  font-style: italic;
  font-size: 0.92rem;
  padding: 0.5rem 0.9rem;
  margin: 0.4rem 0 0.8rem;
}
/* On a wide viewport, float asides into a real right margin (Tufte-like). */
@media (min-width: 68rem) {
  .aside {
    float: right;
    clear: right;
    width: 15rem;
    margin-right: -17rem;
    background: none;
    border-left: none;
    border-top: 2px solid var(--nc-accent);
    padding: 0.4rem 0 0;
  }
}

.story-sequence > ol { padding-inline-start: 1.95em; }
.story-sequence > ol > li { padding-inline-start: .3em; margin-block: .45em; }
.story-sequence > ol > li::marker { color: var(--nc-primary); font-weight: 700; }
.story-sequence strong { color: var(--nc-dark); }

/* ---- Gate command box ---- */
.gate {
  position: relative;
  background: color-mix(in srgb, var(--nc-tint) 45%, #fff);
  border-left: 3.5px solid var(--nc-primary);
  border-radius: 3px;
  padding: 0.9rem 1rem 0.6rem;
  margin: 1rem 0;
}
.gate::before {
  content: "GATE";
  position: absolute;
  top: 0.4rem; right: 0.7rem;
  font-family: sans-serif;
  font-weight: 700;
  font-size: 0.7rem;
  color: var(--nc-primary);
  letter-spacing: 0.05em;
}
.gate pre, .gate code { background: none; }

/* ---- Callout / lane-block panels ---- */
.callout, .lane-block {
  background: color-mix(in srgb, var(--nc-tint) 35%, #fff);
  border-left: 4px solid var(--nc-primary);
  border-radius: 3px;
  padding: 1rem 1.1rem;
  margin: 1.2rem 0;
}
.callout > *:first-child, .lane-block > *:first-child { margin-top: 0; }
.callout > *:last-child, .lane-block > *:last-child { margin-bottom: 0; }

/* ---- Figures ---- */
figure { margin: 1.6rem 0; text-align: center; }
figure img { max-width: 100%; height: auto; border: 1px solid var(--nc-rule); border-radius: 2px; }
figure.nc-figure img { border: none; }
figcaption {
  color: var(--nc-muted);
  font-size: 0.9rem;
  margin-top: 0.5rem;
  text-align: left;
}
figcaption strong { color: var(--nc-primary); }

/* ---- Tables ---- */
table {
  border-collapse: collapse;
  width: 100%;
  margin: 1.2rem 0;
  font-size: 0.94rem;
}
table caption {
  caption-side: top;
  text-align: left;
  font-weight: 700;
  color: var(--nc-primary);
  font-family: sans-serif;
  font-size: 0.92rem;
  margin-bottom: 0.35rem;
}
th {
  background: var(--nc-headbg);
  color: #fff;
  font-family: sans-serif;
  text-align: left;
  padding: 0.5rem 0.7rem;
}
td { padding: 0.45rem 0.7rem; border-bottom: 1px solid var(--nc-rule); }
tbody tr:nth-child(even) { background: var(--nc-rowshade); }
/* A wide table scrolls inside its own box; the page never scrolls sideways. */
.table-scroll { overflow-x: auto; }

/* ---- Code ---- */
pre {
  background: #f5f2ec;
  border-radius: 3px;
  padding: 0.8rem 1rem;
  overflow-x: auto;
  font-size: 0.85rem;
}
code { font-family: "DejaVu Sans Mono", "SFMono-Regular", Menlo, Consolas, monospace; }

/* ---- Preview banner: this is a preview, the PDF is the deliverable ---- */
.nc-preview-banner {
  background: var(--nc-dark);
  color: #fff;
  font-family: sans-serif;
  font-size: 0.8rem;
  text-align: center;
  padding: 0.4rem;
  margin: -3rem -1.5rem 2.5rem;
}
'''

# Appended to the preview of the ledger-leaf palette only. {{name}} is the value of
# palettes.ledger-leaf.preview.<name>. The old palettes keep their files byte for byte.
PREVIEW_LEDGER_TAIL = r'''
/* ---- Ledger & Leaf roles (palettes.ledger-leaf.preview) ---- */
:root { --nc-link: {{link}}; --nc-page: {{page}}; }
body { background: var(--nc-page); }
a { color: var(--nc-link); text-decoration-color: var(--nc-link); }
a:hover { color: var(--nc-dark); }
.aside, .gate, .callout, .lane-block { background: var(--nc-tint); }
@media (min-width: 68rem) { .aside { background: none; } }
pre { background: var(--nc-tint); }
'''

PREVIEW_SAFFRON_TAIL = r'''
/* ---- Saffron Tufte roles (palettes.saffron.preview) ---- */
:root { --nc-link: {{link}}; --nc-page: {{page}}; }
body {
  background: var(--nc-page);
  font-family: "Newsreader", Georgia, "Times New Roman", serif;
}
h1.title, h1, h2 {
  font-family: "Instrument Serif", "Newsreader", Georgia, serif;
  font-weight: 400;
}
h2 { border-bottom: 1px solid var(--nc-rule); }
a { color: var(--nc-link); text-decoration-color: var(--nc-link); }
a:hover { color: var(--nc-dark); }
.aside, .gate, .callout, .lane-block { background: var(--nc-tint); }
@media (min-width: 68rem) { .aside { background: none; border-top: 1px solid var(--nc-rule); } }
pre { background: var(--nc-tint); }
code { font-family: "JetBrains Mono", "SFMono-Regular", Menlo, Consolas, monospace; }
'''

PREVIEW_RISO_TAIL = r'''
/* ---- Two-Ink Riso Tufte roles (palettes.riso.preview) ---- */
:root { --nc-link: {{link}}; --nc-page: {{page}}; --nc-fail: {{fail}}; }
body {
  background: var(--nc-page);
  font-family: "Newsreader", Georgia, "Times New Roman", serif;
}
h1.title, h1, h2 {
  font-family: "Newsreader", Georgia, "Times New Roman", serif;
  font-weight: 500;
}
h1.title { color: var(--nc-primary); }
h2 { border-bottom: 1px solid var(--nc-rule); }
a { color: var(--nc-link); text-decoration-color: var(--nc-link); }
a:hover { color: var(--nc-dark); }
.aside, .gate, .callout, .lane-block { background: var(--nc-tint); }
@media (min-width: 68rem) { .aside { background: none; border-top: 1px solid var(--nc-rule); } }
pre { background: var(--nc-tint); }
code { font-family: "JetBrains Mono", "SFMono-Regular", Menlo, Consolas, monospace; }

/* Semantic ink spans and callout tones. The span rules name the element, so that
   they never restyle the body of a div.callout that has the same class. The sans
   face of the labels and verdicts matches the PDF (\sffamily). */
span.gain { color: var(--nc-primary); }
span.loss { color: var(--nc-fail); }
span.caveat { color: var(--nc-muted); }
span.verdict-pass, span.verdict-fail, span.label {
  font-family: "Libertinus Sans", "Instrument Sans", "Helvetica Neue", Arial, sans-serif;
  font-weight: 700;
}
span.verdict-pass { color: var(--nc-primary); }
span.verdict-fail { color: var(--nc-fail); }
span.label { color: var(--nc-ink); }
.callout.verdict-fail { border-left-color: var(--nc-fail); }
.callout.caveat { border-left-color: var(--nc-muted); }
'''


class TokenError(Exception):
    pass


def group(data, path):
    node = data
    for key in path:
        if not isinstance(node, dict) or key not in node:
            raise TokenError(f"tokens/colors.json has no group {'.'.join(path)}")
        node = node[key]
    return node


def resolve_inks(data):
    """Resolve the named inks in a two-level token file."""
    if "inks" not in data:
        return data
    inks = data["inks"]

    def resolve(node):
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            ref = node["$ref"]
            if not isinstance(ref, str) or not re.fullmatch(r"\{inks\.[\w.]+\}", ref):
                raise TokenError(f"color role must name an ink: {ref!r}")
            ink = inks
            for name in ref[6:-1].split("."):
                if not isinstance(ink, dict) or name not in ink:
                    raise TokenError(f"unknown ink: {ref}")
                ink = ink[name]
            if not isinstance(ink, dict) or "$value" not in ink:
                raise TokenError(f"invalid ink: {ref}")
            return {**{key: value for key, value in node.items() if key != "$ref"},
                    "$value": ink["$value"]}
        if "$value" in node:
            raise TokenError("color role must name an ink")
        return {key: resolve(value) for key, value in node.items()}

    return {key: resolve(value) for key, value in data.items() if key != "inks"}


def hex_of(token, path):
    value = token["$value"]
    if isinstance(value, dict):
        value = value.get("hex")
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        raise TokenError(f"{'.'.join(path)}: $value is not #RRGGBB: {token['$value']!r}")
    return value.upper()


def validate(data):
    names = set(data.get("palettes", {}))
    if names != set(PALETTES):
        raise TokenError(f"palettes must be {', '.join(PALETTES)}; found {sorted(names)}")
    for path, token in tokens(data):
        hex_of(token, path)
        if token.get("usage") not in USAGES:
            raise TokenError(f"{'.'.join(path)}: usage must be one of {', '.join(USAGES)}")
        on = token.get("on")
        if on is not None and not (isinstance(on, list) and on and all(isinstance(n, str) for n in on)):
            raise TokenError(f"{'.'.join(path)}: 'on' must be a list of background role names")


def leaves(node):
    return [(path[-1], token) for path, token in tokens(node)]


def definecolor(prefix, key, token, path):
    name = prefix + key[0].upper() + key[1:]
    value = token["$value"]
    if isinstance(value, dict) and "gray" in value:
        return f"\\definecolor{{{name}}}{{gray}}{{{value['gray']}}}"
    return f"\\definecolor{{{name}}}{{HTML}}{{{hex_of(token, path)[1:]}}}"


def header_block(data, path, prefix, comments):
    items = leaves(group(data, path))
    lines = [definecolor(prefix, key, token, path + (key,)) for key, token in items]
    if comments:
        width = max(len(line) for line in lines) + 1
        lines = [line.ljust(width) + "% " + token["$description"] if token.get("$description") else line
                 for line, (_, token) in zip(lines, items)]
    return lines


def header_text(data, rel, text):
    specs = HEADER_BLOCKS[rel]
    out, index, inside = [], 0, False
    for line in text.split("\n"):
        if line.strip() == BEGIN:
            if inside or index >= len(specs):
                raise TokenError(f"{rel}: the marked blocks do not agree with HEADER_BLOCKS")
            out.append(line)
            out.extend(header_block(data, *specs[index]))
            index, inside = index + 1, True
        elif line.strip() == END:
            if not inside:
                raise TokenError(f"{rel}: an END marker without a BEGIN marker")
            out.append(line)
            inside = False
        elif not inside:
            out.append(line)
    if inside or index != len(specs):
        raise TokenError(f"{rel}: found {index} marked blocks, expected {len(specs)}")
    return "\n".join(out)


def fill(template, values, what):
    def value(match):
        if match.group(1) not in values:
            raise TokenError(f"{what}: no token {match.group(1)}")
        return values[match.group(1)]
    return re.sub(r"\{\{(\w+)\}\}", value, template)


def palette_values(data, palette, part):
    path = ("palettes", palette, part)
    return {key: hex_of(token, path + (key,)) for key, token in leaves(group(data, path))}


def palette_module(data):
    def flat(path):
        return {key: hex_of(token, path + (key,)) for key, token in leaves(group(data, path))}

    def dump(name, value):
        return f"{name} = " + json.dumps(value, indent=4) + "\n"

    def parts(name):
        return [part for part in group(data, ("palettes", name)) if not part.startswith("$")]

    palettes = {p: {part: flat(("palettes", p, part)) for part in parts(p)} for p in PALETTES}
    specimen = {name: flat(("botanical", "specimen", name))
                for name, _ in group(data, ("botanical", "specimen")).items() if not name.startswith("$")}
    diagram = {name: flat(("diagram", name))
               for name in group(data, ("diagram",)) if not name.startswith("$")}
    reader = {name: flat(("reader", name))
              for name in group(data, ("reader",)) if not name.startswith("$")}
    usage = {".".join(path): token["usage"] for path, token in tokens(data)}
    return (
        '"""Color tokens as Python constants.\n\n'
        "Generated by scripts/gen_tokens.py from tokens/colors.json. Do not edit this file.\n"
        "Change tokens/colors.json, then run python3 scripts/gen_tokens.py.\n"
        '"""\n\n'
        f"PALETTE_NAMES = {PALETTES!r}\n\n"
        + dump("PALETTES", palettes) + "\n"
        + dump("PRINT", flat(("profiles", "print", "chrome"))) + "\n"
        + dump("LANES", flat(("data", "lane"))) + "\n"
        + dump("SPECIMEN", specimen) + "\n"
        + dump("DIAGRAM", diagram) + "\n"
        + dump("READER", reader) + "\n"
        + dump("USAGE", usage) + "\n\n"
        "def palette(name: str) -> dict:\n"
        '    """Return the token groups of a palette; an unknown name gives the default palette."""\n'
        '    return PALETTES.get(name, PALETTES["default"])\n'
    )


def outputs(data):
    """Return {relative path: text} for each generated file."""
    out = {}
    # Digital article styles reuse the existing Riso table and note geometry.
    colors = ["% Generated by scripts/gen_tokens.py from tokens/colors.json."]
    for style in ("horizon", "index"):
        colors.extend(header_block(data, ("writing", style), style, False))
    out["pandoc/writing-colors.tex"] = "\n".join(colors) + "\n"
    for rel in HEADER_BLOCKS:
        out[rel] = header_text(data, rel, (ROOT / rel).read_text(encoding="utf-8"))
    for palette in PALETTES:
        out[f"pandoc/mermaid-config-{palette}.json"] = fill(
            MERMAID_TEMPLATE, palette_values(data, palette, "mermaid"), f"{palette} Mermaid config")
        values = palette_values(data, palette, "preview")
        text = fill(PREVIEW_TEMPLATE, values, f"{palette} preview style sheet")
        if palette == "ledger-leaf":
            text += fill(PREVIEW_LEDGER_TAIL, values, f"{palette} preview style sheet")
        elif palette == "saffron":
            text += fill(PREVIEW_SAFFRON_TAIL, values, f"{palette} preview style sheet")
        elif palette == "riso":
            text += fill(PREVIEW_RISO_TAIL, values, f"{palette} preview style sheet")
        out[f"pandoc/preview-{palette}.css"] = text
    out["pandoc/mermaid-config.json"] = out["pandoc/mermaid-config-default.json"]
    out["pandoc/preview.css"] = out["pandoc/preview-default.css"]
    out["scripts/palette.py"] = palette_module(data)
    shared = ROOT / "pandoc/header/shared.tex"
    source = shared.read_text(encoding="utf-8")
    begin, end = "% BEGIN GENERATED DESIGN TOKENS", "% END GENERATED DESIGN TOKENS"
    all_types = json.loads((ROOT / "tokens/type.json").read_text(encoding="utf-8"))
    all_layouts = json.loads((ROOT / "tokens/layout.json").read_text(encoding="utf-8"))
    types, layout = all_types["ledger-leaf"], all_layouts["ledger-leaf"]
    generated = []
    for name, value in all_types["nc-default"].items():
        if isinstance(value, list):
            size, leading = value
            generated.append(r"\newcommand{\nclegacy" + name.replace("_", "")
                             + r"}{\fontsize{" + str(size) + "pt}{" + str(leading)
                             + r"pt}\selectfont}")
    for name, (size, leading) in types["steps"].items():
        generated.append(r"\newcommand{\nctype" + name + r"}{\fontsize{" + str(size)
                         + "bp}{" + str(leading) + r"bp}\selectfont}")
    size, leading = types["table"]
    generated.append(r"\newcommand{\nctypetable}{\fontsize{" + str(size)
                     + "bp}{" + str(leading) + r"bp}\selectfont}")
    for group_name in ("text", "margin", "live"):
        for suffix, value in zip(("start", "end"), layout[group_name]):
            generated.append(r"\expandafter\def\csname nclayout" + group_name + suffix
                             + r"\endcsname{" + str(value) + "bp}")
    for name in ("band", "clearance", "letter_height"):
        generated.append(r"\expandafter\def\csname nclayout" + name.replace("_", "")
                         + r"\endcsname{" + str(layout[name]) + "bp}")
    for name, value in layout["centres"].items():
        generated.append(r"\expandafter\def\csname nccentre" + name.replace("_", "")
                         + r"\endcsname{" + str(value) + "bp}")
    legacy_layout = all_layouts["nc-default"]
    for group_name in ("text", "margin", "live"):
        for suffix, value in zip(("start", "end"), legacy_layout[group_name]):
            generated.append(r"\expandafter\def\csname nclegacy" + group_name + suffix
                             + r"\endcsname{" + str(value) + "bp}")
    before, remainder = source.split(begin, 1)
    _, after = remainder.split(end, 1)
    out["pandoc/header/shared.tex"] = before + begin + "\n" + "\n".join(generated) + "\n" + end + after
    return out


def color_report():
    """Print the color check report (tests 1 to 4). It never changes the exit status."""
    try:
        spec = importlib.util.spec_from_file_location("check_colors", ROOT / "scripts/check_colors.py")
        check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(check)
        print(check.token_text(check.token_report(TOKENS)))
    except Exception as exc:  # report-only: a check fault must not stop the generator
        print(f"color check: NOTE: the report did not run ({exc})")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true",
                        help="write nothing; exit 1 when an output does not agree with the token file")
    args = parser.parse_args(argv)
    try:
        data = resolve_inks(json.loads(TOKENS.read_text(encoding="utf-8")))
        validate(data)
        wanted = outputs(data)
    except (TokenError, OSError, ValueError) as exc:
        print(f"gen_tokens: {exc}", file=sys.stderr)
        return 2
    stale = [rel for rel, text in wanted.items()
             if not (ROOT / rel).is_file() or (ROOT / rel).read_bytes() != text.encode("utf-8")]
    if args.check:
        for rel in stale:
            print(f"out of date: {rel}")
        print(f"gen_tokens --check: {len(wanted) - len(stale)} of {len(wanted)} outputs agree with tokens/colors.json")
        color_report()
        return 1 if stale else 0
    for rel in stale:
        (ROOT / rel).write_bytes(wanted[rel].encode("utf-8"))
        print(f"wrote {rel}")
    print(f"gen_tokens: {len(stale)} files written, {len(wanted) - len(stale)} unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
