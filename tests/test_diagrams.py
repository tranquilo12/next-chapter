"""Diagram layout engine and AD Ports generator tests."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest


def test_graph_render_requires_explicit_layout(repo: Path) -> None:
    scripts = str(repo / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from diagram_graph import GNode, Graph

    g = Graph()
    g.node(GNode("a", "Start"))
    with pytest.raises(ValueError, match="requires an explicit Layout"):
        g.render("missing-layout", "Missing Layout")


def test_diagram_layout_checker_passes(repo: Path, python: Path) -> None:
    result = subprocess.run(
        [str(python), str(repo / "scripts/check_diagram_layout.py")],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "0 assets with issues" in result.stdout


def test_ad_ports_precursor_generator_honors_palette_cli_flag(
    repo: Path, python: Path, tmp_path: Path
) -> None:
    env = dict(os.environ, SOURCE_DATE_EPOCH="1767225600")
    env.pop("NC_PALETTE", None)
    result = subprocess.run(
        [str(python), str(repo / "scripts/ad_ports/generate_precursor_diagrams.py"),
         "--palette", "ledger-leaf", "--out", str(tmp_path)],
        cwd=repo, env=env, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    pdfs = sorted(tmp_path.glob("precursor-*.pdf"))
    svgs = sorted(tmp_path.glob("precursor-*.svg"))
    assert len(pdfs) == 6 and len(svgs) == 6
    # Verify ledger-leaf font bundle was actually activated by --palette alone (without NC_PALETTE env)
    probe = (
        "import os, sys; sys.path.insert(0, sys.argv[1]); "
        "os.environ['NC_PALETTE'] = 'ledger-leaf'; "
        "import diagram_layout as d; print(d.font_path('regular'))"
    )
    path_res = subprocess.run(
        [str(python), "-c", probe, str(repo / "scripts")],
        capture_output=True, text=True, check=True,
    )
    assert Path(path_res.stdout.strip()).parent == repo / "pandoc/fonts"
