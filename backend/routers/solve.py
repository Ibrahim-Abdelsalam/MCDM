"""Solve router for running individual MCDM ranking solvers."""

from __future__ import annotations

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException

from app.core.ahp import AHP_NORMALIZATION_WARNING, AHPSolver
from app.core.fuzzy_ahp import FuzzyAHPSolver
from app.core.fuzzy_topsis import FuzzyTOPSISSolver
from app.core.topsis import TOPSISSolver
from app.core.vikor import VIKORSolver
from backend.schemas import RankedAlternative, SolveRequest, SolveResponse

router = APIRouter(prefix="/api/solve", tags=["Solve"])


@router.post("", response_model=SolveResponse)
def solve_mcdm(request: SolveRequest) -> SolveResponse:
    """Execute a single MCDM method on the decision matrix and weights."""
    criteria_names = [c.name for c in request.criteria]
    criteria_types = {c.name: c.type for c in request.criteria}

    # Build alternatives DataFrame
    alt_rows = []
    for alt in request.alternatives:
        row = {"ID": alt.id}
        for c in criteria_names:
            val = alt.scores[c]
            # If it's a scalar or numeric string
            if isinstance(val, (int, float)):
                row[c] = float(val)
            elif isinstance(val, list):
                row[c] = tuple(float(x) for x in val)
            else:
                row[c] = str(val)
        alt_rows.append(row)

    scores_df = pd.DataFrame(alt_rows)

    try:
        if request.method == "TOPSIS":
            solver = TOPSISSolver()
            weights_crisp = {k: float(v if isinstance(v, (int, float)) else v[1]) for k, v in request.weights.items()}
            res_df = solver.solve(weights_crisp, scores_df, criteria_types=criteria_types)

            # Compute intermediates for UI inspection
            raw_matrix = scores_df[criteria_names].to_numpy(dtype=float)
            w_arr = np.array([weights_crisp[c] for c in criteria_names], dtype=float)
            w_arr = w_arr / w_arr.sum()
            norm_factors = np.sqrt(np.sum(raw_matrix**2, axis=0))
            norm_factors[norm_factors == 0] = 1.0
            r_mat = raw_matrix / norm_factors
            v_mat = r_mat * w_arr

            ideal = np.zeros(len(criteria_names))
            anti_ideal = np.zeros(len(criteria_names))
            for j, c in enumerate(criteria_names):
                if criteria_types.get(c, "benefit") == "benefit":
                    ideal[j] = float(np.max(v_mat[:, j]))
                    anti_ideal[j] = float(np.min(v_mat[:, j]))
                else:
                    ideal[j] = float(np.min(v_mat[:, j]))
                    anti_ideal[j] = float(np.max(v_mat[:, j]))

            d_plus = np.sqrt(np.sum((v_mat - ideal)**2, axis=1))
            d_minus = np.sqrt(np.sum((v_mat - anti_ideal)**2, axis=1))

            rankings = []
            for _, r in res_df.iterrows():
                alt_id = str(r["ID"])
                idx = scores_df[scores_df["ID"] == alt_id].index[0]
                rankings.append(
                    RankedAlternative(
                        id=alt_id,
                        score=round(float(r["TOPSIS_Score"]), 6),
                        rank=int(r["TOPSIS_Rank"]),
                        raw_scores={c: float(scores_df.loc[idx, c]) for c in criteria_names},
                        intermediates={
                            "d_plus": round(float(d_plus[idx]), 6),
                            "d_minus": round(float(d_minus[idx]), 6),
                        },
                    )
                )

            intermediates = {
                "ideal_solution": {c: round(float(ideal[j]), 6) for j, c in enumerate(criteria_names)},
                "anti_ideal_solution": {c: round(float(anti_ideal[j]), 6) for j, c in enumerate(criteria_names)},
            }

            return SolveResponse(
                method="TOPSIS",
                rankings=rankings,
                intermediates=intermediates,
            )

        elif request.method == "FUZZY_TOPSIS":
            solver = FuzzyTOPSISSolver()
            detailed_res = solver.solve_detailed(
                scores_df=scores_df,
                weights=request.weights,
                criteria_types=criteria_types,
                fuzzify_scalars=True,
            )

            res_df = detailed_res.result_df
            rankings = []
            for i, r in res_df.iterrows():
                alt_id = str(r["ID"])
                rankings.append(
                    RankedAlternative(
                        id=alt_id,
                        score=round(float(r["Fuzzy_TOPSIS_Score"]), 6),
                        rank=int(r["Fuzzy_TOPSIS_Rank"]),
                        intermediates={
                            "d_plus": round(float(detailed_res.d_plus[i]), 6),
                            "d_minus": round(float(detailed_res.d_minus[i]), 6),
                        },
                    )
                )

            intermediates = {
                "fpis": [
                    [round(float(x), 4) for x in detailed_res.fpis[j]]
                    for j in range(len(criteria_names))
                ],
                "fnis": [
                    [round(float(x), 4) for x in detailed_res.fnis[j]]
                    for j in range(len(criteria_names))
                ],
            }

            return SolveResponse(
                method="FUZZY_TOPSIS",
                rankings=rankings,
                intermediates=intermediates,
            )

        elif request.method == "VIKOR":
            solver = VIKORSolver()
            weights_crisp = {k: float(v if isinstance(v, (int, float)) else v[1]) for k, v in request.weights.items()}
            res_df = solver.solve(weights_crisp, scores_df, v=request.vikor_v)

            rankings = []
            for _, r in res_df.iterrows():
                alt_id = str(r["ID"])
                idx = scores_df[scores_df["ID"] == alt_id].index[0]
                rankings.append(
                    RankedAlternative(
                        id=alt_id,
                        score=round(float(r["VIKOR_Score"]), 6),
                        rank=int(r["VIKOR_Rank"]),
                        raw_scores={c: float(scores_df.loc[idx, c]) for c in criteria_names},
                        intermediates={
                            "S": round(float(r["VIKOR_S"]), 6),
                            "R": round(float(r["VIKOR_R"]), 6),
                            "Q": round(float(r["VIKOR_Q"]), 6),
                        },
                    )
                )

            intermediates = {
                "v_parameter": request.vikor_v,
                "best_worst": {
                    c: {
                        "direction": criteria_types.get(c, "benefit"),
                        "min": float(scores_df[c].min()),
                        "max": float(scores_df[c].max()),
                    }
                    for c in criteria_names
                },
            }

            return SolveResponse(
                method="VIKOR",
                rankings=rankings,
                intermediates=intermediates,
            )

        elif request.method == "AHP":
            solver = AHPSolver()
            weights_crisp = {k: float(v if isinstance(v, (int, float)) else v[1]) for k, v in request.weights.items()}
            res_df = solver.solve(
                weights_crisp,
                scores_df,
                criteria_types=criteria_types,
                normalization=request.ahp_normalization,
            )

            rankings = []
            for _, r in res_df.iterrows():
                alt_id = str(r["ID"])
                idx = scores_df[scores_df["ID"] == alt_id].index[0]
                rankings.append(
                    RankedAlternative(
                        id=alt_id,
                        score=round(float(r["AHP_Score"]), 6),
                        rank=int(r["AHP_Rank"]),
                        raw_scores={c: float(scores_df.loc[idx, c]) for c in criteria_names},
                    )
                )

            return SolveResponse(
                method="AHP",
                rankings=rankings,
                warning_note=AHP_NORMALIZATION_WARNING,
            )

        else:  # FUZZY_AHP
            solver = FuzzyAHPSolver()
            res_df = solver.solve(
                request.weights,
                scores_df,
                criteria_types=criteria_types,
                normalization=request.ahp_normalization,
            )

            rankings = []
            for _, r in res_df.iterrows():
                alt_id = str(r["ID"])
                idx = scores_df[scores_df["ID"] == alt_id].index[0]
                rankings.append(
                    RankedAlternative(
                        id=alt_id,
                        score=round(float(r["Fuzzy_AHP_Score"]), 6),
                        rank=int(r["Fuzzy_AHP_Rank"]),
                        raw_scores={c: float(scores_df.loc[idx, c]) for c in criteria_names},
                    )
                )

            return SolveResponse(
                method="FUZZY_AHP",
                rankings=rankings,
                warning_note=AHP_NORMALIZATION_WARNING,
            )

    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
