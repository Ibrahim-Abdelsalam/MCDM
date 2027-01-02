"""API for the Gurobi matching and its run history."""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from app.core.gurobi_matching import history
from app.core.gurobi_matching.runner import run_matching
from backend.routers.generator import _get_cached_sheets
from backend.schemas import WorkbookSettings

router = APIRouter(prefix="/api/gurobi-matching", tags=["Gurobi Matching"])


class MatchingRequest(WorkbookSettings):
    """Ranges are checked inside the run, so an impossible setting is stored in the history as an error."""

    year: int = 2023
    industry: str | None = None
    omega: float = Field(0.5, allow_inf_nan=False)
    q_b: int | dict[str, int] | None = None
    q_s: int | dict[str, int] | None = None


class NoteRequest(BaseModel):
    note: str = Field(max_length=2000)


@router.post("/solve")
def solve_matching(request: MatchingRequest) -> dict:
    """Always returns the stored run. Check its status: solved or failed."""
    return run_matching(request.model_dump(), lambda: _get_cached_sheets(**request.workbook()))


@router.get("/history")
def list_history() -> dict:
    runs, unreadable = history.all_runs()
    return {"runs": [r["summary"] for r in runs], "unreadable_files": unreadable}


@router.get("/history/export")
def export_history() -> Response:
    """Every stored run in full, one JSON object per line."""
    runs, _ = history.all_runs()
    lines = "".join(json.dumps({k: v for k, v in r.items() if k != "summary"}, ensure_ascii=False) + "\n" for r in runs)
    return Response(lines, media_type="application/x-ndjson", headers={"Content-Disposition": 'attachment; filename="matching_history.jsonl"'})


def _load(run_id: str) -> dict:
    try:
        return history.load_run(run_id)
    except KeyError:
        raise HTTPException(404, f"There is no stored matching with the ID {run_id}.") from None
    except ValueError:
        raise HTTPException(500, f"The stored file of matching {run_id} is damaged and cannot be read.") from None


@router.get("/history/{run_id}")
def get_run(run_id: str) -> dict:
    return _load(run_id)


@router.put("/history/{run_id}/note")
def save_note(run_id: str, body: NoteRequest) -> dict:
    run = _load(run_id) | {"note": body.note.strip()}
    history.save_run(run)
    return run
