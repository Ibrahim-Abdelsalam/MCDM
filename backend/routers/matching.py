"""Matching router: companies' scores for each other by three ranking methods, and the stable matching they lead to.

The page works in two steps. /scores ranks every company's possible partners with TOPSIS, VIKOR and Fuzzy TOPSIS, so that the
user can compare the methods and choose one. /solve matches the market with the chosen method.
"""

from __future__ import annotations

from collections import OrderedDict
from threading import Lock
from typing import Any, Literal

import numpy as np
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.ahp import AHPSolver
from app.core.data_generator import AHP_ORDER, DEFAULT_TFN_DELTA, YEARS
from app.core.exceptions import OptimizationSolverError
from app.core.matching import METHODS, MatchingInstance, MatchingResult, build_instance, gale_shapley, method_agreement, solve_ip, yearly_scores
from app.core.matching.market import BUYER_PLACES, SUPPLIER_PLACES
from app.core.matching.scores import MIN_COMPANIES, YEAR_WEIGHTS, YearlyScores, qualified_companies
from app.core.workbook_inputs import expert_matrix
from backend.routers.generator import _get_cached_sheets, edited_sheets, scenario_industries
from backend.schemas import JUDGMENT_EDITS_FIELD, JudgmentEdit, WorkbookSettings

router = APIRouter(prefix="/api/matching", tags=["Matching"])

FIRST_YEAR = min(YEARS) + len(YEAR_WEIGHTS) - 1   # the first year with enough years before it

_SCORES_CACHE: OrderedDict[tuple, YearlyScores] = OrderedDict()
_MAX_CACHED_SCORES = 12
_CACHE_LOCK = Lock()


class MarketRequest(WorkbookSettings):
    year: int = Field(max(YEARS), ge=FIRST_YEAR, le=max(YEARS), description="Matching year; the two years before it are scored too")
    industry: str | None = Field(None, description="Industry to match; the first one with enough companies when omitted")
    weight_source: Literal["fuzzy_ahp", "crisp_ahp"] = Field("fuzzy_ahp", description="Which of the companies' own criterion weights to rank with")
    year_weights: list[float] = Field(list(YEAR_WEIGHTS), min_length=len(YEAR_WEIGHTS), max_length=len(YEAR_WEIGHTS), description="Oldest year first; any scale")
    judgment_edits: list[JudgmentEdit] = JUDGMENT_EDITS_FIELD


class TerminatedPair(BaseModel):
    buyer_id: str
    supplier_id: str
    end_year: int = Field(..., ge=min(YEARS), le=max(YEARS))


class MatchRequest(MarketRequest):
    method: Literal["TOPSIS", "VIKOR", "FUZZY_TOPSIS"] = Field(..., description="The ranking method that gives both sides' satisfaction")
    buyer_places: int = Field(BUYER_PLACES, ge=0, le=500, description="Partners every buyer can take")
    supplier_places: int = Field(SUPPLIER_PLACES, ge=0, le=500, description="Partners every supplier can serve")
    company_places: dict[str, int] = Field(default_factory=dict, description="Companies with another number of places")
    omega: float = Field(0.5, ge=0.0, le=1.0, description="Weight of the buyers' satisfaction in the 0-1 model")
    terminated_pairs: list[TerminatedPair] | None = Field(None, description="Replaces the workbook's Terminated_Pairs when given")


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
    original = _get_cached_sheets(**request.workbook())
    industries = scenario_industries(original)
    enough = [row["industry"] for row in _industries(original, request.year) if row["can_match"]] if request.industry is None else []
    industry = request.industry or next(iter(enough + industries), "")
    if industry not in industries:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown industry '{industry}'. Industries with both suppliers and buyers in this workbook: {', '.join(industries) or 'none'}.",
        )
    sheets = edited_sheets(original, request.judgment_edits)
    edits = frozenset((e.expert_id, e.year, tuple(map(tuple, e.matrix))) for e in request.judgment_edits)
    key = (tuple(request.workbook().values()), request.year, industry, request.weight_source, edits)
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
    """The industries of a workbook, and which of them have enough companies to be matched in this year."""
    return _industries(_get_cached_sheets(seed, tfn_delta, n_suppliers, n_buyers, market_industry), year)


@router.post("/scores")
def score_market(request: MarketRequest) -> dict[str, Any]:
    """How every company scores its possible partners by each method, and how much the methods agree."""
    sheets, industry, scores = _market(request)
    try:
        satisfaction = {method: scores.satisfaction(method, request.year_weights) for method in METHODS}
        agreement = method_agreement(scores, request.year_weights)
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
        "agreement": [
            # no correlation exists when a company gives all partners the same score
            {k: (None if isinstance(x, float) and np.isnan(x) else round(x, 4) if isinstance(x, float) else x) for k, x in row.items()}
            for row in agreement.to_dict("records")
        ],
        "terminated_pairs": [
            {"buyer_id": r.buyer_id, "supplier_id": r.supplier_id, "end_year": int(r.end_year)}
            for r in sheets["Terminated_Pairs"].itertuples(index=False)
        ],
    }


