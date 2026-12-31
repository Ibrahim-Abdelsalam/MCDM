"""Solver vs generator reference: AHPSolver.analyze on every expert-year matrix.

The generator stores reference values in AHP_Weights and AHP_Consistency (principal eigenvector of
the reciprocal matrix built from AHP_Pairwise), rounded to 4 decimals. The solver uses the same method
on the same matrix, so the two must agree up to that rounding.
"""

from __future__ import annotations

import numpy as np
import pytest

from app.core.ahp import AHPSolver
from app.core.data_generator import PANEL_SIZE

EXACT_TOL = 1e-9
WEIGHT_TOL = 1e-4   # stored weights are rounded so they still sum to exactly 1
TOL_4DP = 5e-5 + 1e-12


@pytest.fixture(scope="module")
def results(platform_sheets):
    pw = platform_sheets["AHP_Pairwise"]
    ref = platform_sheets["AHP_Weights"]
    consistency = platform_sheets["AHP_Consistency"].set_index(["expert_id", "year"])
    solver = AHPSolver()

    pw_groups = dict(tuple(pw.groupby(["expert_id", "year"], sort=False)))

    rows = []
    for key, ref_sub in ref.groupby(["expert_id", "year"], sort=False):
        crit = list(ref_sub["criterion"])
        p_sub = pw_groups[key]
        res = solver.analyze(p_sub)
        w_ref = ref_sub["ahp_weight"].to_numpy(dtype=float)
        w_solver = np.array([res.weights[c] for c in crit])

        # Independent check of the eigenproblem on the stored judgments
        idx = {c: i for i, c in enumerate(crit)}
        A = np.ones((len(crit), len(crit)))
        for r in p_sub.itertuples():
            A[idx[r.criterion_i], idx[r.criterion_j]] = r.comparison_value
            A[idx[r.criterion_j], idx[r.criterion_i]] = 1.0 / r.comparison_value

        stored = consistency.loc[key]
        rows.append({
            "key": key,
            "sum": float(w_solver.sum()),
            "vs_ref": float(np.abs(w_solver - w_ref).max()),
            "residual": float(np.abs(A @ w_solver - res.lambda_max * w_solver).max()),
            "lambda_gap": abs(res.lambda_max - stored["lambda_max"]),
            "ci_gap": abs(res.ci - stored["CI"]),
            "cr_gap": abs(res.cr - stored["CR"]),
            "is_consistent": res.is_consistent,
        })
    return rows


def test_all_matrices_covered(results, platform_sheets):
    # PANEL_SIZE expert(s) per company, for every year the company operates
    assert len(results) == PANEL_SIZE * len(platform_sheets["Qualification"]) == len(platform_sheets["AHP_Consistency"])
    assert len({r["key"] for r in results}) == len(results)


def test_weights_sum_to_one(results):
    for r in results:
        assert abs(r["sum"] - 1.0) < EXACT_TOL, r["key"]


def test_weights_solve_the_eigenproblem_of_the_stored_matrix(results):
    worst = max(results, key=lambda r: r["residual"])
    assert worst["residual"] < EXACT_TOL, worst


def test_weights_match_generator_reference(results):
    worst = max(results, key=lambda r: r["vs_ref"])
    assert worst["vs_ref"] < WEIGHT_TOL, worst


def test_consistency_matches_generator_reference(results):
    for r in results:
        assert r["lambda_gap"] < TOL_4DP, r
        assert r["ci_gap"] < TOL_4DP, r
        assert r["cr_gap"] < TOL_4DP, r
        assert r["is_consistent"], r
