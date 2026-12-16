"""Core toolkit invariants: tokens, headers, Lua filters, shell lib, and HTML preview."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path

import pytest


def test_header_macros_match_filters(repo: Path, python: Path) -> None:
    result = subprocess.run(
        [str(python), str(repo / "scripts/check_header_macros.py")],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "0 problems" in result.stdout


def test_generated_tokens_are_in_sync(repo: Path, python: Path) -> None:
    result = subprocess.run(
        [str(python), str(repo / "scripts/gen_tokens.py"), "--check"],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "17 of 17 outputs agree" in result.stdout


def test_conservative_palette_uses_slate_blue_for_html_and_mermaid(repo: Path) -> None:
    css = (repo / "pandoc/preview-conservative.css").read_text()
    mermaid = json.loads((repo / "pandoc/mermaid-config-conservative.json").read_text())
    default_css = (repo / "pandoc/preview-default.css").read_text()
    assert "--nc-primary: #3A5A7A;" in css
    assert "--nc-dark: #2A4055;" in css
    assert css != default_css
    assert mermaid["themeVariables"]["primaryBorderColor"] == "#3A5A7A"
    assert mermaid["themeVariables"]["lineColor"] == "#2A4055"


def test_shared_tex_blocks_have_balanced_braces(repo: Path) -> None:
    # contents_start / contents_tail deliberately bracket \renewcommand{\maketitle}{...};
    # every other NC BLOCK must be self-contained with balanced braces.
    expected_delta = {"contents_start": 1, "contents_tail": -1}
    shared = (repo / "pandoc/header/shared.tex").read_text()
    deltas = {}
    for name, body in re.findall(r"^% NC BLOCK ([\w_]+)\n(.*?)^% NC END \1\n", shared, re.M | re.S):
        code = "\n".join(re.sub(r"(?<!\\)%.*$", "", line) for line in body.splitlines())
        opens = len(re.findall(r"(?<!\\)\{", code))
        closes = len(re.findall(r"(?<!\\)\}", code))
        deltas[name] = opens - closes
        want = expected_delta.get(name, 0)
        assert deltas[name] == want, f"NC BLOCK {name} brace delta={deltas[name]}, expected {want}"
    assert deltas["contents_start"] + deltas["contents_tail"] == 0


def test_headers_share_no_five_line_blocks(repo: Path) -> None:
    windows = []
    for name in ("pdf-header.tex", "pdf-header-accessible.tex"):
        lines = (repo / "pandoc" / name).read_text().splitlines()
        inside = False
        masked = []
        for idx, line in enumerate(lines):
            if line.strip() == "% BEGIN GENERATED TOKENS":
                inside = True
            masked.append(f"{name}:{idx}" if inside else line)
            if line.strip() == "% END GENERATED TOKENS":
                inside = False
        windows.append({tuple(masked[i : i + 5]) for i in range(len(masked) - 4)})
    assert not (windows[0] & windows[1])


def test_header_composition_matches_metadata_lua(repo: Path, tmp_path: Path) -> None:
    spec = importlib.util.spec_from_file_location("check_header_macros", repo / "scripts/check_header_macros.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    source = tmp_path / "source.md"
    template = tmp_path / "template.tex"
    source.write_text("---\ntitle: Test\n---\n")
    template.write_text("$header-includes$\n")
    for profile, name in (("compatibility", "pdf-header.tex"), ("accessible", "pdf-header-accessible.tex")):
        result = subprocess.run(
            ["pandoc", str(source), "--lua-filter", str(repo / "pandoc/metadata.lua"),
             "-s", "-t", "latex", f"--template={template}"],
            env=dict(os.environ, NC_PROFILE=profile),
            capture_output=True, text=True, check=True,
        )
        assert result.stdout.startswith(module.compose_header(repo / "pandoc" / name).rstrip("\n"))


def test_no_duplicate_lua_filter_functions(repo: Path) -> None:
    names: dict[str, set[str]] = defaultdict(set)
    for path in (repo / "pandoc").glob("*.lua"):
        if path.name == "nc-common.lua":
            continue
        for fn in re.findall(r"\bfunction\s+([A-Za-z_]\w*)\s*\(", path.read_text()):
            names[fn].add(path.name)
    dupes = {fn: sorted(files) for fn, files in names.items() if len(files) > 1}
    assert not dupes, f"Duplicate Lua functions across filters: {dupes}"


def test_shell_library_owns_shared_functions(repo: Path) -> None:
    scripts = [
        "build-pdf.sh",
        "qa-pdf.sh",
        *sorted(str(p.relative_to(repo)) for p in (repo / "scripts").glob("*.sh")),
    ]
    for fn in ("front_matter_palette", "require_cmd"):
        found = [name for name in scripts if f"{fn}()" in (repo / name).read_text()]
        assert found == ["scripts/lib.sh"], (fn, found)


@pytest.mark.parametrize(
    ("palette", "source", "expected_css"),
    [
        ("ledger-leaf", "fixtures/specimen.md", "--nc-primary: #8C2F1B;"),
        ("conservative", "fixtures/story-long.md", "--nc-primary: #3A5A7A;"),
        ("default", "fixtures/story-long.md", "--nc-primary: #A63A1E;"),
        ("saffron", "fixtures/story-long.md", "--nc-primary: #9B0F1B;"),
        ("riso", "fixtures/story-long.md", "--nc-primary: #245A48;"),
    ],
)
def test_build_html_supports_all_palettes_on_cli(
    repo: Path, tmp_path: Path, palette: str, source: str, expected_css: str
) -> None:
    out_html = tmp_path / f"{palette}.html"
    assets = tmp_path / f"{palette}-assets"
    result = subprocess.run(
        [str(repo / "scripts/build-html.sh"), "--check", "--palette", palette,
         str(repo / source), str(out_html), str(assets)],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert expected_css in out_html.read_text()


def test_navigation_index_formats_generic_figure_ids(repo: Path, tmp_path: Path) -> None:
    doc = tmp_path / "generic.md"
    doc.write_text(
        "---\ntitle: Generic Index\npalette: ledger-leaf\n---\n\n"
        "## Overview {#overview component-index=\"true\"}\n\n"
        "![First phase.](fig.pdf){#fig-phase-one alt=\"Phase one.\" layout=\"portrait\"}\n\n"
        "![Supply chain.](fig.pdf){#fig-supply-chain alt=\"Supply chain.\" layout=\"portrait\"}\n"
    )
    result = subprocess.run(
        ["pandoc", str(doc), "--from", "markdown+fenced_divs", "--to", "latex",
         "--lua-filter", str(repo / "pandoc/story-style.lua"),
         "--lua-filter", str(repo / "pandoc/navigation.lua")],
        cwd=repo, capture_output=True, text=True, check=True,
    )
    assert r"\ncindexentry{fig-phase-one}{Phase One}" in result.stdout
    assert r"\ncindexentry{fig-supply-chain}{Supply Chain}" in result.stdout


# ---------------------------------------------------------------------------
# Full-row typography, semantic inks and callout tones (riso and saffron).
# ---------------------------------------------------------------------------
FULL_LEFT, FULL_RIGHT, TEXT_RIGHT = 72.0, 579.6, 435.6
FIXTURE = "fixtures/riso-fullwidth.md"
BUILD_TOOLS = shutil.which("pandoc") and (shutil.which("tectonic") or shutil.which("xelatex"))
PINE, TERRACOTTA, PLUM = 0x245A48, 0x9C4723, 0x544562   # riso primary, fail and muted inks
SAFFRON_PRIMARY, PRINT_GRAY = 0x9B0F1B, 0x4D4D4D


def _clean_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in ("NC_PALETTE", "NC_PROFILE")}
    env["SOURCE_DATE_EPOCH"] = "1767225600"
    return env


def _build_pdf(repo: Path, out: Path, *flags: str, source: str = FIXTURE) -> Path:
    result = subprocess.run(
        [str(repo / "build-pdf.sh"), *flags, str(repo / source), str(out), str(out.parent / "assets")],
        cwd=repo, env=_clean_env(), capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0 and out.is_file(), result.stdout + result.stderr
    return out


def _rules(page) -> list[tuple[float, float, float]]:
    """Horizontal rules longer than 200 pt: (x0, x1, y), top to bottom."""
    found = []
    for drawing in page.get_drawings():
        rect = drawing["rect"]
        if rect.height < 3 and rect.width > 200:
            found.append((round(rect.x0, 1), round(rect.x1, 1), round(rect.y0, 1)))
    return sorted(found, key=lambda rule: rule[2])


def _lines(page) -> list[dict]:
    """Text lines with text, box, largest span size, and the fonts and colors of the spans."""
    found = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = [s for s in line["spans"] if s["text"].strip()]
            if spans:
                found.append({
                    "text": "".join(s["text"] for s in line["spans"]).strip(),
                    "bbox": tuple(line["bbox"]),
                    "size": max(s["size"] for s in spans),
                    "fonts": {s["font"] for s in spans},
                    "colors": {s["color"] for s in spans},
                })
    return found


def _heading_lines(page) -> list[dict]:
    """Lines of the cover title, the ## headings (size 20 and up) and the ### headings."""
    return [ln for ln in _lines(page)
            if ln["size"] >= 20 or (abs(ln["size"] - 11.0) < 0.3
                                    and any("LibertinusSans-Bold" in f for f in ln["fonts"]))]


