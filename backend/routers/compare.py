"""Compare router for side-by-side MCDM ranking comparison and rank correlation."""

from __future__ import annotations

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException

from scipy.stats import kendalltau

from app.core.ahp import AHPSolver
from app.core.fuzzy_ahp import FuzzyAHPSolver
from app.core.fuzzy_topsis import FuzzyTOPSISSolver
from app.core.topsis import TOPSISSolver
from app.core.vikor import VIKORSolver
from backend.schemas import (
    CompareRequest,
    CompareResponse,
    RankShiftMetric,
    RankedAlternative,
)

router = APIRouter(prefix="/api/compare", tags=["Compare"])


def _compute_spearman(r1: list[int], r2: list[int]) -> float:
    """Calculate Spearman rank correlation coefficient between two rank vectors."""
    n = len(r1)
    if n < 2:
        return 1.0
    d = np.array(r1, dtype=float) - np.array(r2, dtype=float)
    d_sq_sum = float(np.sum(d**2))
    denom = n * (n**2 - 1)
    if denom == 0:
        return 1.0
    return float(1.0 - (6.0 * d_sq_sum) / denom)


@router.post("", response_model=CompareResponse)
def compare_mcdm_methods(request: CompareRequest) -> CompareResponse:
    """Execute multiple MCDM methods on the identical dataset and return comparison metrics."""
    criteria_names = [c.name for c in request.criteria]
    criteria_types = {c.name: c.type for c in request.criteria}
    alt_ids = [alt.id for alt in request.alternatives]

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
    weights_crisp = {
        k: float(v if isinstance(v, (int, float)) else v[1])
        for k, v in request.weights.items()
    }

    method_results: dict[str, list[RankedAlternative]] = {}
    rank_map: dict[str, dict[str, int]] = {}
    score_map: dict[str, dict[str, float]] = {}

    try:
        for method in request.methods:
            rank_map[method] = {}
            score_map[method] = {}
            if method == "TOPSIS":
                solver = TOPSISSolver()
                df_res = solver.solve(weights_crisp, scores_df, criteria_types=criteria_types)
                rankings = []
                for _, r in df_res.iterrows():
                    aid = str(r["ID"])
                    sc = round(float(r["TOPSIS_Score"]), 6)
                    rk = int(r["TOPSIS_Rank"])
                    rank_map[method][aid] = rk
                    score_map[method][aid] = sc
                    rankings.append(RankedAlternative(id=aid, score=sc, rank=rk))
                method_results["TOPSIS"] = rankings

            elif method == "FUZZY_TOPSIS":
                solver = FuzzyTOPSISSolver()
                df_res = solver.solve(
                    request.weights, scores_df, criteria_types=criteria_types, fuzzify_scalars=True
                )
                rankings = []
                for _, r in df_res.iterrows():
                    aid = str(r["ID"])
                    sc = round(float(r["Fuzzy_TOPSIS_Score"]), 6)
                    rk = int(r["Fuzzy_TOPSIS_Rank"])
                    rank_map[method][aid] = rk
                    score_map[method][aid] = sc
                    rankings.append(RankedAlternative(id=aid, score=sc, rank=rk))
                method_results["FUZZY_TOPSIS"] = rankings

            elif method == "VIKOR":
                solver = VIKORSolver()
                df_res = solver.solve(weights_crisp, scores_df, v=request.vikor_v)
                rankings = []
                for _, r in df_res.iterrows():
                    aid = str(r["ID"])
                    sc = round(float(r["VIKOR_Score"]), 6)
                    rk = int(r["VIKOR_Rank"])
                    rank_map[method][aid] = rk
                    score_map[method][aid] = sc
                    rankings.append(RankedAlternative(id=aid, score=sc, rank=rk))
                method_results["VIKOR"] = rankings

            elif method == "AHP":
                solver = AHPSolver()
                df_res = solver.solve(
                    weights_crisp,
                    scores_df,
                    criteria_types=criteria_types,
                    normalization=request.ahp_normalization,
                )
                rankings = []
                for _, r in df_res.iterrows():
                    aid = str(r["ID"])
                    sc = round(float(r["AHP_Score"]), 6)
                    rk = int(r["AHP_Rank"])
                    rank_map[method][aid] = rk
                    score_map[method][aid] = sc
                    rankings.append(RankedAlternative(id=aid, score=sc, rank=rk))
                method_results["AHP"] = rankings

            elif method == "FUZZY_AHP":
                solver = FuzzyAHPSolver()
                df_res = solver.solve(
                    request.weights,
                    scores_df,
                    criteria_types=criteria_types,
                    normalization=request.ahp_normalization,
                )
                rankings = []
                for _, r in df_res.iterrows():
                    aid = str(r["ID"])
                    sc = round(float(r["Fuzzy_AHP_Score"]), 6)
                    rk = int(r["Fuzzy_AHP_Rank"])
                    rank_map[method][aid] = rk
                    score_map[method][aid] = sc
                    rankings.append(RankedAlternative(id=aid, score=sc, rank=rk))
                method_results["FUZZY_AHP"] = rankings

        # Build comparison table
        comparison_table = []
        for aid in alt_ids:
            row_dict: dict[str, Any] = {"id": aid, "Alternative": aid}
            for m in request.methods:
                row_dict[f"{m}_Score"] = score_map[m].get(aid, 0.0)
                row_dict[f"{m}_Rank"] = rank_map[m].get(aid, 0)
            comparison_table.append(row_dict)

        # Pairwise Spearman & Kendall correlations, plus rank shifts
        spearman_correlations = {}
        kendall_correlations = {}
        rank_shift_metrics: dict[str, RankShiftMetric] = {}
        methods = list(request.methods)
        for i in range(len(methods)):
            for j in range(i + 1, len(methods)):
                m1, m2 = methods[i], methods[j]
                r1 = [rank_map[m1][aid] for aid in alt_ids]
                r2 = [rank_map[m2][aid] for aid in alt_ids]
                pair_key = f"{m1}_vs_{m2}"

                # Spearman rho
                corr = _compute_spearman(r1, r2)
                spearman_correlations[pair_key] = round(corr, 4)

                # Kendall tau
                tau_val, _ = kendalltau(r1, r2)
                kendall_correlations[pair_key] = round(float(tau_val) if not np.isnan(tau_val) else 1.0, 4)

                # Shifts & reversals
                shifts = [abs(a - b) for a, b in zip(r1, r2)]
                mean_shift = round(float(np.mean(shifts)), 3) if shifts else 0.0
                max_shift = int(np.max(shifts)) if shifts else 0

                reversals = 0
                for idx_a in range(len(r1)):
                    for idx_b in range(idx_a + 1, len(r1)):
                        diff1 = r1[idx_a] - r1[idx_b]
                        diff2 = r2[idx_a] - r2[idx_b]
                        if (diff1 > 0 and diff2 < 0) or (diff1 < 0 and diff2 > 0):
                            reversals += 1

                rank_shift_metrics[pair_key] = RankShiftMetric(
                    mean_abs_shift=mean_shift,
                    max_shift=max_shift,
                    rank_reversals=reversals,
                )

        return CompareResponse(
            alternatives=alt_ids,
            method_results=method_results,
            comparison_table=comparison_table,
            spearman_correlations=spearman_correlations,
            kendall_correlations=kendall_correlations,
            rank_shift_metrics=rank_shift_metrics,
        )

    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
