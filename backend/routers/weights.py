"""Weights router: AHP (eigenvector weights + consistency check), then Fuzzy AHP (final weights)."""

from __future__ import annotations

from typing import Literal

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query

from app.core.ahp import AHPSolver
from app.core.data_generator import expert_weight_scenarios
from app.core.fuzzy_ahp import FuzzyAHPSolver
from backend.schemas import ConsistencyMetrics, ExpertAveragesResponse, WeightsRequest, WeightsResponse

router = APIRouter(prefix="/api/weights", tags=["Weights"])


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
    """Each expert's AHP weight next to the average, per scenario, as in the generated dataset for this seed."""
    return ExpertAveragesResponse(seed=seed, entity_type=entity_type, scenarios=expert_weight_scenarios(seed, entity_type))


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
            
            return WeightsResponse(
                method="AHP",
                criteria=crits,
                weights={k: float(v) for k, v in weights.items()},
                consistency=_consistency_metrics(solver.compute_consistency(mat)),
            )

        elif request.fuzzy_matrix is None:  # FUZZY_AHP from a crisp matrix: AHP first, then Fuzzy AHP
            ahp_solver = AHPSolver()
            mat = np.array(request.matrix, dtype=float)
            ahp_result = ahp_solver.analyze(mat, criteria_names=crits)
            fuzzy_result = FuzzyAHPSolver().analyze(ahp_result, tfn_delta=request.tfn_delta)

            return WeightsResponse(
                method="FUZZY_AHP",
                criteria=crits,
                weights=fuzzy_result.weights,
                fuzzy_weights={k: [float(x) for x in v] for k, v in fuzzy_result.fuzzy_weights.items()},
                crisp_weights=ahp_result.weights,
                criteria_ranks=fuzzy_result.criteria_ranks,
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
            ranks = pd.Series(final_weights).round(12).rank(method="min", ascending=False).astype(int)
            # The crisp matrix these judgments belong to, when sent, gives the weights to show next to them
            crisp_weights = None
            if request.matrix is not None:
                crisp_weights = AHPSolver().analyze(np.array(request.matrix, dtype=float), criteria_names=crits).weights

            return WeightsResponse(
                method="FUZZY_AHP",
                criteria=crits,
                weights={k: float(v) for k, v in final_weights.items()},
                fuzzy_weights={k: [float(x) for x in v] for k, v in fuzzy_weights.items()},
                crisp_weights=crisp_weights,
                criteria_ranks={k: int(v) for k, v in ranks.items()},
                consistency=_consistency_metrics(solver.compute_consistency(pairwise_df)),
            )

    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
