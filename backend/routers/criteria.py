"""Criteria router for retrieving canonical supplier and buyer criteria."""

from __future__ import annotations

from typing import Literal
from fastapi import APIRouter, HTTPException, Query

from app.core.criteria import CriteriaConfig
from backend.schemas import CriteriaResponse, CriterionDef

router = APIRouter(prefix="/api/criteria", tags=["Criteria"])


@router.get("", response_model=CriteriaResponse)
def get_criteria(
    entity_type: Literal["supplier", "buyer"] = Query("supplier", description="Entity type: 'supplier' or 'buyer'")
) -> CriteriaResponse:
    """Retrieve canonical criteria definitions for supplier or buyer evaluation."""
    try:
        raw_criteria = CriteriaConfig.get_all_criteria(entity_type)
        criteria_list = [
            CriterionDef(name=name, type=str(meta.get("type", "benefit")).lower())  # type: ignore
            for name, meta in raw_criteria.items()
        ]
        return CriteriaResponse(entity_type=entity_type, criteria=criteria_list)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
