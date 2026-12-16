"""Unified next-chapter CLI tests."""
from __future__ import annotations

import subprocess
from pathlib import Path


def test_cli_help_version_and_palettes(repo: Path) -> None:
    cli = str(repo / ".venv/bin/next-chapter")
    ver = subprocess.run([cli, "--version"], cwd=repo, capture_output=True, text=True, check=False)
    assert ver.returncode == 0
    assert "next-chapter 1.0.0" in ver.stdout

    helpr = subprocess.run([cli, "--help"], cwd=repo, capture_output=True, text=True, check=False)
    assert helpr.returncode == 0
    for cmd in ("build", "html", "lint", "qa", "tokens", "palettes", "init"):
        assert cmd in helpr.stdout

    pal = subprocess.run([cli, "palettes"], cwd=repo, capture_output=True, text=True, check=False)
    assert pal.returncode == 0
    for name in ("default", "conservative", "ledger-leaf", "saffron", "riso", "horizon", "index"):
        assert name in pal.stdout


def test_cli_init_creates_lint_clean_document(repo: Path, tmp_path: Path) -> None:
    cli = str(repo / ".venv/bin/next-chapter")
    out_md = tmp_path / "brief.md"
    init_res = subprocess.run(
        [cli, "init", str(out_md), "--palette", "riso", "--edition", "reader"],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    assert init_res.returncode == 0, init_res.stdout + init_res.stderr
    assert out_md.is_file()
    assert (tmp_path / "diagram-assets/pipeline-architecture.pdf").is_file()
    assert (tmp_path / "diagram-assets/pipeline-architecture.svg").is_file()

    lint_res = subprocess.run(
        [cli, "lint", str(out_md)],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    assert lint_res.returncode == 0, lint_res.stdout + lint_res.stderr
    assert "nc-lint: clean (no findings)." in lint_res.stderr
