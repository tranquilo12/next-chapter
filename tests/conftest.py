"""Shared pytest fixtures for the core next-chapter toolkit test suite."""
from __future__ import annotations

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PYTHON = REPO / ".venv/bin/python"


@pytest.fixture(scope="session")
def repo() -> Path:
    return REPO


@pytest.fixture(scope="session")
def python() -> Path:
    assert PYTHON.is_file(), f"missing {PYTHON}; run `uv sync`"
    return PYTHON
