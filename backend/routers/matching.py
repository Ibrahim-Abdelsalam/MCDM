"""Partner rankings router: each company's scores for potential partners on the other side."""

from __future__ import annotations

from collections import OrderedDict
from threading import Lock
from typing import Any, Literal

import numpy as np
from fastapi import APIRouter, HTTPException, Query
from pydantic import Field

from app.core.data_generator import DEFAULT_TFN_DELTA, YEARS
from app.core.matching import METHODS, YEAR_WEIGHTS, YearlyScores, qualified_companies, yearly_scores
from app.core.matching.scores import MIN_COMPANIES
from backend.routers.generator import _get_cached_sheets, scenario_industries
from backend.schemas import WorkbookSettings

router = APIRouter(prefix="/api/matching", tags=["Matching"])

FIRST_YEAR = min(YEARS) + len(YEAR_WEIGHTS) - 1   # the first year with enough years before it

_SCORES_CACHE: OrderedDict[tuple, YearlyScores] = OrderedDict()
_MAX_CACHED_SCORES = 12
_CACHE_LOCK = Lock()


class MarketRequest(WorkbookSettings):
    year: int = Field(max(YEARS), ge=FIRST_YEAR, le=max(YEARS), description="Target year; the two years before it are scored too")
    industry: str | None = Field(None, description="Industry to score; the first one with enough companies when omitted")
    weight_source: Literal["fuzzy_ahp", "crisp_ahp"] = Field("fuzzy_ahp", description="Which of the companies' own criterion weights to rank with")
    year_weights: list[float] = Field(list(YEAR_WEIGHTS), min_length=len(YEAR_WEIGHTS), max_length=len(YEAR_WEIGHTS), description="Oldest year first; any scale")


def _industries(sheets: dict[str, Any], year: int) -> list[dict[str, Any]]:
    """Every industry with both sides, its qualified companies in the year, and whether all scored years have enough of them."""
    years = range(year - len(YEAR_WEIGHTS) + 1, year + 1)
    found = []
    for name in scenario_industries(sheets):
        qualified = qualified_companies(sheets, name, years)
        found.append({
            "industry": name,
            "buyers": len(qualified[("buyer", year)]),
            "suppliers": len(qualified[("supplier", year)]),
            "can_match": all(len(companies) >= MIN_COMPANIES for companies in qualified.values()),
        })
    return found


def _market(request: MarketRequest) -> tuple[dict[str, Any], str, YearlyScores]:
    """The workbook, the industry and its scores; scores already computed for the same inputs are reused."""
    sheets = _get_cached_sheets(**request.workbook())
    industries = scenario_industries(sheets)
    enough = [row["industry"] for row in _industries(sheets, request.year) if row["can_match"]] if request.industry is None else []
    industry = request.industry or next(iter(enough + industries), "")
    if industry not in industries:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown industry '{industry}'. Industries with both suppliers and buyers in this workbook: {', '.join(industries) or 'none'}.",
        )
    key = (tuple(request.workbook().values()), request.year, industry, request.weight_source)
    with _CACHE_LOCK:
        scores = _SCORES_CACHE.get(key)
        if scores is not None:
            _SCORES_CACHE.move_to_end(key)
    if scores is None:
        try:
            scores = yearly_scores(sheets, request.year, industry, weight_source=request.weight_source)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        with _CACHE_LOCK:
            _SCORES_CACHE[key] = scores
            while len(_SCORES_CACHE) > _MAX_CACHED_SCORES:
                _SCORES_CACHE.popitem(last=False)
    return sheets, industry, scores


def _rounded(values: np.ndarray) -> list[list[float]]:
    return [[round(float(x), 6) for x in row] for row in values]


@router.get("/industries")
def matching_industries(
    year: int = Query(max(YEARS), ge=FIRST_YEAR, le=max(YEARS)),
    seed: int = Query(42, ge=0),
    tfn_delta: float = Query(DEFAULT_TFN_DELTA, ge=0.0, le=8.0),
    n_suppliers: int = Query(WorkbookSettings.model_fields["n_suppliers"].default),
    n_buyers: int = Query(WorkbookSettings.model_fields["n_buyers"].default),
    market_industry: str = Query(WorkbookSettings.model_fields["market_industry"].default),
) -> list[dict[str, Any]]:
    """The industries of a workbook, and which of them have enough companies to be scored in this year."""
    return _industries(_get_cached_sheets(seed, tfn_delta, n_suppliers, n_buyers, market_industry), year)


@router.post("/scores")
def score_market(request: MarketRequest) -> dict[str, Any]:
    """How every company scores its possible partners by each method."""
    sheets, industry, scores = _market(request)
    try:
        satisfaction = {method: scores.satisfaction(method, request.year_weights) for method in METHODS}
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    qualification = sheets["Qualification"].set_index(["entity_id", "year"])["is_qualified"]
    companies: dict[str, list[dict[str, Any]]] = {}
    excluded: list[dict[str, str]] = []
    for side, sheet, inside in (("buyer", "Buyers", scores.buyers), ("supplier", "Suppliers", scores.suppliers)):
        companies[side] = []
        for row in sheets[sheet][sheets[sheet]["industry"] == industry].itertuples(index=False):
            if row.entity_id not in inside:
                operating = (row.entity_id, request.year) in qualification.index
                excluded.append({"id": row.entity_id, "entity_type": side, "reason": "failed a qualification gate" if operating else "no longer operating"})
                continue
            companies[side].append({
                "id": row.entity_id,
                "company_size": row.company_size,
                "country": row.country,
                # years in which it failed a gate: they count as 0 in its partners' scores
                "failed_years": [t for t in scores.years if not bool(qualification[(row.entity_id, t)])],
            })

    return {
        "year": request.year,
        "years": list(scores.years),
        "industry": industry,
        "buyers": companies["buyer"],
        "suppliers": companies["supplier"],
        "excluded": excluded,
        "scores": {method: {"u": _rounded(u), "v": _rounded(v)} for method, (u, v) in satisfaction.items()},
    }
