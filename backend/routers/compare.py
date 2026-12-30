"""Compare router for side-by-side MCDM ranking comparison and rank correlation."""

from __future__ import annotations

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException

from scipy.stats import kendalltau

from app.core.fuzzy_topsis import FuzzyTOPSISSolver
from app.core.topsis import TOPSISSolver
from app.core.vikor import VIKORSolver
from app.core.workbook_inputs import aggregated_ratings
from backend.routers.generator import scenario_ratings
from backend.schemas import (
    CompareRequest,
    CompareResponse,
    CompareWeightsRequest,
    CompareWeightsResponse,
    RankShiftMetric,
    RankedAlternative,
    WeightComparisonRow,
    WeightVectorItem,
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
                ratings = scenario_ratings(request.scenario, scores_df, criteria_names)
                if ratings is None:
                    df_res = solver.solve(
                        request.weights, scores_df, criteria_types=criteria_types, fuzzify_scalars=True
                    )
                else:
                    df_res = solver.analyze(
                        aggregated_ratings(ratings, alt_ids, criteria_names),
                        weights=request.weights,
                        criteria_types=criteria_types,
                        alternative_ids=alt_ids,
                        criteria_names=criteria_names,
                    ).result_df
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
                df_res = solver.solve(
                    weights_crisp,
                    scores_df,
                    v=request.vikor_v,
                    criteria_types=criteria_types,
                )
                rankings = []
                for _, r in df_res.iterrows():
                    aid = str(r["ID"])
                    sc = round(float(r["VIKOR_Score"]), 6)
                    rk = int(r["VIKOR_Rank"])
                    rank_map[method][aid] = rk
                    score_map[method][aid] = sc
                    rankings.append(RankedAlternative(id=aid, score=sc, rank=rk))
                method_results["VIKOR"] = rankings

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

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/weights", response_model=CompareWeightsResponse)
def compare_topsis_weights(request: CompareWeightsRequest) -> CompareWeightsResponse:
    """Run TOPSIS with Traditional AHP weights and with Fuzzy AHP weights on identical alternatives."""
    criteria_names = [c.name for c in request.criteria]
    criteria_types = {c.name: c.type for c in request.criteria}

    alt_rows = []
    for alt in request.alternatives:
        row = {"ID": alt.id}
        for c in criteria_names:
            val = alt.scores.get(c, 0.0)
            if isinstance(val, (int, float)):
                row[c] = float(val)
            elif isinstance(val, list):
                row[c] = float(val[1]) if len(val) >= 2 else float(val[0])
            else:
                row[c] = float(val)
        alt_rows.append(row)

    scores_df = pd.DataFrame(alt_rows)

    def _norm(w: dict[str, float]) -> dict[str, float]:
        filtered = {c: float(w.get(c, 0.0)) for c in criteria_names if c in w}
        s = sum(filtered.values())
        if s <= 0:
            raise ValueError("Weights sum must be strictly positive.")
        return {k: v / s for k, v in filtered.items()}

    try:
        w_ahp = _norm(request.weights_ahp)
        w_fuzzy = _norm(request.weights_fuzzy)

        solver = TOPSISSolver()
        df_ahp = solver.solve(w_ahp, scores_df, criteria_types=criteria_types).set_index("ID")
        df_fuzzy = solver.solve(w_fuzzy, scores_df, criteria_types=criteria_types).set_index("ID")

        common_ids = [alt.id for alt in request.alternatives if alt.id in df_ahp.index and alt.id in df_fuzzy.index]

        rows: list[WeightComparisonRow] = []
        for aid in common_ids:
            sc_a = round(float(df_ahp.loc[aid, "TOPSIS_Score"]), 6)
            rk_a = int(df_ahp.loc[aid, "TOPSIS_Rank"])
            sc_f = round(float(df_fuzzy.loc[aid, "TOPSIS_Score"]), 6)
            rk_f = int(df_fuzzy.loc[aid, "TOPSIS_Rank"])
            rows.append(
                WeightComparisonRow(
                    id=aid,
                    score_ahp=sc_a,
                    rank_ahp=rk_a,
                    score_fuzzy=sc_f,
                    rank_fuzzy=rk_f,
                    rank_diff=rk_a - rk_f,
                    score_diff=round(sc_a - sc_f, 6),
                )
            )

        rows.sort(key=lambda r: (r.rank_fuzzy, r.rank_ahp))

        weights_comp = [
            WeightVectorItem(
                criterion=c,
                w_ahp=round(w_ahp.get(c, 0.0), 6),
                w_fuzzy=round(w_fuzzy.get(c, 0.0), 6),
                diff=round(w_ahp.get(c, 0.0) - w_fuzzy.get(c, 0.0), 6),
            )
            for c in criteria_names
        ]

        r_ahp = [df_ahp.loc[aid, "TOPSIS_Rank"] for aid in common_ids]
        r_fuzzy = [df_fuzzy.loc[aid, "TOPSIS_Rank"] for aid in common_ids]
        sp_rho = round(_compute_spearman(r_ahp, r_fuzzy), 4)
        tau_val, _ = kendalltau(r_ahp, r_fuzzy)
        kd_tau = round(float(tau_val) if not np.isnan(tau_val) else 1.0, 4)

        top1_a = df_ahp["TOPSIS_Rank"].idxmin() if len(df_ahp) > 0 else None
        top1_f = df_fuzzy["TOPSIS_Rank"].idxmin() if len(df_fuzzy) > 0 else None
        same_top1 = bool(top1_a == top1_f)

        m = len(common_ids)
        k3 = min(3, m)
        k5 = min(5, m)
        top3_a = set(df_ahp.nsmallest(k3, "TOPSIS_Rank").index) if k3 > 0 else set()
        top3_f = set(df_fuzzy.nsmallest(k3, "TOPSIS_Rank").index) if k3 > 0 else set()
        top3_overlap = round(len(top3_a & top3_f) / k3, 4) if k3 > 0 else 1.0

        top5_a = set(df_ahp.nsmallest(k5, "TOPSIS_Rank").index) if k5 > 0 else set()
        top5_f = set(df_fuzzy.nsmallest(k5, "TOPSIS_Rank").index) if k5 > 0 else set()
        top5_overlap = round(len(top5_a & top5_f) / k5, 4) if k5 > 0 else 1.0

        return CompareWeightsResponse(
            comparisons=rows,
            weights_comparison=weights_comp,
            spearman_rho=sp_rho,
            kendall_tau=kd_tau,
            same_top1=same_top1,
            top3_overlap=top3_overlap,
            top5_overlap=top5_overlap,
        )
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
