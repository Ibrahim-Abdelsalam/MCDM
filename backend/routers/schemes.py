"""Weight scheme router for managing and persisting criteria weight profiles."""

from __future__ import annotations

from typing import Literal
from fastapi import APIRouter, HTTPException, Query, status

from app.core.criteria import CriteriaConfig
from app.core.weight_manager import WeightSchemeManager
from backend.schemas import WeightSchemeListResponse, WeightSchemeRecord

router = APIRouter(prefix="/api/weight-schemes", tags=["Weight Schemes"])

PROTECTED_SCHEMES = {"equal weights"}


def _ensure_default_schemes(manager: WeightSchemeManager, entity_type: str) -> None:
    """Ensure baseline schemes (e.g. Equal Weights) exist for the given entity type."""
    schemes = manager.list_schemes(entity_type)
    if not schemes:
        criteria_names = CriteriaConfig.get_criteria_names(entity_type)
        equal_weights = {c: 1.0 for c in criteria_names}
        try:
            manager.save_scheme(entity_type, "Equal Weights", equal_weights)
        except Exception:
            pass


@router.get("", response_model=WeightSchemeListResponse)
def list_weight_schemes(
    entity_type: Literal["supplier", "buyer"] = Query("supplier", description="Entity type: 'supplier' or 'buyer'")
) -> WeightSchemeListResponse:
    """List all saved criteria weight profiles for the active entity type."""
    manager = WeightSchemeManager()
    _ensure_default_schemes(manager, entity_type)

    scheme_names = manager.list_schemes(entity_type)
    records: list[WeightSchemeRecord] = []

    for name in scheme_names:
        norm_w = manager.load_scheme(entity_type, name)
        scheme_path = manager._find_scheme_file(entity_type, name)
        raw_rec = manager._load_scheme_file(scheme_path) if scheme_path else {}
        raw_w = {k: float(v) for k, v in raw_rec.get("weights", norm_w).items()}
        records.append(
            WeightSchemeRecord(
                scheme_name=name,
                entity_type=entity_type,
                weights=raw_w,
                normalized_weights=norm_w,
            )
        )

    return WeightSchemeListResponse(entity_type=entity_type, schemes=records)


@router.post("", response_model=WeightSchemeRecord, status_code=status.HTTP_201_CREATED)
def save_weight_scheme(payload: WeightSchemeRecord) -> WeightSchemeRecord:
    """Save or update a criteria weight profile. Default schemes are protected."""
    if payload.scheme_name.strip().lower() in PROTECTED_SCHEMES:
        raise HTTPException(status_code=400, detail=f"'{payload.scheme_name}' is a protected default profile and cannot be changed.")
    manager = WeightSchemeManager()
    try:
        manager.save_scheme(payload.entity_type, payload.scheme_name, payload.weights)
        payload.normalized_weights = manager.load_scheme(payload.entity_type, payload.scheme_name)
        return payload
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to save weight scheme: {exc}")


@router.delete("/{scheme_name:path}", status_code=status.HTTP_200_OK)
def delete_weight_scheme(
    scheme_name: str,
    entity_type: Literal["supplier", "buyer"] = Query("supplier", description="Entity type: 'supplier' or 'buyer'"),
) -> dict[str, str]:
    """Delete a saved weight scheme by name. Default schemes are protected."""
    if scheme_name.strip().lower() in PROTECTED_SCHEMES:
        raise HTTPException(status_code=400, detail=f"'{scheme_name}' is a protected default profile and cannot be deleted.")
    manager = WeightSchemeManager()
    try:
        manager.delete_scheme(entity_type, scheme_name)
        return {"status": "success", "message": f"Scheme '{scheme_name}' deleted."}
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to delete weight scheme: {exc}")
