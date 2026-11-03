"""Companies manager router for persisting and loading company evaluation profiles."""

from __future__ import annotations

from typing import Literal
from fastapi import APIRouter, HTTPException, Query, status

from app.core.company_manager import CompanyManager
from app.core.criteria import CriteriaConfig
from app.core.dataset_generator import DatasetGenerator
from backend.schemas import (
    CompanyListResponse,
    CompanyRecord,
    GenerateCompaniesRequest,
)

router = APIRouter(prefix="/api/companies", tags=["Companies"])


@router.get("", response_model=CompanyListResponse)
def list_companies(
    entity_type: Literal["supplier", "buyer"] = Query("supplier", description="Entity type: 'supplier' or 'buyer'")
) -> CompanyListResponse:
    """List all saved company evaluation records for the active entity type."""
    manager = CompanyManager()
    company_names = manager.list_companies(entity_type)
    records: list[CompanyRecord] = []

    for name in company_names:
        path = manager._find_company_file(entity_type, name)
        data = manager._load_company_file(path) if path else {}
        records.append(
            CompanyRecord(
                company_name=data.get("company_name", name),
                entity_type=entity_type,
                scores={k: float(v) for k, v in data.get("scores", {}).items()},
            )
        )

    return CompanyListResponse(entity_type=entity_type, companies=records)


@router.post("", response_model=CompanyRecord, status_code=status.HTTP_201_CREATED)
def save_company(payload: CompanyRecord) -> CompanyRecord:
    """Save or update a company record with criterion evaluation scores."""
    manager = CompanyManager()
    try:
        manager.add_company(payload.entity_type, payload.company_name, payload.scores)
        return payload
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to save company: {exc}")


@router.delete("/{company_name:path}", status_code=status.HTTP_200_OK)
def delete_company(
    company_name: str,
    entity_type: Literal["supplier", "buyer"] = Query("supplier", description="Entity type: 'supplier' or 'buyer'"),
) -> dict[str, str]:
    """Delete a company record by name."""
    manager = CompanyManager()
    try:
        manager.remove_company(entity_type, company_name)
        return {"status": "success", "message": f"Company '{company_name}' deleted."}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to delete company: {exc}")


@router.post("/generate", response_model=CompanyListResponse)
def generate_synthetic_companies(payload: GenerateCompaniesRequest) -> CompanyListResponse:
    """Generate synthetic companies with randomized scores across the canonical criteria."""
    generator = DatasetGenerator()
    manager = CompanyManager()

    # DatasetGenerator requires n between 10 and 10000; if user requests < 10, generate 10 and take count
    gen_n = max(10, payload.count)
    df = generator.generate(payload.entity_type, n=gen_n, seed=payload.seed)
    df_sliced = df.head(payload.count)

    criteria_names = CriteriaConfig.get_criteria_names(payload.entity_type)
    generated: list[CompanyRecord] = []

    for _, row in df_sliced.iterrows():
        comp_id = str(row["ID"])
        scores = {c: round(float(row[c]), 2) for c in criteria_names if c in row}

        if payload.persist:
            try:
                manager.add_company(payload.entity_type, comp_id, scores)
            except Exception:
                pass

        generated.append(
            CompanyRecord(
                company_name=comp_id,
                entity_type=payload.entity_type,
                scores=scores,
            )
        )

    return CompanyListResponse(
        entity_type=payload.entity_type,
        companies=generated,
        seed_used=payload.seed,
    )
