"""Weights router: AHP (eigenvector weights + consistency check), then Fuzzy AHP (final weights)."""

from __future__ import annotations

from typing import Literal

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query

from app.core.ahp import AHPSolver
from app.core.data_generator import expert_weight_scenarios
from app.core.fuzzy_ahp import FuzzyAHPSolver, _tfn_matrices
from backend.routers.generator import _get_cached_sheets
from backend.schemas import ConsistencyMetrics, ExpertAveragesResponse, WeightsRequest, WeightsResponse

router = APIRouter(prefix="/api/weights", tags=["Weights"])


def _rank_weights(weights: dict[str, float]) -> dict[str, int]:
    ranks = pd.Series(weights).round(12).rank(method="min", ascending=False).astype(int)
    return {k: int(v) for k, v in ranks.items()}


def _fuzzy_intermediates(
    pairwise_df: pd.DataFrame, crits: list[str]
) -> tuple[list[list[list[float]]], dict[str, list[float]], dict[str, float]]:
    A_l, A_m, A_u, df_crits = _tfn_matrices(pairwise_df)
    idx_map = {c: i for i, c in enumerate(df_crits)}
    n = len(crits)
    r_l = np.prod(A_l, axis=1) ** (1.0 / n)
    r_m = np.prod(A_m, axis=1) ** (1.0 / n)
    r_u = np.prod(A_u, axis=1) ** (1.0 / n)
    R_m = float(np.sum(r_m))
    w_m = r_m / R_m if R_m > 1e-12 else np.full(n, 1.0 / n)

    fuzzy_mat: list[list[list[float]]] = []
    for c_i in crits:
        i = idx_map[c_i]
        row: list[list[float]] = []
        for c_j in crits:
            j = idx_map[c_j]
            row.append([float(A_l[i, j]), float(A_m[i, j]), float(A_u[i, j])])
        fuzzy_mat.append(row)

    fuzzy_gm = {c: [float(r_l[idx_map[c]]), float(r_m[idx_map[c]]), float(r_u[idx_map[c]])] for c in crits}
    gm_weights = {c: float(w_m[idx_map[c]]) for c in crits}
    return fuzzy_mat, fuzzy_gm, gm_weights


def _consistency_metrics(consistency_raw: dict) -> ConsistencyMetrics:
    cr_val = float(consistency_raw["CR"])
    is_cons = bool(consistency_raw["is_consistent"])
    status_msg = (
        f"Consistent (CR = {cr_val:.4f} <= 0.10)"
        if is_cons
        else f"Inconsistent (CR = {cr_val:.4f} > 0.10). Re-evaluation of judgments recommended."
    )
    return ConsistencyMetrics(
        lambda_max=float(consistency_raw["lambda_max"]),
        ci=float(consistency_raw["CI"]),
        ri=float(consistency_raw["RI"]),
        cr=cr_val,
        is_consistent=is_cons,
        status_message=status_msg,
    )


@router.get("/expert-averages", response_model=ExpertAveragesResponse)
def get_expert_averages(
    entity_type: Literal["supplier", "buyer"] = Query("supplier", description="Entity type: 'supplier' or 'buyer'"),
    seed: int = Query(42, ge=0, description="Seed of the generated dataset"),
) -> ExpertAveragesResponse:
    """Each expert's AHP weight next to their company's average, per company and year, as in the standard dataset for this seed."""
    return ExpertAveragesResponse(seed=seed, entity_type=entity_type, scenarios=expert_weight_scenarios(_get_cached_sheets(seed=seed), entity_type))


@router.post("", response_model=WeightsResponse)
def compute_weights(request: WeightsRequest) -> WeightsResponse:
    """Compute normalized criteria weights and Saaty consistency ratio from pairwise comparisons."""
    crits = request.criteria
    n = len(crits)

    try:
        if request.method == "AHP":
            solver = AHPSolver()
            mat = np.array(request.matrix, dtype=float)
            
            # Derive weights
            weights = solver.derive_weights(mat, criteria_names=crits)
            crisp_w = {k: float(v) for k, v in weights.items()}
            crisp_r = _rank_weights(crisp_w)
            
            return WeightsResponse(
                method="AHP",
                criteria=crits,
                weights=crisp_w,
                crisp_weights=crisp_w,
                crisp_ranks=crisp_r,
                criteria_ranks=crisp_r,
                consistency=_consistency_metrics(solver.compute_consistency(mat)),
            )

        elif request.fuzzy_matrix is None:  # FUZZY_AHP from a crisp matrix: AHP first, then Fuzzy AHP
            ahp_solver = AHPSolver()
            mat = np.array(request.matrix, dtype=float)
            ahp_result = ahp_solver.analyze(mat, criteria_names=crits)
            fuzzy_result = FuzzyAHPSolver().analyze(ahp_result, tfn_delta=request.tfn_delta)
            fuzzy_mat, fuzzy_gm, gm_weights = _fuzzy_intermediates(fuzzy_result.fuzzy_pairwise, crits)

            return WeightsResponse(
                method="FUZZY_AHP",
                criteria=crits,
                weights=fuzzy_result.weights,
                fuzzy_weights={k: [float(x) for x in v] for k, v in fuzzy_result.fuzzy_weights.items()},
                crisp_weights=ahp_result.weights,
                crisp_ranks=_rank_weights(ahp_result.weights),
                criteria_ranks=fuzzy_result.criteria_ranks,
                geometric_mean_weights=gm_weights,
                fuzzy_geometric_means=fuzzy_gm,
                fuzzy_matrix_used=fuzzy_mat,
                consistency=_consistency_metrics(ahp_solver.compute_consistency(mat)),
            )

        else:  # FUZZY_AHP from judgments that are already fuzzy
            solver = FuzzyAHPSolver()
            rows = []
            for i in range(n):
                for j in range(n):
                    l, m, u = request.fuzzy_matrix[i][j]
                    rows.append({
                        "criterion_i": crits[i],
                        "criterion_j": crits[j],
                        "l": float(l),
                        "m": float(m),
                        "u": float(u),
                    })

            pairwise_df = pd.DataFrame(rows)
            final_weights = solver.derive_weights(pairwise_df)
            fuzzy_weights = solver.derive_fuzzy_weights(pairwise_df)
            fuzzy_mat, fuzzy_gm, gm_weights = _fuzzy_intermediates(pairwise_df, crits)
            ranks = pd.Series(final_weights).round(12).rank(method="min", ascending=False).astype(int)
            # The crisp matrix these judgments belong to, when sent, gives the weights to show next to them
            crisp_weights = None
            crisp_ranks = None
            if request.matrix is not None:
                ahp_res = AHPSolver().analyze(np.array(request.matrix, dtype=float), criteria_names=crits)
                crisp_weights = ahp_res.weights
                crisp_ranks = _rank_weights(ahp_res.weights)

            return WeightsResponse(
                method="FUZZY_AHP",
                criteria=crits,
                weights={k: float(v) for k, v in final_weights.items()},
                fuzzy_weights={k: [float(x) for x in v] for k, v in fuzzy_weights.items()},
                crisp_weights=crisp_weights,
                crisp_ranks=crisp_ranks,
                criteria_ranks={k: int(v) for k, v in ranks.items()},
                geometric_mean_weights=gm_weights,
                fuzzy_geometric_means=fuzzy_gm,
                fuzzy_matrix_used=fuzzy_mat,
                consistency=_consistency_metrics(solver.compute_consistency(pairwise_df)),
            )

    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
