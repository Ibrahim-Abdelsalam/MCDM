"""Every matching run, solved or failed, stored as one JSON file with its inputs, result and metadata."""

from __future__ import annotations

import json
import os
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path

HISTORY_DIR = Path(__file__).resolve().parents[2] / "data" / "matching_runs"
SCHEMA_VERSION = 1
_RUN_ID = re.compile(r"\d{8}T\d{6}Z-[0-9a-f]{6}")


def new_run_id(now: datetime | None = None) -> str:
    return f"{now or datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{secrets.token_hex(3)}"


def save_run(run: dict) -> None:
    """Write to a temporary file first, so an interrupted save never leaves a half-written run."""
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    target = HISTORY_DIR / f"{run['id']}.json"
    temporary = target.with_suffix(f".{secrets.token_hex(3)}.tmp")
    temporary.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(temporary, target)


def load_run(run_id: str) -> dict:
    if not _RUN_ID.fullmatch(run_id):
        raise KeyError(run_id)
    try:
        return json.loads((HISTORY_DIR / f"{run_id}.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise KeyError(run_id) from None


def all_runs() -> tuple[list[dict], list[str]]:
    """Runs from newest to oldest, and the names of any files that could not be read."""
    runs, unreadable = [], []
    for path in sorted(HISTORY_DIR.glob("*.json"), reverse=True):
        try:
            run = json.loads(path.read_text(encoding="utf-8"))
            runs.append(run | {"summary": summarize(run)})
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            unreadable.append(path.name)
    runs.sort(key=lambda r: r["created_at"], reverse=True)
    return runs, unreadable


def summarize(run: dict) -> dict:
    """The few fields the side panel lists."""
    result, error = run.get("result") or {}, run.get("error") or {}
    return {
        "id": run["id"], "created_at": run["created_at"], "status": run["status"], "request": run["request"],
        "Z": result.get("Z"), "matched_pairs": len(result["pairs"]) if result else None,
        "error_stage": error.get("stage"), "error_message": error.get("message"),
        "total_seconds": run["timing"]["total_seconds"], "note": run.get("note", ""),
    }
