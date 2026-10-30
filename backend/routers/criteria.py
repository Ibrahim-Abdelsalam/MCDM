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


@router.post("", response_model=CriteriaResponse)
def add_criterion_endpoint(
    criterion: CriterionDef,
    entity_type: Literal["supplier", "buyer"] = Query("supplier", description="Entity type: 'supplier' or 'buyer'")
) -> CriteriaResponse:
    """Add a new criterion for the specified entity type."""
    try:
        CriteriaConfig.add_criterion(entity_type, criterion.name.strip(), criterion.type)
        return get_criteria(entity_type)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/{criterion_name}", response_model=CriteriaResponse)
def delete_criterion_endpoint(
    criterion_name: str,
    entity_type: Literal["supplier", "buyer"] = Query("supplier", description="Entity type: 'supplier' or 'buyer'")
) -> CriteriaResponse:
    """Delete a criterion for the specified entity type."""
    try:
        CriteriaConfig.delete_criterion(entity_type, criterion_name.strip())
        return get_criteria(entity_type)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.put("/{criterion_name}", response_model=CriteriaResponse)
def update_criterion_endpoint(
    criterion_name: str,
    criterion: CriterionDef,
    entity_type: Literal["supplier", "buyer"] = Query("supplier", description="Entity type: 'supplier' or 'buyer'")
) -> CriteriaResponse:
    """Update an existing criterion's name or type."""
    try:
        CriteriaConfig.update_criterion(entity_type, criterion_name.strip(), criterion.name.strip(), criterion.type)
        return get_criteria(entity_type)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
