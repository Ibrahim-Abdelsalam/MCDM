"""Solver vs generator reference: AHPSolver.analyze on all 420 expert-year matrices.

The generator stores reference values in AHP_Weights (principal eigenvector of the crisp
matrix stored in AHP_Pairwise), rounded to 4 decimals. The solver uses the same method on
the stored matrix, so the two must agree up to that rounding.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from app.core.ahp import AHPSolver
from app.core.synthetic import PlatformDatasetGenerator

EXACT_TOL = 1e-9
TOL_4DP = 5e-5 + 1e-12


@pytest.fixture(scope="module")
def results():
    sheets = PlatformDatasetGenerator(seed=42).generate_all(100, 25, 2018, 2023)
    pw = sheets["AHP_Pairwise"]
    ref = sheets["AHP_Weights"]
    solver = AHPSolver()

    pw_groups = dict(tuple(pw.groupby(["expert_id", "year"], sort=False)))

    rows = []
    for key, ref_sub in ref.groupby(["expert_id", "year"], sort=False):
        crit = list(ref_sub["criterion"])
        p_sub = pw_groups[key]
        res = solver.analyze(p_sub)
        w_ref = ref_sub["ahp_weight"].to_numpy(dtype=float)
        w_solver = np.array([res.weights[c] for c in crit])

        # Independent check of the eigenproblem on the stored matrix
        idx = {c: i for i, c in enumerate(crit)}
        A = np.full((len(crit), len(crit)), np.nan)
        for r in p_sub.itertuples():
            A[idx[r.criterion_i], idx[r.criterion_j]] = r.comparison_value

        first = ref_sub.iloc[0]
        rows.append({
            "key": key,
            "sum": float(w_solver.sum()),
            "vs_ref": float(np.abs(w_solver - w_ref).max()),
            "residual": float(np.abs(A @ w_solver - res.lambda_max * w_solver).max()),
            "lambda_gap": abs(res.lambda_max - first["lambda_max"]),
            "ci_gap": abs(res.ci - first["CI"]),
            "cr_gap": abs(res.cr - first["CR"]),
            "is_consistent": res.is_consistent,
        })
    return rows


def test_all_420_matrices_covered(results):
    assert len(results) == 420
    assert len({r["key"] for r in results}) == 420


def test_weights_sum_to_one(results):
    for r in results:
        assert abs(r["sum"] - 1.0) < EXACT_TOL, r["key"]


def test_weights_solve_the_eigenproblem_of_the_stored_matrix(results):
    worst = max(results, key=lambda r: r["residual"])
    assert worst["residual"] < EXACT_TOL, worst


def test_weights_match_generator_reference(results):
    worst = max(results, key=lambda r: r["vs_ref"])
    assert worst["vs_ref"] < TOL_4DP, worst


def test_consistency_matches_generator_reference(results):
    for r in results:
        assert r["lambda_gap"] < TOL_4DP, r
        assert r["ci_gap"] < TOL_4DP, r
        assert r["cr_gap"] < TOL_4DP, r
        assert r["is_consistent"], r
