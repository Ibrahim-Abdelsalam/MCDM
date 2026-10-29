"""FuzzyAHPSolver (app/core/fuzzy_ahp.py) checked against the generated workbook.

Crisp mode runs on all 420 matrices of AHP_Pairwise (seed 42, 100 suppliers, 25 buyers,
2018-2023). The TFN mode has no fuzzy sheet in the workbook any more, so it is checked
on triangular fuzzy numbers built here from a stored crisp matrix.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from app.core.fuzzy_ahp import FuzzyAHPSolver
from app.core.synthetic import PlatformDatasetGenerator

EXACT_TOL = 1e-9
TOL_4DP = 5e-5 + 1e-12
# Geometric mean vs principal eigenvector, seed 42: mean 0.0028, worst 0.0277
REF_MEAN_LIMIT, REF_MAX_LIMIT = 0.005, 0.035


@pytest.fixture(scope="module")
def sheets():
    return PlatformDatasetGenerator(seed=42).generate_all(100, 25, 2018, 2023)


@pytest.fixture(scope="module")
def matrices(sheets):
    """(key, criteria order, stored 9x9 matrix, pairwise rows, AHP_Weights rows) per expert-year."""
    pw, aw = sheets["AHP_Pairwise"], sheets["AHP_Weights"]
    pw_groups = dict(tuple(pw.groupby(["expert_id", "year"], sort=False)))
    out = []
    for key, w_sub in aw.groupby(["expert_id", "year"], sort=False):
        crit = list(w_sub["criterion"])
        idx = {c: i for i, c in enumerate(crit)}
        p_sub = pw_groups[key]
        A = np.full((len(crit), len(crit)), np.nan)
        for r in p_sub.itertuples(index=False):
            A[idx[r.criterion_i], idx[r.criterion_j]] = r.comparison_value
        out.append((key, crit, A, p_sub, w_sub))
    return out


def _geometric_mean(A: np.ndarray) -> np.ndarray:
    gm = np.prod(A, axis=1) ** (1.0 / A.shape[0])
    return gm / gm.sum()


def _tfn_rows(A: np.ndarray, crit: list[str], half_width: float = 1.0) -> pd.DataFrame:
    """Upper-triangle TFNs around a crisp Saaty matrix: (k-w, k, k+w) clipped to 1..9."""
    rows = []
    n = len(crit)
    for i in range(n):
        for j in range(i + 1, n):
            v = A[i, j]
            k = v if v >= 1 else A[j, i]  # the integer Saaty judgment of the pair
            if k == 1:
                l, m, u = 1.0 / (1.0 + half_width), 1.0, 1.0 + half_width
            else:
                l, m, u = max(1.0, k - half_width), k, min(9.0, k + half_width)
            if v < 1:
                l, m, u = 1.0 / u, 1.0 / m, 1.0 / l
            rows.append({"criterion_i": crit[i], "criterion_j": crit[j], "l": l, "m": m, "u": u})
    return pd.DataFrame(rows)


# ── Crisp mode on the generated workbook ────────────────────────────────────

def test_all_420_matrices_complete(matrices):
    assert len(matrices) == 420
    for key, _, A, p_sub, _ in matrices:
        assert len(p_sub) == 81, key
        assert not np.isnan(A).any(), key


def test_consistency_matches_stored_cr(matrices):
    solver = FuzzyAHPSolver()
    for key, _, _, p_sub, w_sub in matrices:
        res = solver.compute_consistency(p_sub)
        first = w_sub.iloc[0]
        assert res["RI"] == first["RI"], key
        assert res["lambda_max"] == pytest.approx(first["lambda_max"], abs=TOL_4DP), key
        assert res["CI"] == pytest.approx(first["CI"], abs=TOL_4DP), key
        assert res["CR"] == pytest.approx(first["CR"], abs=TOL_4DP), key
        assert res["is_consistent"], key


def test_crisp_weights_equal_geometric_mean_of_stored_matrix(matrices):
    """The stored lower triangle is used as is (not replaced by 1/upper)."""
    solver = FuzzyAHPSolver()
    for key, crit, A, p_sub, _ in matrices:
        w = solver.derive_weights(p_sub)
        w = np.array([w[c] for c in crit])
        assert abs(w.sum() - 1.0) < EXACT_TOL, key
        np.testing.assert_allclose(w, _geometric_mean(A), atol=EXACT_TOL, rtol=0, err_msg=str(key))


def test_crisp_weights_close_to_eigenvector_reference(matrices):
    solver = FuzzyAHPSolver()
    gaps = []
    for _, crit, _, p_sub, w_sub in matrices:
        w = solver.derive_weights(p_sub)
        gaps.append(np.abs(np.array([w[c] for c in crit]) - w_sub["ahp_weight"].to_numpy(float)).max())
    gaps = np.array(gaps)
    assert gaps.mean() < REF_MEAN_LIMIT, gaps.mean()
    assert gaps.max() < REF_MAX_LIMIT, gaps.max()


def test_crisp_input_gives_degenerate_fuzzy_weights(matrices):
    _, crit, _, p_sub, _ = matrices[0]
    fw = FuzzyAHPSolver().derive_fuzzy_weights(p_sub)
    for c in crit:
        l, m, u = fw[c]
        assert l == pytest.approx(m, abs=EXACT_TOL) and m == pytest.approx(u, abs=EXACT_TOL), c


def test_all_ones_matrix_gives_equal_weights_and_zero_cr(matrices):
    ones = [m for m in matrices if np.all(m[2] == 1.0)]
    assert ones, "seed 42 contains all-ones matrices"
    solver = FuzzyAHPSolver()
    for key, crit, _, p_sub, _ in ones:
        w = solver.derive_weights(p_sub)
        np.testing.assert_allclose([w[c] for c in crit], 1.0 / len(crit), atol=EXACT_TOL, err_msg=str(key))
        res = solver.compute_consistency(p_sub)
        assert abs(res["CR"]) < 1e-12 and round(res["CR"], 4) == 0.0, key


# ── TFN mode, on fuzzy numbers built from a stored matrix ────────────────────

@pytest.fixture(scope="module")
def tfn_case(matrices):
    """Most inconsistent stored matrix, widened to TFNs (upper triangle only)."""
    key, crit, A, _, w_sub = max(matrices, key=lambda m: m[4]["CR"].iloc[0])
    return key, crit, A, _tfn_rows(A, crit), float(w_sub["CR"].iloc[0])


def test_tfn_weights_match_independent_buckley(tfn_case):
    key, crit, _, tfn, _ = tfn_case
    n = len(crit)
    idx = {c: i for i, c in enumerate(crit)}
    L, M, U = np.ones((n, n)), np.ones((n, n)), np.ones((n, n))
    for r in tfn.itertuples(index=False):
        i, j = idx[r.criterion_i], idx[r.criterion_j]
        L[i, j], M[i, j], U[i, j] = r.l, r.m, r.u
        L[j, i], M[j, i], U[j, i] = 1.0 / r.u, 1.0 / r.m, 1.0 / r.l
    rl, rm, ru = (np.prod(Z, axis=1) ** (1.0 / n) for Z in (L, M, U))
    wl, wm, wu = rl / ru.sum(), rm / rm.sum(), ru / rl.sum()
    crisp = (wl + wm + wu) / 3.0
    crisp /= crisp.sum()

    solver = FuzzyAHPSolver()
    w = solver.derive_weights(tfn)
    np.testing.assert_allclose([w[c] for c in crit], crisp, atol=EXACT_TOL, rtol=0, err_msg=str(key))
    fw = solver.derive_fuzzy_weights(tfn)
    np.testing.assert_allclose([fw[c] for c in crit], np.column_stack([wl, wm, wu]), atol=EXACT_TOL, rtol=0)
    for c in crit:
        assert fw[c][0] <= fw[c][1] <= fw[c][2], c


def test_tfn_modal_consistency_equals_crisp_matrix(tfn_case):
    """Defuzzifying with m gives back the crisp matrix (up to the 4-decimal reciprocals)."""
    key, _, _, tfn, stored_cr = tfn_case
    res = FuzzyAHPSolver().compute_consistency(tfn, defuzz_method="modal")
    assert res["CR"] == pytest.approx(stored_cr, abs=1e-3), key
    for method in ("graded_mean", "triangular_mean"):
        other = FuzzyAHPSolver().compute_consistency(tfn, defuzz_method=method)
        assert other["CR"] >= 0.0 and np.isfinite(other["CR"]), method


def test_invalid_tfn_ordering_rejected():
    bad = pd.DataFrame([{"criterion_i": "A", "criterion_j": "B", "l": 3.0, "m": 2.0, "u": 4.0}])
    with pytest.raises(ValueError, match="TFN ordering"):
        FuzzyAHPSolver().derive_weights(bad)


# ── Ranking on the generated supplier ratings ────────────────────────────────

@pytest.fixture(scope="module")
def ranking_case(sheets, matrices):
    sr = sheets["Supplier_Ratings"]
    scores = sr[sr["year"] == 2023].pivot(index="entity_id", columns="criterion", values="raw_value")
    scores = scores.reset_index().rename(columns={"entity_id": "ID"})
    p_sub = next(m[3] for m in matrices if m[0] == ("EXP-00001", 2023))
    weights = FuzzyAHPSolver().derive_weights(p_sub)
    return scores, weights


def test_solve_sum_normalization_matches_manual(ranking_case):
    scores, weights = ranking_case
    with pytest.warns(UserWarning, match="Normalization Note"):
        res = FuzzyAHPSolver().solve(weights, scores, normalization="sum")

    crit = list(weights)
    X = scores[crit].to_numpy(float)
    is_cost = np.array([c == "Cost / Price Competitiveness" for c in crit])
    norm = np.where(is_cost, (1.0 / X) / (1.0 / X).sum(axis=0), X / X.sum(axis=0))
    w = np.array([weights[c] for c in crit])
    expected = pd.Series(norm @ (w / w.sum()), index=scores["ID"])

    got = res.set_index("ID")
    assert len(got) == len(scores)
    np.testing.assert_allclose(got["Fuzzy_AHP_Score"].reindex(expected.index), expected, atol=EXACT_TOL)
    assert got["Fuzzy_AHP_Rank"].min() == 1
    assert got["Fuzzy_AHP_Score"].idxmax() == got["Fuzzy_AHP_Rank"].idxmin()


def _minmax_scores(scores: pd.DataFrame, weights: dict, cost: set[str]) -> pd.Series:
    crit = list(weights)
    X = scores[crit].to_numpy(float)
    lo, hi = X.min(axis=0), X.max(axis=0)
    is_cost = np.array([c in cost for c in crit])
    norm = np.where(is_cost, (hi - X) / (hi - lo), (X - lo) / (hi - lo))
    w = np.array([weights[c] for c in crit])
    return pd.Series(norm @ (w / w.sum()), index=scores["ID"])


def test_solve_minmax_normalization_matches_manual(ranking_case):
    scores, weights = ranking_case
    with pytest.warns(UserWarning, match="Normalization Note"):
        res = FuzzyAHPSolver().solve(weights, scores)

    expected = _minmax_scores(scores, weights, {"Cost / Price Competitiveness"})
    got = res.set_index("ID")
    np.testing.assert_allclose(got["Fuzzy_AHP_Score"].reindex(expected.index), expected, atol=EXACT_TOL)
    assert got["Fuzzy_AHP_Rank"].min() == 1
    assert got["Fuzzy_AHP_Score"].idxmax() == got["Fuzzy_AHP_Rank"].idxmin()


def test_solve_minmax_respects_criteria_types_override(ranking_case):
    """criteria_types overrides the registered direction (here: Quality treated as cost)."""
    scores, weights = ranking_case
    override = {"Quality Performance": "cost"}
    with pytest.warns(UserWarning):
        res = FuzzyAHPSolver().solve(weights, scores, criteria_types=override)

    expected = _minmax_scores(scores, weights, {"Cost / Price Competitiveness", "Quality Performance"})
    got = res.set_index("ID")["Fuzzy_AHP_Score"].reindex(expected.index)
    np.testing.assert_allclose(got, expected, atol=EXACT_TOL)


def test_solve_with_fuzzy_weights_ranks_like_their_centroids(ranking_case):
    """TFN weights give the same ranking as crisp weights equal to their centroids."""
    scores, weights = ranking_case
    tfn = {c: (0.8 * w, w, 1.2 * w) for c, w in weights.items()}
    with pytest.warns(UserWarning):
        fuzzy = FuzzyAHPSolver().solve(tfn, scores).set_index("ID")
        crisp = FuzzyAHPSolver().solve(weights, scores).set_index("ID")
    assert (fuzzy["Fuzzy_AHP_Rank"] == crisp["Fuzzy_AHP_Rank"].reindex(fuzzy.index)).all()
