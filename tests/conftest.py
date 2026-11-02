"""Shared fixtures."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from app.core.data_generator import generate_sheets


@pytest.fixture(scope="session")
def platform_sheets():
    """The generated dataset for seed 42."""
    return generate_sheets(seed=42)
