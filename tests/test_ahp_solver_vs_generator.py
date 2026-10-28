"""Solver vs generator reference: AHPSolver.derive_weights on all 420 expert-year matrices.

The generator stores reference weights in AHP_Weights (principal eigenvector of the
crisp matrix rebuilt from AHP_Pairwise). The solver uses different methods:
  - crisp input (comparison_value): geometric mean
  - fuzzy input (l, m, u): Buckley fuzzy geometric mean, centroid (l+m+u)/3
So the solver is checked two ways:
  1. Exactly, against an independent implementation of the same method (tol 1e-9).
  2. Against the generator reference, within the gap the method difference explains.

Tolerances come from seed 42, 100 suppliers, 25 buyers, 2018-2023:
  crisp gap: mean 0.0025, worst 0.0155   -> limits 0.005 / 0.020
  fuzzy gap: mean 0.0105, worst 0.0243   -> limits 0.015 / 0.030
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
CRISP_MEAN_LIMIT, CRISP_MAX_LIMIT = 0.005, 0.020
FUZZY_MEAN_LIMIT, FUZZY_MAX_LIMIT = 0.015, 0.030


@pytest.fixture(scope="module")
def results():
    sheets = PlatformDatasetGenerator(seed=42).generate_all(100, 25, 2018, 2023)
    pw = sheets["AHP_Pairwise"]
    fz = sheets["AHP_Pairwise_Fuzzy"]
    ref = sheets["AHP_Weights"]
    solver = AHPSolver()

    pw_groups = dict(tuple(pw.groupby(["expert_id", "year"], sort=False)))
    fz_groups = dict(tuple(fz.groupby(["expert_id", "year"], sort=False)))

    rows = []
    for key, ref_sub in ref.groupby(["expert_id", "year"], sort=False):
        crit = list(ref_sub["criterion"])
        idx = {c: i for i, c in enumerate(crit)}
        n = len(crit)
        w_ref = ref_sub["ahp_weight"].to_numpy(dtype=float)

        p_sub, f_sub = pw_groups[key], fz_groups[key]

        # Solver outputs
        w_crisp = solver.derive_weights(p_sub)
        w_fuzzy = solver.derive_weights(f_sub)
        w_crisp = np.array([w_crisp[c] for c in crit])
        w_fuzzy = np.array([w_fuzzy[c] for c in crit])

        # Independent geometric mean on the crisp matrix
        A = np.ones((n, n))
        for r in p_sub.itertuples():
            i, j = idx[r.criterion_i], idx[r.criterion_j]
            A[i, j] = r.comparison_value
            A[j, i] = 1.0 / r.comparison_value
        gm = np.prod(A, axis=1) ** (1.0 / n)
        gm /= gm.sum()

        # Independent Buckley with centroid (l+m+u)/3
        L, M, U = np.ones((n, n)), np.ones((n, n)), np.ones((n, n))
        for r in f_sub.itertuples():
            i, j = idx[r.criterion_i], idx[r.criterion_j]
            L[i, j], M[i, j], U[i, j] = r.l, r.m, r.u
            L[j, i], M[j, i], U[j, i] = 1.0 / r.u, 1.0 / r.m, 1.0 / r.l
        rl, rm, ru = (np.prod(Z, axis=1) ** (1.0 / n) for Z in (L, M, U))
        bk = (rl / ru.sum() + rm / rm.sum() + ru / rl.sum()) / 3.0
        bk /= bk.sum()

        rows.append({
            "key": key,
            "crisp_vs_gm": float(np.abs(w_crisp - gm).max()),
            "fuzzy_vs_buckley": float(np.abs(w_fuzzy - bk).max()),
            "crisp_vs_ref": float(np.abs(w_crisp - w_ref).max()),
            "fuzzy_vs_ref": float(np.abs(w_fuzzy - w_ref).max()),
            "crisp_sum": float(w_crisp.sum()),
            "fuzzy_sum": float(w_fuzzy.sum()),
        })
    return rows


def test_all_420_matrices_covered(results):
    assert len(results) == 420
    assert len({r["key"] for r in results}) == 420


def test_weights_valid(results):
    for r in results:
        assert abs(r["crisp_sum"] - 1.0) < 1e-9, r["key"]
        assert abs(r["fuzzy_sum"] - 1.0) < 1e-9, r["key"]


def test_crisp_mode_matches_independent_geometric_mean(results):
    worst = max(results, key=lambda r: r["crisp_vs_gm"])
    assert worst["crisp_vs_gm"] < EXACT_TOL, worst


def test_fuzzy_mode_matches_independent_buckley(results):
    worst = max(results, key=lambda r: r["fuzzy_vs_buckley"])
    assert worst["fuzzy_vs_buckley"] < EXACT_TOL, worst


def test_crisp_mode_close_to_generator_reference(results):
    gaps = np.array([r["crisp_vs_ref"] for r in results])
    worst = max(results, key=lambda r: r["crisp_vs_ref"])
    assert gaps.mean() < CRISP_MEAN_LIMIT, gaps.mean()
    assert gaps.max() < CRISP_MAX_LIMIT, worst


def test_fuzzy_mode_close_to_generator_reference(results):
    gaps = np.array([r["fuzzy_vs_ref"] for r in results])
    worst = max(results, key=lambda r: r["fuzzy_vs_ref"])
    assert gaps.mean() < FUZZY_MEAN_LIMIT, gaps.mean()
    assert gaps.max() < FUZZY_MAX_LIMIT, worst
