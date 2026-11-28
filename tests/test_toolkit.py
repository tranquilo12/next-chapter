"""Core toolkit invariants: tokens, headers, Lua filters, shell lib, and HTML preview."""
from __future__ import annotations

import importlib.util
import json
import os
import re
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
    assert "16 of 16 outputs agree" in result.stdout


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
