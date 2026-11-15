"""Solve router for running individual MCDM ranking solvers."""

from __future__ import annotations

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException

from app.core.ahp import AHPSolver
from app.core.data_generator import AHP_ORDER, EXPERT_INDUSTRIES, YEARS
from app.core.fuzzy_ahp import FuzzyAHPSolver
from app.core.fuzzy_topsis import FuzzyTOPSISSolver
from app.core.topsis import TOPSISSolver
from app.core.vikor import VIKORSolver
from backend.routers.generator import _get_cached_sheets
from backend.schemas import (
    CriterionDef,
    DatasetRankedRow,
    DatasetSolveRequest,
    DatasetSolveResponse,
    RankedAlternative,
    SkippedContextInfo,
    SolveRequest,
    SolveResponse,
)

router = APIRouter(prefix="/api/solve", tags=["Solve"])


def _extract_crisp_weights(
    weights: dict[str, float | list[float]],
    criteria_names: list[str],
) -> dict[str, float]:
    """Convert scalar or TFN weights to normalized non-negative crisp weights."""
    crisp: dict[str, float] = {}
    for c in criteria_names:
        if c not in weights:
            raise ValueError(f"Weight missing for criterion '{c}'.")
        v = weights[c]
        val = float(v[1] if isinstance(v, (list, tuple)) else v)
        if not np.isfinite(val) or val < 0:
            raise ValueError(f"Weight for criterion '{c}' must be finite and >= 0 (got {val}).")
        crisp[c] = val
    total = sum(crisp.values())
    if total <= 0:
        raise ValueError("Weights must have a positive sum.")
    return {c: val / total for c, val in crisp.items()}


def _solve_scores_df(
    method: str,
    scores_df: pd.DataFrame,
    criteria_names: list[str],
    criteria_types: dict[str, str],
    weights: dict[str, float | list[float]],
    vikor_v: float,
    include_fuzzy_raw_scores: bool = False,
) -> tuple[list[dict], dict]:
    """Run TOPSIS, FUZZY_TOPSIS, or VIKOR on one decision matrix DataFrame."""
    scores_df = scores_df.reset_index(drop=True)
    id_to_idx = {str(scores_df.loc[i, "ID"]): int(i) for i in scores_df.index}

    if method == "TOPSIS":
        solver = TOPSISSolver()
        weights_crisp = _extract_crisp_weights(weights, criteria_names)
        res_df = solver.solve(weights_crisp, scores_df, criteria_types=criteria_types)

        raw_matrix = scores_df[criteria_names].to_numpy(dtype=float)
        w_arr = np.array([weights_crisp[c] for c in criteria_names], dtype=float)
        norm_factors = np.sqrt(np.sum(raw_matrix**2, axis=0))
        norm_factors[norm_factors == 0] = 1.0
        v_mat = (raw_matrix / norm_factors) * w_arr

        ideal = np.zeros(len(criteria_names))
        anti_ideal = np.zeros(len(criteria_names))
        for j, c in enumerate(criteria_names):
            if criteria_types.get(c, "benefit") == "benefit":
                ideal[j] = float(np.max(v_mat[:, j]))
                anti_ideal[j] = float(np.min(v_mat[:, j]))
            else:
                ideal[j] = float(np.min(v_mat[:, j]))
                anti_ideal[j] = float(np.max(v_mat[:, j]))

        d_plus = np.sqrt(np.sum((v_mat - ideal) ** 2, axis=1))
        d_minus = np.sqrt(np.sum((v_mat - anti_ideal) ** 2, axis=1))

        rows = []
        for _, r in res_df.iterrows():
            alt_id = str(r["ID"])
            idx = id_to_idx[alt_id]
            rows.append(
                {
                    "id": alt_id,
                    "score": round(float(r["TOPSIS_Score"]), 6),
                    "rank": int(r["TOPSIS_Rank"]),
                    "raw_scores": {c: float(scores_df.loc[idx, c]) for c in criteria_names},
                    "intermediates": {
                        "d_plus": round(float(d_plus[idx]), 6),
                        "d_minus": round(float(d_minus[idx]), 6),
                    },
                }
            )
        meta = {
            "ideal_solution": {c: round(float(ideal[j]), 6) for j, c in enumerate(criteria_names)},
            "anti_ideal_solution": {c: round(float(anti_ideal[j]), 6) for j, c in enumerate(criteria_names)},
        }
        return rows, meta

    if method == "FUZZY_TOPSIS":
        solver = FuzzyTOPSISSolver()
        detailed_res = solver.solve_detailed(
            scores_df=scores_df,
            weights=weights,
            criteria_types=criteria_types,
            fuzzify_scalars=True,
        )
        res_df = detailed_res.result_df
        rows = []
        for i, r in res_df.iterrows():
            alt_id = str(r["ID"])
            row_dict: dict = {
                "id": alt_id,
                "score": round(float(r["Fuzzy_TOPSIS_Score"]), 6),
                "rank": int(r["Fuzzy_TOPSIS_Rank"]),
                "intermediates": {
                    "d_plus": round(float(detailed_res.d_plus[i]), 6),
                    "d_minus": round(float(detailed_res.d_minus[i]), 6),
                },
            }
            if include_fuzzy_raw_scores:
                idx = id_to_idx[alt_id]
                row_dict["raw_scores"] = {c: float(scores_df.loc[idx, c]) for c in criteria_names}
            rows.append(row_dict)

        meta = {
            "fpis": [[round(float(x), 4) for x in detailed_res.fpis[j]] for j in range(len(criteria_names))],
            "fnis": [[round(float(x), 4) for x in detailed_res.fnis[j]] for j in range(len(criteria_names))],
        }
        return rows, meta

    # VIKOR
    solver = VIKORSolver()
    weights_crisp = _extract_crisp_weights(weights, criteria_names)
    res_df = solver.solve(
        weights_crisp,
        scores_df,
        v=vikor_v,
        criteria_types=criteria_types,
    )
    rows = []
    for _, r in res_df.iterrows():
        alt_id = str(r["ID"])
        idx = id_to_idx[alt_id]
        rows.append(
            {
                "id": alt_id,
                "score": round(float(r["VIKOR_Score"]), 6),
                "rank": int(r["VIKOR_Rank"]),
                "raw_scores": {c: float(scores_df.loc[idx, c]) for c in criteria_names},
                "intermediates": {
                    "S": round(float(r["VIKOR_S"]), 6),
                    "R": round(float(r["VIKOR_R"]), 6),
                    "Q": round(float(r["VIKOR_Q"]), 6),
                },
            }
        )

    compromise = solver.compromise_solution(res_df)
    meta = {
        "v_parameter": vikor_v,
        "compromise_solution": compromise,
        "best_worst": {
            c: {
                "direction": criteria_types.get(c, "benefit"),
                "min": float(scores_df[c].min()),
                "max": float(scores_df[c].max()),
            }
            for c in criteria_names
        },
    }
    return rows, meta


