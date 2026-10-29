"""Weights router for computing criteria weights via classical and fuzzy AHP."""

from __future__ import annotations

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException

from app.core.ahp import AHPSolver
from app.core.fuzzy_ahp import FuzzyAHPSolver
from backend.schemas import ConsistencyMetrics, WeightsRequest, WeightsResponse

router = APIRouter(prefix="/api/weights", tags=["Weights"])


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
            
            # Consistency
            consistency_raw = solver.compute_consistency(mat)
            cr_val = float(consistency_raw["CR"])
            is_cons = bool(consistency_raw["is_consistent"])
            status_msg = (
                f"Consistent (CR = {cr_val:.4f} < 0.10)"
                if is_cons
                else f"Inconsistent (CR = {cr_val:.4f} >= 0.10). Re-evaluation of judgments recommended."
            )
            consistency = ConsistencyMetrics(
                lambda_max=float(consistency_raw["lambda_max"]),
                ci=float(consistency_raw["CI"]),
                ri=float(consistency_raw["RI"]),
                cr=cr_val,
                is_consistent=is_cons,
                status_message=status_msg,
            )

            return WeightsResponse(
                method="AHP",
                criteria=crits,
                weights={k: float(v) for k, v in weights.items()},
                consistency=consistency,
            )

        else:  # FUZZY_AHP
            solver = FuzzyAHPSolver()
            # Build pairwise DataFrame
            rows = []
            if request.fuzzy_matrix is not None:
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
            else:
                for i in range(n):
                    for j in range(n):
                        val = float(request.matrix[i][j])
                        rows.append({
                            "criterion_i": crits[i],
                            "criterion_j": crits[j],
                            "comparison_value": val,
                        })

            pairwise_df = pd.DataFrame(rows)
            crisp_weights = solver.derive_weights(pairwise_df)
            fuzzy_weights = solver.derive_fuzzy_weights(pairwise_df)
            consistency_raw = solver.compute_consistency(pairwise_df)
            cr_val = float(consistency_raw["CR"])
            is_cons = bool(consistency_raw["is_consistent"])
            status_msg = (
                f"Consistent (CR = {cr_val:.4f} < 0.10)"
                if is_cons
                else f"Inconsistent (CR = {cr_val:.4f} >= 0.10). Re-evaluation recommended."
            )

            consistency = ConsistencyMetrics(
                lambda_max=float(consistency_raw["lambda_max"]),
                ci=float(consistency_raw["CI"]),
                ri=float(consistency_raw["RI"]),
                cr=cr_val,
                is_consistent=is_cons,
                status_message=status_msg,
            )

            return WeightsResponse(
                method="FUZZY_AHP",
                criteria=crits,
                weights={k: float(v) for k, v in crisp_weights.items()},
                fuzzy_weights={k: [float(x) for x in v] for k, v in fuzzy_weights.items()},
                consistency=consistency,
            )

    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
