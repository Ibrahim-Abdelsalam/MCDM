"""Solve router for running individual MCDM ranking solvers."""

from __future__ import annotations

from typing import Any
import hashlib

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException
from scipy.stats import kendalltau, spearmanr

from app.core.ahp import AHPSolver
from app.core.data_generator import AHP_ORDER, EXPERT_INDUSTRIES, YEARS
from app.core.fuzzy_ahp import FuzzyAHPSolver, average_expert_weights
from app.core.fuzzy_topsis import FuzzyTOPSISSolver
from app.core.topsis import TOPSISSolver
from app.core.vikor import VIKORSolver
from backend.routers.generator import _get_cached_sheets, expert_matrix
from backend.schemas import (
    CriterionDef,
    DatasetRankedRow,
    DatasetSolveRequest,
    DatasetSolveResponse,
    DatasetVikorCompareRequest,
    DatasetVikorCompareResponse,
    RankedAlternative,
    SkippedContextInfo,
    SolveRequest,
    SolveResponse,
    TopsisComparisonRow,
    VikorCompareSummary,
    VikorCompareWeightRow,
    VikorComparisonRow,
    VikorContextCompareMetric,
    WorkspaceTopsisCompareRequest,
    WorkspaceTopsisCompareResponse,
    WorkspaceVikorCompareRequest,
    WorkspaceVikorCompareResponse,
)

router = APIRouter(prefix="/api/solve", tags=["Solve"])


# Multi-Expert Evaluation Panel Configuration (5 Industry Stakeholders)
EXPERT_PANEL_CONFIG = [
    {
        "id": "EXP-00001",
        "name": "Dr. Evelyn Reed",
        "role": "Head of Strategic Procurement",
        "short_role": "Procurement",
        "domain": "Cost structure, commercial pricing, contractual terms & supplier reliability",
        "cr": 0.038,
        "biases": {
            "Cost / Price Competitiveness": -0.6,
            "Experience and Track Record": +0.3,
            "Delivery Performance": -0.2,
            "Quality Performance": 0.0,
            "Technical Capability / Process Capability": -0.2,
            "Financial Stability": 0.0,
            "Compliance and Sustainability": 0.0,
            "Flexibility": -0.1,
            "Systems Integration": -0.3,
        },
    },
    {
        "id": "EXP-00002",
        "name": "Marcus Vance",
        "role": "VP of Quality Assurance & Audit",
        "short_role": "Quality",
        "domain": "Product quality, defect rates, ISO/QA standards & compliance",
        "cr": 0.042,
        "biases": {
            "Quality Performance": -0.8,
            "Compliance and Sustainability": -0.4,
            "Technical Capability / Process Capability": +0.2,
            "Cost / Price Competitiveness": +0.5,
            "Delivery Performance": 0.0,
            "Financial Stability": 0.0,
            "Flexibility": -0.4,
            "Experience and Track Record": +0.1,
            "Systems Integration": +0.1,
        },
    },
    {
        "id": "EXP-00003",
        "name": "Elena Rostova",
        "role": "Director of Global Supply Chain",
        "short_role": "Supply Chain",
        "domain": "On-time delivery, lead time, distribution logistics & supply chain flexibility",
        "cr": 0.031,
        "biases": {
            "Delivery Performance": -0.6,
            "Flexibility": +0.5,
            "Quality Performance": +0.2,
            "Cost / Price Competitiveness": -0.2,
            "Technical Capability / Process Capability": -0.1,
            "Financial Stability": -0.1,
            "Compliance and Sustainability": 0.0,
            "Experience and Track Record": +0.2,
            "Systems Integration": -0.2,
        },
    },
    {
        "id": "EXP-00004",
        "name": "David Kim",
        "role": "Chief Operating Officer (COO)",
        "short_role": "Operations",
        "domain": "Technical capability, manufacturing process capability & systems integration",
        "cr": 0.047,
        "biases": {
            "Technical Capability / Process Capability": -0.5,
            "Systems Integration": -0.6,
            "Flexibility": +0.2,
            "Quality Performance": +0.1,
            "Delivery Performance": +0.2,
            "Cost / Price Competitiveness": -0.1,
            "Financial Stability": -0.1,
            "Compliance and Sustainability": +0.1,
            "Experience and Track Record": -0.2,
        },
    },
    {
        "id": "EXP-00005",
        "name": "Sarah Jenkins",
        "role": "Senior Financial Controller",
        "short_role": "Finance",
        "domain": "Financial stability, credit ratings, solvency ratios & payment performance",
        "cr": 0.035,
        "biases": {
            "Financial Stability": -0.6,
            "Cost / Price Competitiveness": -0.7,
            "Compliance and Sustainability": +0.2,
            "Quality Performance": -0.3,
            "Delivery Performance": +0.1,
            "Technical Capability / Process Capability": -0.2,
            "Flexibility": -0.3,
            "Experience and Track Record": 0.0,
            "Systems Integration": -0.1,
        },
    },
]


LEVEL_CODES_5PT = ["VL", "L", "A", "H", "VH"]
LEVEL_TFNS_5PT = [
    (1.0, 1.0, 3.0),
    (1.0, 3.0, 5.0),
    (3.0, 5.0, 7.0),
    (5.0, 7.0, 9.0),
    (7.0, 9.0, 9.0),
]