def _derive_context_weights(
    pw_df: pd.DataFrame,
    experts_df: pd.DataFrame,
    entity_type: str,
    crits_order: list[str],
    year: int,
    industry: str | None,
    weight_source: str,
    tfn_delta: float,
) -> dict[str, float]:
    """Derive normalized crisp AHP or Fuzzy AHP weights from the workbook's expert panel."""
    exp_mask = experts_df["entity_type"] == entity_type
    if industry is not None:
        exp_mask = exp_mask & (experts_df["industry"] == industry)
    expert_ids = set(experts_df.loc[exp_mask, "expert_id"])

    pw_sub = pw_df[(pw_df["year"] == year) & pw_df["expert_id"].isin(expert_ids)]
    if pw_sub.empty:
        raise ValueError(f"No AHP expert pairwise matrices found for ({entity_type}, {year}, {industry or 'ALL'}).")

    idx_map = {c: i for i, c in enumerate(crits_order)}
    n_crits = len(crits_order)
    expert_matrices: list[np.ndarray] = []
    for _, grp in pw_sub.groupby("expert_id", sort=False):
        mat = np.ones((n_crits, n_crits), dtype=float)
        for r in grp.itertuples(index=False):
            i, j = idx_map[r.criterion_i], idx_map[r.criterion_j]
            mat[i, j] = float(r.comparison_value)
            mat[j, i] = 1.0 / float(r.comparison_value)
        expert_matrices.append(mat)

    combined_crisp = AHPSolver.aggregate_expert_matrices(expert_matrices)
    ahp_res = AHPSolver().analyze(combined_crisp, crits_order)
    if weight_source == "crisp_ahp":
        return {c: float(ahp_res.weights[c]) for c in crits_order}

    fuzzy_res = FuzzyAHPSolver().analyze(ahp_res, tfn_delta, expert_matrices)
    return {c: float(fuzzy_res.weights[c]) for c in crits_order}