def _result(key: str, market: MatchingInstance, result: MatchingResult) -> dict[str, Any]:
    """One matching for the page. A choice number counts the partners the company could still be matched with."""
    could = market.acceptable
    pairs = []
    for b, s in zip(*np.nonzero(result.matched)):
        pairs.append({
            "buyer_id": market.buyers[b],
            "supplier_id": market.suppliers[s],
            "u": round(float(market.u[b, s]), 6),
            "v": round(float(market.v[b, s]), 6),
            "weight": round(float(market.weight[b, s]), 6),
            "buyer_choice": int((could[b] & (market.buyer_rank[b] < market.buyer_rank[b, s])).sum()) + 1,
            "supplier_choice": int((could[:, s] & (market.supplier_rank[:, s] < market.supplier_rank[b, s])).sum()) + 1,
        })
    return {
        "key": key,
        "pairs": pairs,
        "buyer_total": round(result.buyer_total, 6),
        "supplier_total": round(result.supplier_total, 6),
        "objective": round(result.objective, 6),
        "blocking_pairs": [{"buyer_id": b, "supplier_id": s} for b, s in result.blocking],
    }


@router.post("/solve")
def match_market(request: MatchRequest) -> dict[str, Any]:
    """Match the market by the 0-1 model and by Gale-Shapley from both sides.

    The 0-1 model without the stability rule is solved too, to show what stability costs. If HiGHS cannot finish in time,
    model_error says so and the Gale-Shapley results are still returned.
    """
    sheets, _, scores = _market(request)
    known = {"buyer": set(sheets["Buyers"]["entity_id"]), "supplier": set(sheets["Suppliers"]["entity_id"])}
    unknown = sorted(set(request.company_places) - known["buyer"] - known["supplier"])
    if unknown:
        raise HTTPException(status_code=422, detail=f"Places given for unknown companies: {', '.join(unknown)}.")
    if any(q < 0 for q in request.company_places.values()):
        raise HTTPException(status_code=422, detail="A number of places cannot be negative.")

    terminated = sheets["Terminated_Pairs"]
    if request.terminated_pairs is not None:
        given = request.terminated_pairs
        for pair in given:
            if pair.buyer_id not in known["buyer"] or pair.supplier_id not in known["supplier"]:
                raise HTTPException(status_code=422, detail=f"Terminated pair {pair.buyer_id} and {pair.supplier_id}: no such buyer or supplier.")
        if len({(p.buyer_id, p.supplier_id) for p in given}) != len(given):
            raise HTTPException(status_code=422, detail="A Terminated pair is listed twice.")
        terminated = terminated.iloc[0:0].reindex(range(len(given)))
        for column in ("buyer_id", "supplier_id", "end_year"):
            terminated[column] = [getattr(p, column) for p in given]

    try:
        market = build_instance(
            scores,
            request.method,
            terminated,
            year_weights=request.year_weights,
            buyer_places={b: request.company_places.get(b, request.buyer_places) for b in scores.buyers},
            supplier_places={s: request.company_places.get(s, request.supplier_places) for s in scores.suppliers},
            omega=request.omega,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    results = {"gs_buyers": gale_shapley(market, "buyers"), "gs_suppliers": gale_shapley(market, "suppliers")}
    model_error = None
    try:
        results = {"model": solve_ip(market), **results, "no_stability": solve_ip(market, stable=False)}
    except OptimizationSolverError as error:
        model_error = str(error)

    return {
        "method": request.method,
        "year": request.year,
        "years": list(scores.years),
        "buyers": [{"id": b, "places": q} for b, q in zip(market.buyers, market.buyer_places)],
        "suppliers": [{"id": s, "places": q} for s, q in zip(market.suppliers, market.supplier_places)],
        "possible_pairs": int(market.acceptable.size),
        "refused_pairs": [{"buyer_id": market.buyers[b], "supplier_id": market.suppliers[s]} for b, s in zip(*np.nonzero(~market.acceptable))],
        "results": [_result(key, market, result) for key, result in results.items()],
        # deferred acceptance gives each side its best stable matching, so when both agree there is no other
        "only_one_stable": bool((results["gs_buyers"].matched == results["gs_suppliers"].matched).all()),
        "model_error": model_error,
    }


@router.get("/judgments")
def company_judgments(
    company_id: str = Query(..., description="The company whose five experts' matrices to return"),
    year: int = Query(max(YEARS), ge=min(YEARS), le=max(YEARS)),
    seed: int = Query(42, ge=0),
    tfn_delta: float = Query(DEFAULT_TFN_DELTA, ge=0.0, le=8.0),
    n_suppliers: int = Query(WorkbookSettings.model_fields["n_suppliers"].default),
    n_buyers: int = Query(WorkbookSettings.model_fields["n_buyers"].default),
    market_industry: str = Query(WorkbookSettings.model_fields["market_industry"].default),
) -> dict[str, Any]:
    """A company's experts and their matrices as generated, for editing."""
    sheets = _get_cached_sheets(seed=seed, tfn_delta=tfn_delta, n_suppliers=n_suppliers, n_buyers=n_buyers, market_industry=market_industry)
    experts = sheets["Experts"][sheets["Experts"]["company_id"] == company_id]
    if experts.empty:
        raise HTTPException(status_code=404, detail=f"{company_id} has no experts in this workbook.")
    criteria = AHP_ORDER[experts["entity_type"].iloc[0]]
    pairwise = sheets["AHP_Pairwise"]
    pairwise = pairwise[(pairwise["year"] == year) & pairwise["expert_id"].isin(experts["expert_id"])]
    if pairwise.empty:
        raise HTTPException(status_code=404, detail=f"{company_id} no longer operates in {year}.")
    rows = []
    for expert in experts.itertuples(index=False):
        matrix = expert_matrix(pairwise[pairwise["expert_id"] == expert.expert_id], criteria)
        rows.append({"expert_id": expert.expert_id, "role": expert.role, "matrix": matrix.tolist(), "cr": round(float(AHPSolver().analyze(matrix, criteria).cr), 4)})
    return {"company_id": company_id, "year": year, "judges": experts["entity_type"].iloc[0], "criteria": criteria, "experts": rows}
