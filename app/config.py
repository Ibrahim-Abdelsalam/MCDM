"""Shared configuration for the MCDM DSS application."""

from __future__ import annotations

from pathlib import Path


# ── Core constants ──────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
DEFAULT_VIKOR_V = 0.5
SCORE_MIN = 1
SCORE_MAX = 10

