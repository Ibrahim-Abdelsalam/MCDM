"""Shared fixtures."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from app.core.data_generator import ALL_INDUSTRIES, generate_sheets


@pytest.fixture(autouse=True)
def matching_history_path(tmp_path, monkeypatch):
    """Keep solver-history writes out of the repository's shared history file during tests."""
    from app.core.matching import history

    path = tmp_path / "matching_history.jsonl"
    monkeypatch.setattr(history, "HISTORY_PATH", path)
    return path


@pytest.fixture(scope="session")
def standard_sheets():
    """The generated dataset of the platform: 15 suppliers and 5 buyers in one industry, seed 42."""
    return generate_sheets(seed=42)


@pytest.fixture(scope="session")
def platform_sheets():
    """A larger market for the solver tests, whose checks need many companies: 100 suppliers and 25 buyers in all industries."""
    return generate_sheets(seed=42, n_suppliers=100, n_buyers=25, industry=ALL_INDUSTRIES)
