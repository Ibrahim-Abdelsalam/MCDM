"""DEMATEL router for structural influence and causal modeling."""

from __future__ import annotations

import numpy as np
from fastapi import APIRouter, HTTPException

from app.core.dematel import DEMATELSolver
from backend.schemas import (
    DEMATELCriterionSummary,
    DEMATELRequest,
    DEMATELResponse,
    InfluenceEdge,
)

router = APIRouter(prefix="/api/dematel", tags=["DEMATEL"])


@router.post("", response_model=DEMATELResponse)
def run_dematel_analysis(request: DEMATELRequest) -> DEMATELResponse:
    """Execute DEMATEL structural analysis, computing Total Relation, Causal classification, and influence edges."""
    crits = request.criteria
    n = len(crits)

    try:
        solver = DEMATELSolver()
        matrix_arr = np.array(request.direct_matrix, dtype=float)

        res = solver.analyze(matrix_arr, criteria_names=crits)

        # Threshold alpha: default to mean(T) if not provided
        alpha = float(request.threshold) if request.threshold is not None else float(res.threshold)

        # Extract influence edges above threshold
        edges = []
        for i in range(n):
            for j in range(n):
                if i != j:
                    t_val = float(res.total_relation_matrix[i, j])
                    if t_val >= alpha:
                        edges.append(
                            InfluenceEdge(
                                source=crits[i],
                                target=crits[j],
                                weight=round(t_val, 4),
                            )
                        )

        summary_list = []
        for i, c in enumerate(crits):
            summary_list.append(
                DEMATELCriterionSummary(
                    criterion=c,
                    d=round(float(res.d_vector[i]), 4),
                    r=round(float(res.r_vector[i]), 4),
                    prominence=round(float(res.prominence[i]), 4),
                    relation=round(float(res.relation[i]), 4),
                    causal_type=res.causal_group[i],
                    prominence_weight=round(float(res.weights[c]), 4),
                )
            )

        return DEMATELResponse(
            criteria=crits,
            scale_factor=round(float(res.scale_factor), 6),
            normalized_matrix=[
                [round(float(x), 4) for x in row] for row in res.normalized_matrix
            ],
            total_relation_matrix=[
                [round(float(x), 4) for x in row] for row in res.total_relation_matrix
            ],
            summary=summary_list,
            prominence_weights={k: round(float(v), 4) for k, v in res.weights.items()},
            threshold=round(alpha, 4),
            edges=edges,
        )

    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
