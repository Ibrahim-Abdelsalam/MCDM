"""Matching router: companies' scores for each other by three ranking methods, and the stable matching they lead to.

The page works in two steps. /scores ranks every company's possible partners with TOPSIS, VIKOR and Fuzzy TOPSIS, so that the
user can compare the methods and choose one. /solve matches the market with the chosen method.
"""

from __future__ import annotations

import logging
import time
from collections import OrderedDict
from threading import Lock
from typing import Any, Literal

import numpy as np
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.ahp import AHPSolver
from app.core.data_generator import AHP_ORDER, DEFAULT_TFN_DELTA, YEARS
from app.core.exceptions import OptimizationSolverError
from app.core.matching import METHODS, MatchingInstance, MatchingResult, build_instance, gale_shapley, history as matching_history, method_agreement, solve_ip, yearly_scores
from app.core.matching.market import BUYER_PLACES, SUPPLIER_PLACES
from app.core.matching.scores import MIN_COMPANIES, YEAR_WEIGHTS, YearlyScores, qualified_companies
from app.core.workbook_inputs import expert_matrix
from backend.routers.generator import _get_cached_sheets, edited_sheets, scenario_industries
from backend.schemas import JUDGMENT_EDITS_FIELD, JudgmentEdit, WorkbookSettings

router = APIRouter(prefix="/api/matching", tags=["Matching"])
logger = logging.getLogger(__name__)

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
    solver: Literal["highs", "gurobi"] = Field("highs", description="MILP engine for the 0-1 model: HiGHS (SciPy) or Gurobi")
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
    # edited_sheets keeps the last edit for the same (expert, year), so the cache key must use that canonical mapping too
    latest_edits = {(e.expert_id, e.year): tuple(tuple(row) for row in e.matrix) for e in request.judgment_edits}
    edits = tuple(sorted((expert_id, year, matrix) for (expert_id, year), matrix in latest_edits.items()))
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

    The 0-1 model without the stability rule is solved too, to show what stability costs. Each 0-1 solve is independent:
    if one gives up, its error is returned and the other results are still returned. Every attempt is recorded in the
    shared matching history.
    """
    started = time.perf_counter()
    sheets, industry, scores = _market(request)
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

    model_result = None
    model_error = None
    try:
        model_result = solve_ip(market, solver=request.solver)
    except OptimizationSolverError as error:
        model_error = str(error)

    gs_buyers = gale_shapley(market, "buyers")
    gs_suppliers = gale_shapley(market, "suppliers")

    free_result = None
    no_stability_error = None
    try:
        free_result = solve_ip(market, stable=False, solver=request.solver)
    except OptimizationSolverError as error:
        no_stability_error = str(error)

    solved: dict[str, MatchingResult] = {}
    if model_result is not None:
        solved["model"] = model_result
    solved["gs_buyers"] = gs_buyers
    solved["gs_suppliers"] = gs_suppliers
    if free_result is not None:
        solved["no_stability"] = free_result

    total_pairs = int(market.acceptable.size)
    acceptable_pairs = int(market.acceptable.sum())
    response = {
        "method": request.method,
        "year": request.year,
        "years": list(scores.years),
        "industry": industry,
        "solver": request.solver,
        "buyers": [{"id": b, "places": q} for b, q in zip(market.buyers, market.buyer_places)],
        "suppliers": [{"id": s, "places": q} for s, q in zip(market.suppliers, market.supplier_places)],
        "total_pairs": total_pairs,
        "acceptable_pairs": acceptable_pairs,
        "refused_pairs": [{"buyer_id": market.buyers[b], "supplier_id": market.suppliers[s]} for b, s in zip(*np.nonzero(~market.acceptable))],
        "results": [_result(key, market, result) for key, result in solved.items()],
        # deferred acceptance gives each side its best stable matching, so when both agree there is no other
        "only_one_stable": bool((gs_buyers.matched == gs_suppliers.matched).all()),
        "model_error": model_error,
        "no_stability_error": no_stability_error,
    }
    if model_result is not None and free_result is not None:
        status = "solved"
    elif model_result is not None or free_result is not None:
        status = "partial"
    else:
        status = "unsolved"
    try:
        matching_history.record_solve(
            request.model_dump(mode="json"),
            response,
            status=status,
            duration_ms=(time.perf_counter() - started) * 1000,
            metadata={
                "solver": "HiGHS via scipy.optimize.milp" if request.solver == "highs" else "Gurobi via app.core.gurobi_runtime",
                "industry": industry,
                "judgment_edit_count": len(request.judgment_edits),
                "model_solved": model_result is not None,
                "no_stability_solved": free_result is not None,
            },
        )
    except OSError:
        logger.exception("Could not write the matching history")
    return response


@router.get("/history")
def matching_history_entries(limit: int = Query(100, ge=1, le=1000)) -> list[dict[str, Any]]:
    """The most recent matching solves, newest first, from the shared history file."""
    return matching_history.read_history(limit)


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