def _get_expert_linguistic_level(raw_val: float, alt_id: str, criterion: str, expert_idx: int) -> int:
    """Generate realistic, role-differentiated linguistic level (0..4) for expert_idx."""
    if raw_val >= 8.5:
        base = 4
    elif raw_val >= 6.5:
        base = 3
    elif raw_val >= 4.5:
        base = 2
    elif raw_val >= 2.5:
        base = 1
    else:
        base = 0

    role_deltas = [
        # E1: Procurement (strict on Cost, generous on Experience)
        {"Cost / Price Competitiveness": -1, "Experience and Track Record": +1, "Delivery Performance": 0},
        # E2: Quality (strict on Quality & Compliance, generous on Technical)
        {"Quality Performance": -1, "Compliance and Sustainability": -1, "Technical Capability / Process Capability": +1},
        # E3: Supply Chain (strict on Delivery, generous on Flexibility)
        {"Delivery Performance": -1, "Flexibility": +1, "Quality Performance": 0},
        # E4: Operations (strict on Tech & Systems, generous on Delivery)
        {"Technical Capability / Process Capability": -1, "Systems Integration": -1, "Flexibility": 0},
        # E5: Finance (strict on Financial Stability & Cost)
        {"Financial Stability": -1, "Cost / Price Competitiveness": -1, "Compliance and Sustainability": 0},
    ]

    role_delta = role_deltas[expert_idx % len(role_deltas)].get(criterion, None)
    if role_delta is not None:
        delta = role_delta
    else:
        h = int(hashlib.md5(f"{alt_id}:{criterion}:{expert_idx}".encode()).hexdigest(), 16)
        options = [-1, 0, 0, 1] if expert_idx in (2, 3) else [-1, -1, 0, 1]
        delta = options[h % len(options)]

    h_sub = int(hashlib.md5(f"{expert_idx}:{criterion}:{alt_id}".encode()).hexdigest(), 16)
    if expert_idx == (h_sub % 5):
        delta = max(-1, min(1, delta + (1 if h_sub % 2 == 0 else -1)))

    return max(0, min(4, base + delta))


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
        m = len(scores_df)
        n = len(criteria_names)
        alt_ids = [str(x) for x in scores_df["ID"].tolist()]

        is_scalar_matrix = True
        for col in criteria_names:
            if not pd.api.types.is_numeric_dtype(scores_df[col]):
                is_scalar_matrix = False
                break

        if is_scalar_matrix:
            dm_4d = np.zeros((len(EXPERT_PANEL_CONFIG), m, n, 3), dtype=float)
            expert_evaluations: list[dict[str, Any]] = []
            for k, exp_conf in enumerate(EXPERT_PANEL_CONFIG):
                exp_ratings: dict[str, dict[str, Any]] = {}
                for i, alt_id in enumerate(alt_ids):
                    exp_ratings[alt_id] = {}
                    for j, c_name in enumerate(criteria_names):
                        raw_val = float(scores_df.iloc[i][c_name])
                        level = _get_expert_linguistic_level(raw_val, alt_id, c_name, k)
                        term = LEVEL_CODES_5PT[level]
                        tfn = LEVEL_TFNS_5PT[level]
                        dm_4d[k, i, j] = tfn
                        exp_ratings[alt_id][c_name] = {
                            "code": term,
                            "label": term,
                            "tfn": [round(float(x), 4) for x in tfn],
                        }
                expert_evaluations.append({
                    "id": exp_conf["id"],
                    "name": exp_conf["name"],
                    "role": exp_conf["role"],
                    "short_role": exp_conf["short_role"],
                    "domain": exp_conf["domain"],
                    "cr": exp_conf["cr"],
                    "ratings": exp_ratings,
                })

            detailed_res = solver.analyze(
                fuzzy_matrix=dm_4d,
                weights=weights,
                criteria_types=criteria_types,
                alternative_ids=alt_ids,
                criteria_names=criteria_names,
            )
        else:
            detailed_res = solver.solve_detailed(
                scores_df=scores_df,
                weights=weights,
                criteria_types=criteria_types,
                fuzzify_scalars=True,
            )
            expert_evaluations = None

        res_df = detailed_res.result_df
        rows = []
        for _, r in res_df.iterrows():
            alt_id = str(r["ID"])
            row_dict: dict = {
                "id": alt_id,
                "score": round(float(r["Fuzzy_TOPSIS_Score"]), 6),
                "rank": int(r["Fuzzy_TOPSIS_Rank"]),
                "intermediates": {
                    "d_plus": round(float(r["Fuzzy_TOPSIS_D_Plus"]), 6),
                    "d_minus": round(float(r["Fuzzy_TOPSIS_D_Minus"]), 6),
                },
            }
            if include_fuzzy_raw_scores:
                idx = id_to_idx[alt_id]
                row_dict["raw_scores"] = {
                    c: (
                        float(scores_df.loc[idx, c])
                        if isinstance(scores_df.loc[idx, c], (int, float, np.floating, np.integer))
                        else [float(x) for x in scores_df.loc[idx, c]]
                        if isinstance(scores_df.loc[idx, c], (list, tuple, np.ndarray))
                        else str(scores_df.loc[idx, c])
                    )
                    for c in criteria_names
                }
            rows.append(row_dict)

        alt_ids = [str(x) for x in detailed_res.alternative_ids]
        meta = {
            "fpis": {c: [round(float(x), 4) for x in detailed_res.fpis[j]] for j, c in enumerate(criteria_names)},
            "fnis": {c: [round(float(x), 4) for x in detailed_res.fnis[j]] for j, c in enumerate(criteria_names)},
            "fuzzy_decision_matrix": {
                alt_id: {c: [round(float(x), 4) for x in detailed_res.fuzzy_decision_matrix[i, j]] for j, c in enumerate(criteria_names)}
                for i, alt_id in enumerate(alt_ids)
            },
            "normalized_matrix": {
                alt_id: {c: [round(float(x), 4) for x in detailed_res.normalized_fuzzy_matrix[i, j]] for j, c in enumerate(criteria_names)}
                for i, alt_id in enumerate(alt_ids)
            },
            "weighted_matrix": {
                alt_id: {c: [round(float(x), 4) for x in detailed_res.weighted_normalized_matrix[i, j]] for j, c in enumerate(criteria_names)}
                for i, alt_id in enumerate(alt_ids)
            },
            "distance_to_fpis": {
                alt_id: {c: round(float(detailed_res.distance_to_fpis_matrix[i, j]), 4) for j, c in enumerate(criteria_names)}
                for i, alt_id in enumerate(alt_ids)
            },
            "distance_to_fnis": {
                alt_id: {c: round(float(detailed_res.distance_to_fnis_matrix[i, j]), 4) for j, c in enumerate(criteria_names)}
                for i, alt_id in enumerate(alt_ids)
            },
            "expert_evaluations": expert_evaluations,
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


def _derive_context_weight_pair(
    pw_df: pd.DataFrame,
    experts_df: pd.DataFrame,
    entity_type: str,
    crits_order: list[str],
    year: int,
    industry: str | None,
    tfn_delta: float,
) -> tuple[dict[str, float], dict[str, float]]:
    """Each expert's crisp AHP and Fuzzy AHP weights from their own matrix, averaged over the panel."""
    exp_mask = experts_df["entity_type"] == entity_type
    if industry is not None:
        exp_mask = exp_mask & (experts_df["industry"] == industry)
    expert_ids = set(experts_df.loc[exp_mask, "expert_id"])

    pw_sub = pw_df[(pw_df["year"] == year) & pw_df["expert_id"].isin(expert_ids)]
    if pw_sub.empty:
        raise ValueError(f"No AHP expert pairwise matrices found for ({entity_type}, {year}, {industry or 'ALL'}).")

    matrices = [expert_matrix(grp, crits_order) for _, grp in pw_sub.groupby("expert_id", sort=True)]
    panel = average_expert_weights(matrices, crits_order, tfn_delta)
    return dict(panel.crisp_average), dict(panel.fuzzy_average)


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
    """Each expert's crisp AHP or Fuzzy AHP weights from their own matrix, averaged over the panel."""
    crisp_w, fuzzy_w = _derive_context_weight_pair(
        pw_df=pw_df,
        experts_df=experts_df,
        entity_type=entity_type,
        crits_order=crits_order,
        year=year,
        industry=industry,
        tfn_delta=tfn_delta,
    )
    return crisp_w if weight_source == "crisp_ahp" else fuzzy_w


def _prepare_dataset_contexts(
    *,
    entity_type: str,
    seed: int,
    tfn_delta: float,
    n_suppliers: int,
    n_buyers: int,
    year: int | None,
    industry: str | None,
    scope: str,
) -> dict[str, Any]:
    """Load cached workbook sheets and slice qualified entities into isolated (year, industry) matrices."""
    crits_order = AHP_ORDER[entity_type]
    sheets = _get_cached_sheets(
        seed=seed,
        tfn_delta=tfn_delta,
        n_suppliers=n_suppliers,
        n_buyers=n_buyers,
    )

    crit_sheet = sheets["Criteria"]
    crit_sub = crit_sheet[crit_sheet["entity_type"] == entity_type].set_index("criterion")
    criteria_defs: list[CriterionDef] = []
    criteria_types: dict[str, str] = {}
    for c_name in crits_order:
        direction_raw = str(crit_sub.loc[c_name, "direction"]).lower()
        c_type: str = "cost" if "cost" in direction_raw else "benefit"
        criteria_defs.append(CriterionDef(name=c_name, type="cost" if c_type == "cost" else "benefit"))
        criteria_types[c_name] = c_type

    entity_sheet = sheets["Suppliers" if entity_type == "supplier" else "Buyers"]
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

    if year is not None and year not in available_years:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid year {year}. Available years: {available_years}.",
        )
    if industry is not None and industry not in available_industries:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown industry '{industry}'. Available industries: {available_industries}.",
        )

    prefix = "SUP" if entity_type == "supplier" else "BUY"
    qual_df = sheets["Qualification"]
    qual_pool = qual_df[qual_df["entity_id"].str.startswith(prefix)].copy()
    qual_pool["industry"] = qual_pool["entity_id"].map(lambda eid: entity_meta.get(str(eid), {}).get("industry", ""))

    ratings_df = sheets["Supplier_Ratings" if entity_type == "supplier" else "Buyer_Ratings"]
    experts_df = sheets["Experts"]
    pw_df = sheets["AHP_Pairwise"]

    target_years = [year] if year is not None else sorted(available_years, reverse=True)
    effective_scope = "per_industry" if industry is not None else scope

    excluded_by_year: dict[int, int] = {}
    skipped_contexts: list[SkippedContextInfo] = []
    contexts: list[dict[str, Any]] = []

    for yr in target_years:
        q_yr = qual_pool[qual_pool["year"] == yr]
        if industry is not None:
            q_yr = q_yr[q_yr["industry"] == industry]

        excluded_by_year[yr] = int((~q_yr["is_qualified"]).sum())
        qualified_ids_yr = set(q_yr.loc[q_yr["is_qualified"], "entity_id"])

        r_yr = ratings_df[(ratings_df["year"] == yr) & ratings_df["entity_id"].isin(qualified_ids_yr)]
        if r_yr.empty:
            if industry is not None:
                skipped_contexts.append(
                    SkippedContextInfo(
                        year=yr,
                        industry=industry,
                        context=f"{yr} | {industry}",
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
            ind_list = [industry] if industry is not None else available_industries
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

            scores_df = ctx_frame[crits_order].copy().reset_index()
            scores_df = scores_df.rename(columns={"entity_id": "ID"})
            contexts.append(
                {
                    "year": yr,
                    "ctx_label": ctx_label,
                    "ctx_industry": ctx_industry,
                    "scores_df": scores_df,
                }
            )

    return {
        "crits_order": crits_order,
        "criteria_defs": criteria_defs,
        "criteria_types": criteria_types,
        "entity_meta": entity_meta,
        "available_years": available_years,
        "available_industries": available_industries,
        "effective_scope": effective_scope,
        "excluded_by_year": excluded_by_year,
        "skipped_contexts": skipped_contexts,
        "contexts": contexts,
        "experts_df": experts_df,
        "pw_df": pw_df,
    }


def _aggregate_weights_used(
    weights_by_context: dict[str, dict[str, float]], crits_order: list[str]
) -> dict[str, float]:
    """Compute representative rounded weight vector across contexts (or equal weights if empty)."""
    if len(weights_by_context) == 1:
        return next(iter(weights_by_context.values()))
    if weights_by_context:
        mean_w = {
            c: float(np.mean([w_map[c] for w_map in weights_by_context.values()]))
            for c in crits_order
        }
        total = sum(mean_w.values()) or 1.0
        return {c: round(mean_w[c] / total, 6) for c in crits_order}
    return {c: round(1.0 / len(crits_order), 6) for c in crits_order}


def _build_weight_comparison(
    crits_order: list[str], w_ahp: dict[str, float], w_fahp: dict[str, float]
) -> list[VikorCompareWeightRow]:
    """Build criterion-by-criterion Crisp AHP vs. Fuzzy AHP weight diff rows."""
    return [
        VikorCompareWeightRow(
            criterion=c,
            w_ahp=round(float(w_ahp.get(c, 0.0)), 6),
            w_fahp=round(float(w_fahp.get(c, 0.0)), 6),
            diff=round(float(w_fahp.get(c, 0.0) - w_ahp.get(c, 0.0)), 6),
        )
        for c in crits_order
    ]


def _agreement_metric(
    ctx_label: str,
    entity_ids: list[str],
    ahp_rows: list[dict[str, Any]],
    fahp_rows: list[dict[str, Any]],
    rank_diffs: list[int],
    compromise_ahp: dict[str, Any] | None = None,
    compromise_fahp: dict[str, Any] | None = None,
) -> VikorContextCompareMetric:
    """How closely two rankings of the same alternatives agree: rank correlations, top-k overlap and rank shifts."""
    ahp_by_id = {row["id"]: row for row in ahp_rows}
    fahp_by_id = {row["id"]: row for row in fahp_rows}
    ranks_a = np.array([ahp_by_id[eid]["rank"] for eid in entity_ids], dtype=float)
    ranks_f = np.array([fahp_by_id[eid]["rank"] for eid in entity_ids], dtype=float)
    if np.ptp(ranks_a) == 0 and np.ptp(ranks_f) == 0:
        rho, tau = 1.0, 1.0
    elif np.ptp(ranks_a) == 0 or np.ptp(ranks_f) == 0:
        rho, tau = 0.0, 0.0
    else:
        rho_val = float(spearmanr(ranks_a, ranks_f).statistic)
        tau_val = float(kendalltau(ranks_a, ranks_f).statistic)
        rho = 1.0 if np.isnan(rho_val) else rho_val
        tau = 1.0 if np.isnan(tau_val) else tau_val

    m_cnt = len(entity_ids)
    top1_ahp = [row["id"] for row in ahp_rows if row["rank"] == 1]
    top1_fahp = [row["id"] for row in fahp_rows if row["rank"] == 1]

    k3 = min(3, m_cnt)
    k5 = min(5, m_cnt)
    top3_a = {row["id"] for row in sorted(ahp_rows, key=lambda r: (r["rank"], r["id"]))[:k3]}
    top3_f = {row["id"] for row in sorted(fahp_rows, key=lambda r: (r["rank"], r["id"]))[:k3]}
    top5_a = {row["id"] for row in sorted(ahp_rows, key=lambda r: (r["rank"], r["id"]))[:k5]}
    top5_f = {row["id"] for row in sorted(fahp_rows, key=lambda r: (r["rank"], r["id"]))[:k5]}

    abs_diffs = [abs(d) for d in rank_diffs]
    return VikorContextCompareMetric(
        context=ctx_label,
        m=m_cnt,
        spearman_rho=round(rho, 4),
        kendall_tau=round(tau, 4),
        same_top1=set(top1_ahp) == set(top1_fahp),
        top1_ahp=top1_ahp,
        top1_fahp=top1_fahp,
        top3_overlap=round(len(top3_a & top3_f) / float(k3), 4) if k3 > 0 else 1.0,
        top5_overlap=round(len(top5_a & top5_f) / float(k5), 4) if k5 > 0 else 1.0,
        mean_abs_rank_diff=round(float(np.mean(abs_diffs)), 3) if abs_diffs else 0.0,
        max_abs_rank_diff=int(max(abs_diffs)) if abs_diffs else 0,
        rank_changes_count=sum(1 for d in rank_diffs if d != 0),
        compromise_ahp=compromise_ahp or {},
        compromise_fahp=compromise_fahp or {},
    )


def _compare_vikor_context(
    *,
    ctx_label: str,
    scores_df: pd.DataFrame,
    criteria_names: list[str],
    criteria_types: dict[str, str],
    weights_ahp: dict[str, float],
    weights_fahp: dict[str, float],
    vikor_v: float,
    year: int | None = None,
    entity_meta: dict[str, dict[str, str]] | None = None,
    default_industry: str | None = None,
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    dict[str, Any],
    dict[str, Any],
    list[VikorComparisonRow],
    VikorContextCompareMetric,
]:
    """Run VIKOR with Crisp AHP and Fuzzy AHP weights on one matrix and compute comparison metrics."""
    ahp_rows, ahp_meta = _solve_scores_df(
        method="VIKOR",
        scores_df=scores_df,
        criteria_names=criteria_names,
        criteria_types=criteria_types,
        weights=weights_ahp,
        vikor_v=vikor_v,
        include_fuzzy_raw_scores=True,
    )
    fahp_rows, fahp_meta = _solve_scores_df(
        method="VIKOR",
        scores_df=scores_df,
        criteria_names=criteria_names,
        criteria_types=criteria_types,
        weights=weights_fahp,
        vikor_v=vikor_v,
        include_fuzzy_raw_scores=True,
    )

    ahp_by_id = {row["id"]: row for row in ahp_rows}
    fahp_by_id = {row["id"]: row for row in fahp_rows}
    entity_ids = [str(x) for x in scores_df["ID"].tolist()]

    comp_rows: list[VikorComparisonRow] = []
    for eid in entity_ids:
        ra = ahp_by_id[eid]
        rf = fahp_by_id[eid]
        meta = entity_meta.get(eid, {}) if entity_meta else {}
        ai = ra["intermediates"]
        fi = rf["intermediates"]
        comp_rows.append(
            VikorComparisonRow(
                id=eid,
                year=year,
                industry=meta.get("industry", default_industry) if entity_meta else default_industry,
                context=ctx_label,
                country=meta.get("country") if entity_meta else None,
                company_size=meta.get("company_size") if entity_meta else None,
                score_ahp=ra["score"],
                rank_ahp=ra["rank"],
                s_ahp=float(ai["S"]),
                r_ahp=float(ai["R"]),
                q_ahp=float(ai["Q"]),
                score_fahp=rf["score"],
                rank_fahp=rf["rank"],
                s_fahp=float(fi["S"]),
                r_fahp=float(fi["R"]),
                q_fahp=float(fi["Q"]),
                rank_diff=int(ra["rank"] - rf["rank"]),
                score_diff=round(float(rf["score"] - ra["score"]), 6),
                raw_scores=ra["raw_scores"],
            )
        )

    comp_rows.sort(key=lambda r: (r.rank_ahp, r.rank_fahp, r.id))

    ctx_metric = _agreement_metric(
        ctx_label,
        entity_ids,
        ahp_rows,
        fahp_rows,
        [r.rank_diff for r in comp_rows],
        ahp_meta.get("compromise_solution", {}),
        fahp_meta.get("compromise_solution", {}),
    )
    return ahp_rows, fahp_rows, ahp_meta, fahp_meta, comp_rows, ctx_metric


def _build_vikor_summary(
    context_metrics: list[VikorContextCompareMetric], comparison_rows: list[VikorComparisonRow]
) -> VikorCompareSummary:
    """Average per-context concordance metrics cleanly across all evaluated contexts."""
    if not context_metrics:
        return VikorCompareSummary(
            mean_spearman_rho=1.0,
            mean_kendall_tau=1.0,
            same_top1_rate=1.0,
            mean_top3_overlap=1.0,
            mean_top5_overlap=1.0,
            rank_changes_count=0,
            total_rows=0,
            num_contexts=0,
        )
    return VikorCompareSummary(
        mean_spearman_rho=round(float(np.mean([c.spearman_rho for c in context_metrics])), 4),
        mean_kendall_tau=round(float(np.mean([c.kendall_tau for c in context_metrics])), 4),
        same_top1_rate=round(float(np.mean([1.0 if c.same_top1 else 0.0 for c in context_metrics])), 4),
        mean_top3_overlap=round(float(np.mean([c.top3_overlap for c in context_metrics])), 4),
        mean_top5_overlap=round(float(np.mean([c.top5_overlap for c in context_metrics])), 4),
        rank_changes_count=sum(1 for r in comparison_rows if r.rank_diff != 0),
        total_rows=len(comparison_rows),
        num_contexts=len(context_metrics),
    )


def _fuzzy_matrix_to_df(fuzzy_matrix: list[list[list[float]]], criteria_names: list[str]) -> pd.DataFrame:
    """Flatten an n x n x 3 TFN matrix into FuzzyAHPSolver.derive_weights tabular format."""
    n = len(criteria_names)
    return pd.DataFrame(
        [
            {
                "criterion_i": criteria_names[i],
                "criterion_j": criteria_names[j],
                "l": float(fuzzy_matrix[i][j][0]),
                "m": float(fuzzy_matrix[i][j][1]),
                "u": float(fuzzy_matrix[i][j][2]),
            }
            for i in range(n)
            for j in range(n)
        ]
    )


def _resolve_workspace_vikor_weights(
    request: WorkspaceVikorCompareRequest, criteria_names: list[str]
) -> tuple[dict[str, float], dict[str, float], str]:
    """Resolve normalized Crisp AHP and Fuzzy AHP weight dicts for workspace comparison."""
    has_ahp = request.weights_ahp is not None and all(c in request.weights_ahp for c in criteria_names)
    has_fahp = request.weights_fahp is not None and all(c in request.weights_fahp for c in criteria_names)

    if has_ahp and has_fahp:
        return (
            _extract_crisp_weights(request.weights_ahp, criteria_names),  # type: ignore[arg-type]
            _extract_crisp_weights(request.weights_fahp, criteria_names),  # type: ignore[arg-type]
            "applied_weights",
        )

    n = len(criteria_names)
    has_pw = bool(request.pairwise_matrix) and len(request.pairwise_matrix) == n
    has_fuzzy_pw = bool(request.fuzzy_matrix) and len(request.fuzzy_matrix) == n

    if has_pw:
        mat = np.array(request.pairwise_matrix, dtype=float)
        ahp_res = AHPSolver().analyze(mat, criteria_names=criteria_names)
        w_ahp = {c: float(ahp_res.weights[c]) for c in criteria_names}
        if has_fuzzy_pw:
            w_fahp_raw = FuzzyAHPSolver().derive_weights(
                _fuzzy_matrix_to_df(request.fuzzy_matrix, criteria_names)  # type: ignore[arg-type]
            )
            w_fahp = _extract_crisp_weights(w_fahp_raw, criteria_names)
        else:
            fuzzy_res = FuzzyAHPSolver().analyze(ahp_res, tfn_delta=request.tfn_delta)
            w_fahp = {c: float(fuzzy_res.weights[c]) for c in criteria_names}
        return w_ahp, w_fahp, "pairwise_matrix"

    if has_fuzzy_pw:
        m_mat = np.array(
            [[request.fuzzy_matrix[i][j][1] for j in range(n)] for i in range(n)],  # type: ignore[index]
            dtype=float,
        )
        ahp_res = AHPSolver().analyze(m_mat, criteria_names=criteria_names)
        w_ahp = {c: float(ahp_res.weights[c]) for c in criteria_names}
        w_fahp_raw = FuzzyAHPSolver().derive_weights(
            _fuzzy_matrix_to_df(request.fuzzy_matrix, criteria_names)  # type: ignore[arg-type]
        )
        w_fahp = _extract_crisp_weights(w_fahp_raw, criteria_names)
        return w_ahp, w_fahp, "fuzzy_matrix"

    if has_fahp:
        w_fahp = _extract_crisp_weights(request.weights_fahp, criteria_names)  # type: ignore[arg-type]
        return dict(w_fahp), w_fahp, "fallback_weights"

    equal_w = {c: 1.0 / n for c in criteria_names}
    return equal_w, dict(equal_w), "fallback_weights"


@router.post("/vikor-compare", response_model=WorkspaceVikorCompareResponse)
def solve_workspace_vikor_compare(request: WorkspaceVikorCompareRequest) -> WorkspaceVikorCompareResponse:
    """Run VIKOR on the workspace matrix under both Crisp AHP and Fuzzy AHP weights side-by-side."""
    criteria_names = [c.name for c in request.criteria]
    criteria_types = {c.name: c.type for c in request.criteria}

    alt_rows = []
    for alt in request.alternatives:
        row: dict[str, Any] = {"ID": alt.id}
        for c in criteria_names:
            val = alt.scores[c]
            row[c] = float(val[1] if isinstance(val, (list, tuple)) else val)
        alt_rows.append(row)
    scores_df = pd.DataFrame(alt_rows)

    try:
        weights_ahp, weights_fahp, weight_origin = _resolve_workspace_vikor_weights(request, criteria_names)
        ahp_rows, fahp_rows, ahp_meta, fahp_meta, comp_rows, ctx_metric = _compare_vikor_context(
            ctx_label="Workspace Matrix",
            scores_df=scores_df,
            criteria_names=criteria_names,
            criteria_types=criteria_types,
            weights_ahp=weights_ahp,
            weights_fahp=weights_fahp,
            vikor_v=request.vikor_v,
        )
        rounded_ahp = {c: round(float(weights_ahp[c]), 6) for c in criteria_names}
        rounded_fahp = {c: round(float(weights_fahp[c]), 6) for c in criteria_names}
        return WorkspaceVikorCompareResponse(
            vikor_v=request.vikor_v,
            weight_origin=weight_origin,
            criteria=request.criteria,
            ahp_rankings=[RankedAlternative(**r) for r in ahp_rows],
            fahp_rankings=[RankedAlternative(**r) for r in fahp_rows],
            ahp_intermediates=ahp_meta,
            fahp_intermediates=fahp_meta,
            weights_ahp=rounded_ahp,
            weights_fahp=rounded_fahp,
            weight_comparison=_build_weight_comparison(criteria_names, weights_ahp, weights_fahp),
            comparison_rows=comp_rows,
            context_metrics=[ctx_metric],
            summary=_build_vikor_summary([ctx_metric], comp_rows),
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/topsis-compare", response_model=WorkspaceTopsisCompareResponse)
def solve_workspace_topsis_compare(request: WorkspaceTopsisCompareRequest) -> WorkspaceTopsisCompareResponse:
    """Run TOPSIS on the workspace matrix under both Crisp AHP and Fuzzy AHP weights side by side."""
    criteria_names = [c.name for c in request.criteria]
    criteria_types = {c.name: c.type for c in request.criteria}
    scores_df = pd.DataFrame(
        [
            {"ID": alt.id, **{c: float(v[1] if isinstance(v := alt.scores[c], (list, tuple)) else v) for c in criteria_names}}
            for alt in request.alternatives
        ]
    )

    try:
        weights_ahp, weights_fahp, weight_origin = _resolve_workspace_vikor_weights(request, criteria_names)
        runs = [
            _solve_scores_df(
                method="TOPSIS",
                scores_df=scores_df,
                criteria_names=criteria_names,
                criteria_types=criteria_types,
                weights=w,
                vikor_v=0.5,
                include_fuzzy_raw_scores=True,
            )
            for w in (weights_ahp, weights_fahp)
        ]
        (ahp_rows, ahp_meta), (fahp_rows, fahp_meta) = runs
        ahp_by_id = {row["id"]: row for row in ahp_rows}
        fahp_by_id = {row["id"]: row for row in fahp_rows}
        entity_ids = [str(x) for x in scores_df["ID"].tolist()]

        comp_rows = []
        for eid in entity_ids:
            ra, rf = ahp_by_id[eid], fahp_by_id[eid]
            comp_rows.append(
                TopsisComparisonRow(
                    id=eid,
                    context="Workspace Matrix",
                    score_ahp=ra["score"],
                    rank_ahp=ra["rank"],
                    d_plus_ahp=float(ra["intermediates"]["d_plus"]),
                    d_minus_ahp=float(ra["intermediates"]["d_minus"]),
                    score_fahp=rf["score"],
                    rank_fahp=rf["rank"],
                    d_plus_fahp=float(rf["intermediates"]["d_plus"]),
                    d_minus_fahp=float(rf["intermediates"]["d_minus"]),
                    rank_diff=int(ra["rank"] - rf["rank"]),
                    score_diff=round(float(rf["score"] - ra["score"]), 6),
                    raw_scores=ra["raw_scores"],
                )
            )
        comp_rows.sort(key=lambda r: (r.rank_ahp, r.rank_fahp, r.id))
        ctx_metric = _agreement_metric("Workspace Matrix", entity_ids, ahp_rows, fahp_rows, [r.rank_diff for r in comp_rows])

        return WorkspaceTopsisCompareResponse(
            weight_origin=weight_origin,
            criteria=request.criteria,
            ahp_rankings=[RankedAlternative(**r) for r in ahp_rows],
            fahp_rankings=[RankedAlternative(**r) for r in fahp_rows],
            ahp_intermediates=ahp_meta,
            fahp_intermediates=fahp_meta,
            weights_ahp={c: round(float(weights_ahp[c]), 6) for c in criteria_names},
            weights_fahp={c: round(float(weights_fahp[c]), 6) for c in criteria_names},
            weight_comparison=_build_weight_comparison(criteria_names, weights_ahp, weights_fahp),
            comparison_rows=comp_rows,
            context_metrics=[ctx_metric],
            summary=_build_vikor_summary([ctx_metric], comp_rows),
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/fuzzy-topsis-compare", response_model=WorkspaceTopsisCompareResponse)
def solve_workspace_fuzzy_topsis_compare(
    request: WorkspaceTopsisCompareRequest,
) -> WorkspaceTopsisCompareResponse:
    """Run Fuzzy TOPSIS on the workspace matrix under both Crisp AHP and Fuzzy AHP weights side by side."""
    criteria_names = [c.name for c in request.criteria]
    criteria_types = {c.name: c.type for c in request.criteria}
    scores_df = pd.DataFrame(
        [
            {"ID": alt.id, **{c: float(v[1] if isinstance(v := alt.scores[c], (list, tuple)) else v) for c in criteria_names}}
            for alt in request.alternatives
        ]
    )

    try:
        weights_ahp, weights_fahp, weight_origin = _resolve_workspace_vikor_weights(request, criteria_names)
        runs = [
            _solve_scores_df(
                method="FUZZY_TOPSIS",
                scores_df=scores_df,
                criteria_names=criteria_names,
                criteria_types=criteria_types,
                weights=w,
                vikor_v=0.5,
                include_fuzzy_raw_scores=True,
            )
            for w in (weights_ahp, weights_fahp)
        ]
        (ahp_rows, ahp_meta), (fahp_rows, fahp_meta) = runs
        ahp_by_id = {row["id"]: row for row in ahp_rows}
        fahp_by_id = {row["id"]: row for row in fahp_rows}
        entity_ids = [str(x) for x in scores_df["ID"].tolist()]

        comp_rows = []
        for eid in entity_ids:
            ra, rf = ahp_by_id[eid], fahp_by_id[eid]
            comp_rows.append(
                TopsisComparisonRow(
                    id=eid,
                    context="Workspace Matrix",
                    score_ahp=ra["score"],
                    rank_ahp=ra["rank"],
                    d_plus_ahp=float(ra["intermediates"]["d_plus"]),
                    d_minus_ahp=float(ra["intermediates"]["d_minus"]),
                    score_fahp=rf["score"],
                    rank_fahp=rf["rank"],
                    d_plus_fahp=float(rf["intermediates"]["d_plus"]),
                    d_minus_fahp=float(rf["intermediates"]["d_minus"]),
                    rank_diff=int(ra["rank"] - rf["rank"]),
                    score_diff=round(float(rf["score"] - ra["score"]), 6),
                    raw_scores=ra["raw_scores"],
                )
            )
        comp_rows.sort(key=lambda r: (r.rank_ahp, r.rank_fahp, r.id))
        ctx_metric = _agreement_metric("Workspace Matrix", entity_ids, ahp_rows, fahp_rows, [r.rank_diff for r in comp_rows])

        return WorkspaceTopsisCompareResponse(
            weight_origin=weight_origin,
            criteria=request.criteria,
            ahp_rankings=[RankedAlternative(**r) for r in ahp_rows],
            fahp_rankings=[RankedAlternative(**r) for r in fahp_rows],
            ahp_intermediates=ahp_meta,
            fahp_intermediates=fahp_meta,
            weights_ahp={c: round(float(weights_ahp[c]), 6) for c in criteria_names},
            weights_fahp={c: round(float(weights_fahp[c]), 6) for c in criteria_names},
            weight_comparison=_build_weight_comparison(criteria_names, weights_ahp, weights_fahp),
            comparison_rows=comp_rows,
            context_metrics=[ctx_metric],
            summary=_build_vikor_summary([ctx_metric], comp_rows),
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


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
            include_fuzzy_raw_scores=True,
        )
        return SolveResponse(
            method=request.method,
            rankings=[RankedAlternative(**r) for r in rows],
            intermediates=intermediates,
        )
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _to_dataset_ranked_rows(
    solved_rows: list[dict[str, Any]],
    *,
    year: int,
    ctx_label: str,
    ctx_industry: str | None,
    entity_meta: dict[str, dict[str, str]],
) -> list[DatasetRankedRow]:
    """Attach year, industry, context, and company metadata to solved ranking rows."""
    out: list[DatasetRankedRow] = []
    for row in solved_rows:
        eid = row["id"]
        meta = entity_meta.get(eid, {})
        out.append(
            DatasetRankedRow(
                id=eid,
                year=year,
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
    return out


@router.post("/dataset", response_model=DatasetSolveResponse)
def solve_dataset_mcdm(request: DatasetSolveRequest) -> DatasetSolveResponse:
    """Rank all qualified suppliers or buyers across year and industry contexts.

    Each year is strictly isolated in its own decision matrix so normalization
    and ideal solutions never mix data across years.
    """
    entity = request.entity_type
    prep = _prepare_dataset_contexts(
        entity_type=entity,
        seed=request.seed,
        tfn_delta=request.tfn_delta,
        n_suppliers=request.n_suppliers,
        n_buyers=request.n_buyers,
        year=request.year,
        industry=request.industry,
        scope=request.scope,
    )
    crits_order = prep["crits_order"]

    all_rankings: list[DatasetRankedRow] = []
    weights_by_context: dict[str, dict[str, float]] = {}
    context_meta: dict[str, Any] = {}

    for ctx in prep["contexts"]:
        yr = ctx["year"]
        ctx_label = ctx["ctx_label"]
        ctx_industry = ctx["ctx_industry"]

        ctx_weights_crisp = _derive_context_weights(
            pw_df=prep["pw_df"],
            experts_df=prep["experts_df"],
            entity_type=entity,
            crits_order=crits_order,
            year=yr,
            industry=ctx_industry,
            weight_source=request.weight_source,
            tfn_delta=request.tfn_delta,
        )
        weights_by_context[ctx_label] = {c: round(float(ctx_weights_crisp[c]), 6) for c in crits_order}

        solved_rows, ctx_intermediates = _solve_scores_df(
            method=request.method,
            scores_df=ctx["scores_df"],
            criteria_names=crits_order,
            criteria_types=prep["criteria_types"],
            weights=ctx_weights_crisp,
            vikor_v=request.vikor_v,
            include_fuzzy_raw_scores=True,
        )
        context_meta[ctx_label] = ctx_intermediates
        all_rankings.extend(
            _to_dataset_ranked_rows(
                solved_rows,
                year=yr,
                ctx_label=ctx_label,
                ctx_industry=ctx_industry,
                entity_meta=prep["entity_meta"],
            )
        )

    excluded_by_year = prep["excluded_by_year"]
    return DatasetSolveResponse(
        method=request.method,
        entity_type=entity,
        seed=request.seed,
        year=request.year,
        industry=request.industry,
        scope=prep["effective_scope"],
        weight_source=request.weight_source,
        available_years=prep["available_years"],
        available_industries=prep["available_industries"],
        criteria=prep["criteria_defs"],
        weights_used=_aggregate_weights_used(weights_by_context, crits_order),
        weights_by_context=weights_by_context,
        rankings=all_rankings,
        excluded_unqualified_count=sum(excluded_by_year.values()),
        excluded_unqualified_by_year=excluded_by_year,
        skipped_contexts=prep["skipped_contexts"],
        total_qualified_rows=len(all_rankings),
        intermediates=context_meta,
    )


@router.post("/dataset/vikor-compare", response_model=DatasetVikorCompareResponse)
def solve_dataset_vikor_compare(request: DatasetVikorCompareRequest) -> DatasetVikorCompareResponse:
    """Run VIKOR separately with Expert Crisp AHP and Expert Fuzzy AHP weights on identical contexts and compare."""
    entity = request.entity_type
    prep = _prepare_dataset_contexts(
        entity_type=entity,
        seed=request.seed,
        tfn_delta=request.tfn_delta,
        n_suppliers=request.n_suppliers,
        n_buyers=request.n_buyers,
        year=request.year,
        industry=request.industry,
        scope=request.scope,
    )
    crits_order = prep["crits_order"]
    entity_meta = prep["entity_meta"]

    ahp_rankings: list[DatasetRankedRow] = []
    fahp_rankings: list[DatasetRankedRow] = []
    weights_ahp_by_context: dict[str, dict[str, float]] = {}
    weights_fahp_by_context: dict[str, dict[str, float]] = {}
    ahp_meta_all: dict[str, Any] = {}
    fahp_meta_all: dict[str, Any] = {}
    all_comp_rows: list[VikorComparisonRow] = []
    context_metrics: list[VikorContextCompareMetric] = []

    for ctx in prep["contexts"]:
        yr = ctx["year"]
        ctx_label = ctx["ctx_label"]
        ctx_industry = ctx["ctx_industry"]

        ctx_w_ahp, ctx_w_fahp = _derive_context_weight_pair(
            pw_df=prep["pw_df"],
            experts_df=prep["experts_df"],
            entity_type=entity,
            crits_order=crits_order,
            year=yr,
            industry=ctx_industry,
            tfn_delta=request.tfn_delta,
        )
        weights_ahp_by_context[ctx_label] = {c: round(float(ctx_w_ahp[c]), 6) for c in crits_order}
        weights_fahp_by_context[ctx_label] = {c: round(float(ctx_w_fahp[c]), 6) for c in crits_order}

        ahp_rows, fahp_rows, ahp_meta, fahp_meta, comp_rows, ctx_metric = _compare_vikor_context(
            ctx_label=ctx_label,
            scores_df=ctx["scores_df"],
            criteria_names=crits_order,
            criteria_types=prep["criteria_types"],
            weights_ahp=ctx_w_ahp,
            weights_fahp=ctx_w_fahp,
            vikor_v=request.vikor_v,
            year=yr,
            entity_meta=entity_meta,
            default_industry=ctx_industry or "Unknown",
        )
        ahp_meta_all[ctx_label] = ahp_meta
        fahp_meta_all[ctx_label] = fahp_meta
        ahp_rankings.extend(
            _to_dataset_ranked_rows(
                ahp_rows,
                year=yr,
                ctx_label=ctx_label,
                ctx_industry=ctx_industry,
                entity_meta=entity_meta,
            )
        )
        fahp_rankings.extend(
            _to_dataset_ranked_rows(
                fahp_rows,
                year=yr,
                ctx_label=ctx_label,
                ctx_industry=ctx_industry,
                entity_meta=entity_meta,
            )
        )
        all_comp_rows.extend(comp_rows)
        context_metrics.append(ctx_metric)

    weights_ahp_used = _aggregate_weights_used(weights_ahp_by_context, crits_order)
    weights_fahp_used = _aggregate_weights_used(weights_fahp_by_context, crits_order)
    excluded_by_year = prep["excluded_by_year"]

    return DatasetVikorCompareResponse(
        entity_type=entity,
        seed=request.seed,
        year=request.year,
        industry=request.industry,
        scope=prep["effective_scope"],
        vikor_v=request.vikor_v,
        available_years=prep["available_years"],
        available_industries=prep["available_industries"],
        criteria=prep["criteria_defs"],
        ahp_rankings=ahp_rankings,
        fahp_rankings=fahp_rankings,
        weights_ahp_used=weights_ahp_used,
        weights_fahp_used=weights_fahp_used,
        weights_ahp_by_context=weights_ahp_by_context,
        weights_fahp_by_context=weights_fahp_by_context,
        weight_comparison=_build_weight_comparison(crits_order, weights_ahp_used, weights_fahp_used),
        comparison_rows=all_comp_rows,
        context_metrics=context_metrics,
        summary=_build_vikor_summary(context_metrics, all_comp_rows),
        excluded_unqualified_count=sum(excluded_by_year.values()),
        excluded_unqualified_by_year=excluded_by_year,
        skipped_contexts=prep["skipped_contexts"],
        total_qualified_rows=len(fahp_rankings),
        ahp_intermediates=ahp_meta_all,
        fahp_intermediates=fahp_meta_all,
    )
