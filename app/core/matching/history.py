"""Append-only history of matching solves, stored in the repository so teammates see earlier cases after pulling."""

from __future__ import annotations

import json
import logging
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

DEFAULT_HISTORY_PATH = Path(__file__).resolve().parents[2] / "data" / "matching_history.jsonl"
HISTORY_PATH = Path(os.environ.get("MCDM_MATCHING_HISTORY", DEFAULT_HISTORY_PATH))
_LOCK = threading.Lock()


def record_solve(
    request: dict[str, Any],
    response: dict[str, Any],
    *,
    status: str,
    duration_ms: float,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Append one solve attempt to HISTORY_PATH and return the stored entry.

    status is "solved" when both 0-1 models succeeded, "partial" when only one did, and "unsolved" when neither did.
    """
    entry = {
        "id": uuid.uuid4().hex,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "status": status,
        "duration_ms": round(duration_ms, 2),
        "request": request,
        "response": response,
        "errors": {
            "model": response.get("model_error"),
            "no_stability": response.get("no_stability_error"),
        },
        "metadata": metadata or {},
    }
    line = json.dumps(entry, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    with _LOCK:
        HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
        with HISTORY_PATH.open("a", encoding="utf-8") as file:
            file.write(line + "\n")
    return entry


def read_history(limit: int | None = None) -> list[dict[str, Any]]:
    """Return stored entries newest first, optionally limited to the most recent ones."""
    if not HISTORY_PATH.exists():
        return []
    entries: list[dict[str, Any]] = []
    with _LOCK:
        with HISTORY_PATH.open("r", encoding="utf-8") as file:
            for line_number, line in enumerate(file, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    logger.warning("Skipping malformed matching history line %s", line_number)
    entries.reverse()
    return entries if limit is None else entries[:limit]
