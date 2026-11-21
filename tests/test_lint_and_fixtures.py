"""Linter positive/negative coverage and build-invalid rejection tests."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "relpath",
    [
        "docs/showcase/ad-ports.md",
        "docs/research-report-ad-ports.md",
        "docs/research-report-ad-ports-precursor.md",
        "fixtures/layout-qa.md",
        "templates/starter.md",
    ],
)
def test_valid_documents_lint_clean_without_warnings(repo: Path, relpath: str) -> None:
    result = subprocess.run(
        [str(repo / "scripts/nc-lint.sh"), str(repo / relpath)],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "nc-lint: clean (no findings)." in result.stderr, result.stderr


@pytest.mark.parametrize(
    ("fixture", "expected_rule"),
    [
        ("fixtures/lint-invalid/missing-title.md", "meta-required"),
        ("fixtures/lint-invalid/bad-headings.md", "body-h1"),
        ("fixtures/lint-invalid/bad-figure-table.md", "figure-caption"),
        ("fixtures/lint-invalid/broken-refs-and-raw.md", "broken-link"),
    ],
)
def test_lint_invalid_fixtures_fail_with_expected_rule(
    repo: Path, fixture: str, expected_rule: str
) -> None:
    result = subprocess.run(
        [str(repo / "scripts/nc-lint.sh"), str(repo / fixture)],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    assert result.returncode != 0, f"expected lint failure for {fixture}"
    assert f"[{expected_rule}]" in result.stderr, result.stderr


def test_oversize_table_row_fails_pdf_build(repo: Path, tmp_path: Path) -> None:
    out_pdf = tmp_path / "oversize.pdf"
    result = subprocess.run(
        [str(repo / "build-pdf.sh"), str(repo / "fixtures/build-invalid/oversize-row.md"),
         str(out_pdf), str(tmp_path / "assets")],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    assert result.returncode != 0, "oversize-row.md should fail to build"
    assert "One row cannot continue across pages" in result.stderr, result.stderr
