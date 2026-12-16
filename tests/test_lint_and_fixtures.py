"""Linter positive/negative coverage and build-invalid rejection tests."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "relpath",
    [
        "examples/01-editorial-essay/essay.md",
        "examples/02-executive-report/report.md",
        "examples/03-botanical-monograph/monograph.md",
        "examples/04-digital-paper/paper.md",
        "examples/05-custom-theme/source.md",
        "fixtures/layout-qa.md",
        "fixtures/riso-fullwidth.md",
        "fixtures/riso-polish.md",
        "fixtures/specimen.md",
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


CODE_PROBE = """---
title: "Code span probe"
palette: {palette}
---

## Spans {{#spans desc="Probe."}}

Numbers: `12.4`, `3.1 ms`, `45%`, `32k`, `-> 5`, `−3.1`, `≤25`, `≈204`, `3×`, `5 µs`, `130–145`, `12-15`, `3 → 5`.

Exempt: `9756744`, `a1b2c3d`, `:18129`, `1.2.3`, `qvgo8`, `bf16`, `k_proj`, `Inkling-2-Mini`, `uv run pytest`.
"""


def _lint_text(repo: Path, tmp_path: Path, palette: str, text: str = CODE_PROBE) -> subprocess.CompletedProcess:
    doc = tmp_path / f"{palette}.md"
    doc.write_text(text.format(palette=palette))
    env = {k: v for k, v in os.environ.items() if k != "NC_PALETTE"}
    return subprocess.run(
        [str(repo / "scripts/nc-lint.sh"), str(doc)],
        cwd=repo, env=env, capture_output=True, text=True, check=False,
    )


@pytest.mark.parametrize("palette", ["riso", "saffron"])
def test_numeric_code_spans_warn_in_tufte_palettes_and_exempt_literals(
    repo: Path, tmp_path: Path, palette: str
) -> None:
    result = _lint_text(repo, tmp_path, palette)
    assert result.returncode == 0, result.stderr                 # a warning never fails the lint
    warned = [line for line in result.stderr.splitlines() if "[numeric-code]" in line]
    assert len(warned) == 13, result.stderr
    for number in ("'12.4'", "'3.1 ms'", "'45%'", "'32k'", "'-> 5'", "'−3.1'", "'≤25'", "'≈204'", "'3×'",
                   "'5 µs'", "'130–145'", "'12-15'", "'3 → 5'"):
        assert any(number in line for line in warned), (number, result.stderr)
    # A git SHA (digits only, too), a port, a version, and names that hold digits stay silent.
    for literal in ("9756744", "a1b2c3d", ":18129", "1.2.3", "qvgo8", "bf16", "k_proj", "Inkling-2-Mini"):
        assert not any(f"'{literal}" in line for line in warned), (literal, result.stderr)


@pytest.mark.parametrize("palette", ["default", "conservative", "ledger-leaf"])
def test_numeric_code_spans_do_not_warn_outside_tufte_palettes(
    repo: Path, tmp_path: Path, palette: str
) -> None:
    result = _lint_text(repo, tmp_path, palette)
    assert result.returncode == 0, result.stderr
    assert "numeric-code" not in result.stderr, result.stderr


def test_lint_accepts_semantic_classes_and_the_real_minus(repo: Path, tmp_path: Path) -> None:
    text = """---
title: "Class probe"
palette: {palette}
---

## Classes {{#classes desc="Every semantic class."}}

[Gain]{{.gain}}, [loss −3.1]{{.loss}}, [verdict]{{.verdict-pass}}, [verdict]{{.verdict-fail}},
[caveat]{{.caveat}}, and [label]{{.label}}.

::: {{.callout .verdict-fail title="Fail"}}

A failed verdict.

:::

::: {{.callout .caveat title="Caveat"}}

A condition.

:::
"""
    result = _lint_text(repo, tmp_path, "riso", text)
    assert result.returncode == 0, result.stderr
    assert "nc-lint: clean (no findings)." in result.stderr, result.stderr
    typo = _lint_text(repo, tmp_path, "riso", text.replace("{{.gain}}", "{{.gian}}"))
    assert "[unknown-class]" in typo.stderr and ".gian" in typo.stderr