@router.post("", response_model=SolveResponse)
def solve_mcdm(request: SolveRequest) -> SolveResponse:
    """Execute a single MCDM method on the decision matrix and weights."""
    criteria_names = [c.name for c in request.criteria]
    criteria_types = {c.name: c.type for c in request.criteria}

    alt_rows = []
    for alt in request.alternatives:
        row = {"ID": alt.id}
        for c in criteria_names:
            val = alt.scores[c]
            if isinstance(val, (int, float)):
                row[c] = float(val)
            elif isinstance(val, list):
                row[c] = tuple(float(x) for x in val)
            else:
                row[c] = str(val)
        alt_rows.append(row)

    scores_df = pd.DataFrame(alt_rows)

    try:
        rows, intermediates = _solve_scores_df(
            method=request.method,
            scores_df=scores_df,
            criteria_names=criteria_names,
            criteria_types=criteria_types,
            weights=request.weights,
            vikor_v=request.vikor_v,
            include_fuzzy_raw_scores=False,
        )
        return SolveResponse(
            method=request.method,
            rankings=[RankedAlternative(**r) for r in rows],
            intermediates=intermediates,
        )
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/dataset", response_model=DatasetSolveResponse)
def solve_dataset_mcdm(request: DatasetSolveRequest) -> DatasetSolveResponse:
    """Rank all qualified suppliers or buyers across year and industry contexts.

    Each year is strictly isolated in its own decision matrix so normalization
    and ideal solutions never mix data across years.
    """
    entity = request.entity_type
    crits_order = AHP_ORDER[entity]

    sheets = _get_cached_sheets(
        seed=request.seed,
        tfn_delta=request.tfn_delta,
        n_suppliers=request.n_suppliers,
        n_buyers=request.n_buyers,
    )

    crit_sheet = sheets["Criteria"]
    crit_sub = crit_sheet[crit_sheet["entity_type"] == entity].set_index("criterion")
    criteria_defs: list[CriterionDef] = []
    criteria_types: dict[str, str] = {}
    for c_name in crits_order:
        direction_raw = str(crit_sub.loc[c_name, "direction"]).lower()
        c_type: str = "cost" if "cost" in direction_raw else "benefit"
        criteria_defs.append(CriterionDef(name=c_name, type="cost" if c_type == "cost" else "benefit"))
        criteria_types[c_name] = c_type

    entity_sheet = sheets["Suppliers" if entity == "supplier" else "Buyers"]
    entity_meta = {
        str(r.entity_id): {
            "industry": str(r.industry),
            "country": str(r.country),
            "company_size": str(r.company_size),
        }
        for r in entity_sheet.itertuples(index=False)
    }
    available_years = sorted(int(y) for y in YEARS)
    present_industries = {m["industry"] for m in entity_meta.values()}
    available_industries = [ind for ind in EXPERT_INDUSTRIES if ind in present_industries]
    for ind in sorted(present_industries):
        if ind not in available_industries:
            available_industries.append(ind)

    if request.year is not None and request.year not in available_years:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid year {request.year}. Available years: {available_years}.",
        )
    if request.industry is not None and request.industry not in available_industries:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown industry '{request.industry}'. Available industries: {available_industries}.",
        )

    prefix = "SUP" if entity == "supplier" else "BUY"
    qual_df = sheets["Qualification"]
    qual_pool = qual_df[qual_df["entity_id"].str.startswith(prefix)].copy()
    qual_pool["industry"] = qual_pool["entity_id"].map(lambda eid: entity_meta.get(str(eid), {}).get("industry", ""))

    ratings_df = sheets["Supplier_Ratings" if entity == "supplier" else "Buyer_Ratings"]
    experts_df = sheets["Experts"]
    pw_df = sheets["AHP_Pairwise"]

    target_years = [request.year] if request.year is not None else sorted(available_years, reverse=True)
    effective_scope = "per_industry" if request.industry is not None else request.scope

    all_rankings: list[DatasetRankedRow] = []
    weights_by_context: dict[str, dict[str, float]] = {}
    excluded_by_year: dict[int, int] = {}
    skipped_contexts: list[SkippedContextInfo] = []
    context_meta: dict[str, Any] = {}

    for yr in target_years:
        q_yr = qual_pool[qual_pool["year"] == yr]
        if request.industry is not None:
            q_yr = q_yr[q_yr["industry"] == request.industry]

        unqualified_count = int((~q_yr["is_qualified"]).sum())
        excluded_by_year[yr] = unqualified_count
        qualified_ids_yr = set(q_yr.loc[q_yr["is_qualified"], "entity_id"])

        r_yr = ratings_df[(ratings_df["year"] == yr) & ratings_df["entity_id"].isin(qualified_ids_yr)]
        if r_yr.empty:
            if request.industry is not None:
                skipped_contexts.append(
                    SkippedContextInfo(
                        year=yr,
                        industry=request.industry,
                        context=f"{yr} | {request.industry}",
                        qualified_count=len(qualified_ids_yr),
                        reason="Fewer than 2 qualified alternatives in context.",
                    )
                )
            continue

        pivoted_yr = (
            r_yr.pivot(index="entity_id", columns="criterion", values="raw_value")
            .reindex(columns=crits_order)
            .dropna(axis=0, how="any")
        )
        pivoted_yr["__industry"] = [entity_meta[str(eid)]["industry"] for eid in pivoted_yr.index]

        if effective_scope == "pool_wide":
            sub_contexts: list[tuple[str, str | None, pd.DataFrame]] = [
                (f"{yr} | All Industries", None, pivoted_yr)
            ]
        else:
            ind_list = [request.industry] if request.industry is not None else available_industries
            sub_contexts = [
                (f"{yr} | {ind}", ind, pivoted_yr[pivoted_yr["__industry"] == ind])
                for ind in ind_list
            ]

        for ctx_label, ctx_industry, ctx_frame in sub_contexts:
            m_count = len(ctx_frame)
            if m_count < 2:
                skipped_contexts.append(
                    SkippedContextInfo(
                        year=yr,
                        industry=ctx_industry or "All Industries",
                        context=ctx_label,
                        qualified_count=m_count,
                        reason=f"Skipped: only {m_count} qualified alternative(s); MCDM requires at least 2.",
                    )
                )
                continue

            ctx_weights_crisp = _derive_context_weights(
                pw_df=pw_df,
                experts_df=experts_df,
                entity_type=entity,
                crits_order=crits_order,
                year=yr,
                industry=ctx_industry,
                weight_source=request.weight_source,
                tfn_delta=request.tfn_delta,
            )
            ctx_weights_solver: dict[str, float | list[float]] = ctx_weights_crisp

            weights_by_context[ctx_label] = {c: round(float(ctx_weights_crisp[c]), 6) for c in crits_order}

            scores_df = ctx_frame[crits_order].copy().reset_index()
            scores_df = scores_df.rename(columns={"entity_id": "ID"})

            solved_rows, ctx_intermediates = _solve_scores_df(
                method=request.method,
                scores_df=scores_df,
                criteria_names=crits_order,
                criteria_types=criteria_types,
                weights=ctx_weights_solver,
                vikor_v=request.vikor_v,
                include_fuzzy_raw_scores=True,
            )
            context_meta[ctx_label] = ctx_intermediates

            for row in solved_rows:
                eid = row["id"]
                meta = entity_meta.get(eid, {})
                all_rankings.append(
                    DatasetRankedRow(
                        id=eid,
                        year=yr,
                        industry=meta.get("industry", ctx_industry or "Unknown"),
                        context=ctx_label,
                        country=meta.get("country"),
                        company_size=meta.get("company_size"),
                        score=row["score"],
                        rank=row["rank"],
                        raw_scores=row["raw_scores"],
                        intermediates=row["intermediates"],
                    )
                )

    if len(weights_by_context) == 1:
        weights_used = next(iter(weights_by_context.values()))
    elif weights_by_context:
        mean_w = {
            c: float(np.mean([w_map[c] for w_map in weights_by_context.values()]))
            for c in crits_order
        }
        s = sum(mean_w.values()) or 1.0
        weights_used = {c: round(mean_w[c] / s, 6) for c in crits_order}
    else:
        weights_used = {c: round(1.0 / len(crits_order), 6) for c in crits_order}

    return DatasetSolveResponse(
        method=request.method,
        entity_type=entity,
        seed=request.seed,
        year=request.year,
        industry=request.industry,
        scope=effective_scope,
        weight_source=request.weight_source,
        available_years=available_years,
        available_industries=available_industries,
        criteria=criteria_defs,
        weights_used=weights_used,
        weights_by_context=weights_by_context,
        rankings=all_rankings,
        excluded_unqualified_count=sum(excluded_by_year.values()),
        excluded_unqualified_by_year=excluded_by_year,
        skipped_contexts=skipped_contexts,
        total_qualified_rows=len(all_rankings),
        intermediates=context_meta,
    )