@pytest.fixture(scope="module")
def riso_pdfs(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    if not BUILD_TOOLS:
        pytest.skip("PDF build tools absent")
    pytest.importorskip("fitz")
    root = tmp_path_factory.mktemp("riso-fullwidth")
    pdfs = {"riso": _build_pdf(repo, root / "riso.pdf")}
    pdfs["print"] = _build_pdf(repo, root / "print.pdf", "--profile", "print")
    pdfs["default"] = _build_pdf(repo, root / "default.pdf", "--palette", "default")
    pdfs["saffron"] = _build_pdf(repo, root / "saffron.pdf", "--palette", "saffron")
    return pdfs


def test_riso_cover_and_section_rules_span_the_full_row(riso_pdfs: dict[str, Path]) -> None:
    import fitz

    with fitz.open(riso_pdfs["riso"]) as doc:
        all_rules = [rule for page in doc for rule in _rules(page)]
        cover = _rules(doc[0])[:2]
        assert len(cover) == 2
        for x0, x1, _ in cover:
            assert abs(x0 - FULL_LEFT) < 0.6 and abs(x1 - FULL_RIGHT) < 0.6, cover
        # The five ## headings each draw a full-row rule; the table rules stay in the text column.
        section_rules = [r for r in all_rules if r[1] > TEXT_RIGHT + 1]
        assert len(section_rules) == 2 + 5, section_rules
        for x0, x1, _ in section_rules:
            assert abs(x0 - FULL_LEFT) < 0.6 and abs(x1 - FULL_RIGHT) < 0.6, section_rules
        assert not [r for r in all_rules if TEXT_RIGHT + 1 < r[1] < FULL_RIGHT - 1], "partial overhang"


def test_riso_headings_use_the_full_row_without_hyphen_breaks(riso_pdfs: dict[str, Path]) -> None:
    import fitz

    with fitz.open(riso_pdfs["riso"]) as doc:
        lines = [ln for page in doc for ln in _heading_lines(page)]
        sections = [ln for ln in lines if ln["size"] >= 20 and ln["size"] < 30]
        subsections = [ln for ln in lines if abs(ln["size"] - 11.0) < 0.3]
        wide = next(ln for ln in _lines(doc[0]) if "A long section heading" in ln["text"])
        assert wide["bbox"][2] > TEXT_RIGHT + 20, wide            # the ## text passes the text column
        for ln in sections + [wide]:
            assert ln["bbox"][2] <= FULL_RIGHT + 1.0, ln          # and stops at the row end
        assert len(subsections) >= 2
        for ln in subsections:
            assert ln["bbox"][2] <= TEXT_RIGHT + 1.0, ln          # ### keeps the text measure
            assert any("LibertinusSans" in f for f in ln["fonts"]), ln
        titles = [ln for ln in _lines(doc[0]) if ln["size"] >= 30]
        assert len(titles) == 2
        assert any("Inkling-2-Mini" in ln["text"] for ln in titles)
        assert any("FR-Spec" in ln["text"] for ln in _lines(doc[0]))
        assert max(ln["bbox"][2] for ln in titles) > TEXT_RIGHT   # the title uses more than the text column
        for ln in titles + lines:
            assert not ln["text"].endswith("-"), ln


def test_riso_margin_notes_never_touch_a_heading(riso_pdfs: dict[str, Path]) -> None:
    import fitz

    with fitz.open(riso_pdfs["riso"]) as doc:
        notes_seen = 0
        for page in doc:
            notes = [ln for ln in _lines(page) if ln["bbox"][0] >= 457.0 and abs(ln["size"] - 8.5) < 0.2
                     and any("Italic" in f for f in ln["fonts"])]
            notes_seen += len(notes)
            blocks = [fitz.Rect(ln["bbox"]) for ln in _heading_lines(page)]
            for note in notes:
                rect = fitz.Rect(note["bbox"])
                assert not any(rect.intersects(block) for block in blocks), (page.number + 1, note)
                for _, _, y in _rules(page):
                    assert not rect.y0 - 1 < y < rect.y1 + 1, (page.number + 1, note, y)
        assert notes_seen >= 7   # the notes under ## and ###, and beside the last paragraph


def test_riso_inks_follow_the_roles(riso_pdfs: dict[str, Path]) -> None:
    import fitz

    def title_color(path: Path, text: str) -> set[int]:
        with fitz.open(path) as doc:
            found = [ln for page in doc for ln in _lines(page) if ln["text"] == text]
        assert found, text
        return found[0]["colors"]

    assert title_color(riso_pdfs["riso"], "Default tone") == {PINE}
    assert title_color(riso_pdfs["riso"], "Verdict: fail") == {TERRACOTTA}
    assert title_color(riso_pdfs["riso"], "Caveat") == {PLUM}
    with fitz.open(riso_pdfs["riso"]) as doc:
        assert any("3.1" in ln["text"] and TERRACOTTA in ln["colors"] for page in doc for ln in _lines(page))
    # Saffron has no fail ink: its callout rule and title use the saffron primary ink.
    assert title_color(riso_pdfs["saffron"], "Default tone") == {SAFFRON_PRIMARY}
    # Print keeps one gray ink for the fail tone, and no terracotta.
    assert title_color(riso_pdfs["print"], "Verdict: fail") == {PRINT_GRAY}
    with fitz.open(riso_pdfs["print"]) as doc:
        assert not any(TERRACOTTA in ln["colors"] for page in doc for ln in _lines(page))


def test_default_palette_headings_keep_the_text_column(riso_pdfs: dict[str, Path]) -> None:
    import fitz

    with fitz.open(riso_pdfs["default"]) as doc:
        rules = [rule for page in doc for rule in _rules(page)]
        assert rules and all(x1 <= TEXT_RIGHT + 1.0 for _, x1, _ in rules), rules
    with fitz.open(riso_pdfs["saffron"]) as doc:
        assert any(abs(x1 - FULL_RIGHT) < 0.6 for page in doc for _, x1, _ in _rules(page))


@pytest.mark.skipif(not shutil.which("lualatex") or not shutil.which("pandoc"), reason="lualatex absent")
def test_accessible_profile_builds_with_the_semantic_macros(repo: Path, tmp_path: Path) -> None:
    fitz = pytest.importorskip("fitz")
    pdf = _build_pdf(repo, tmp_path / "accessible.pdf", "--profile", "accessible")
    with fitz.open(pdf) as doc:
        text = doc[0].get_text()
        assert "Inkling-2-Mini" in text and "FR-Spec" in text
        assert doc.xref_get_key(doc.pdf_catalog(), "StructTreeRoot")[0] != "null"


def _latex_of(repo: Path, tmp_path: Path, body: str, palette: str = "riso", profile: str = "compatibility") -> str:
    """The LaTeX of a probe body after story-style.lua (no heading shift: ## is a \\subsection)."""
    doc = tmp_path / f"{palette}-{profile}.md"
    doc.write_text(f"---\ntitle: Probe\npalette: {palette}\n---\n\n{body}\n")
    result = subprocess.run(
        ["pandoc", str(doc), "--from", "markdown+fenced_divs+bracketed_spans", "--to", "latex",
         "--lua-filter", str(repo / "pandoc/story-style.lua")],
        cwd=repo, env=dict(_clean_env(), NC_PROFILE=profile), capture_output=True, text=True, check=True,
    )
    return result.stdout


PROBE_BODY = """## Heading {#heading desc="With a toc line."}

::: {.callout .verdict-fail title="Fail"}

Short text with [a loss]{.loss} and [a gain]{.gain}.

:::

[A note with [a caveat]{.caveat}.]{.aside} Text with [verdict: pass]{.verdict-pass},
[verdict: fail]{.verdict-fail}, [a label]{.label} and [a link](https://example.org).

::: {.callout .caveat title="Caveat"}

Short caveat.

:::
"""


def test_story_style_semantic_spans_tones_reserve_and_link_cue(repo: Path, tmp_path: Path) -> None:
    latex = _latex_of(repo, tmp_path, PROBE_BODY)
    for macro in ("ncloss", "ncgain", "nccaveat", "ncverdictpass", "ncverdictfail", "nclabel"):
        assert f"\\{macro}{{" in latex, macro
    assert "\\aside{A note with \\nccaveat{a caveat}.}" in latex            # a span inside a margin note
    assert "\\begingroup\\ncsetcallouttone{ncFail}\\begin{calloutboxkeep}[Fail]" in latex
    assert "\\begingroup\\ncsetcallouttone{ncMuted}\\begin{calloutboxkeep}[Caveat]" in latex
    assert latex.count("\\endgroup") == 2
    # The heading and its short callout stay together, even with a toc line between them.
    assert latex.index("\\Needspace{16\\baselineskip}") < latex.index("\\subsection{Heading}")
    assert "\\uline{a link}" in latex
    plain = _latex_of(repo, tmp_path, PROBE_BODY, palette="default")
    assert "\\uline" not in plain and "\\ncsetcallouttone" in plain
    tagged = _latex_of(repo, tmp_path, PROBE_BODY, profile="accessible")
    assert "\\uline" not in tagged and "\\Needspace{16\\baselineskip}" in tagged


def test_table_filter_brace_wraps_a_semantic_span_in_a_numeric_column(repo: Path, tmp_path: Path) -> None:
    doc = tmp_path / "numeric.md"
    doc.write_text(
        "---\ntitle: Probe\npalette: riso\n---\n\n## Table {#table}\n\n"
        "| Metric | Value |\n|:--|--:|\n| One | [3.1]{.loss} |\n| Two | 4.2 |\n\n"
        ": Probe table. {#tbl-probe width=\"text\" numeric=\"2\"}\n"
    )
    result = subprocess.run(
        ["pandoc", str(doc), "--from", "markdown+fenced_divs+bracketed_spans", "--to", "latex",
         "--lua-filter", str(repo / "pandoc/story-style.lua"),
         "--lua-filter", str(repo / "pandoc/latex-table-layout.lua")],
        cwd=repo, env=_clean_env(), capture_output=True, text=True, check=True,
    )
    assert "{\\ncloss{3.1}}" in result.stdout     # text for siunitx, not a bare number
    assert re.search(r"Two\s*&\s*4\.2\s*\\\\", result.stdout)   # a plain number stays bare
