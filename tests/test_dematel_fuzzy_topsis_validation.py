"""DEMATELSolver and FuzzyTOPSISSolver checked against independent calculations.

Brought from integration branch (app/core/dematel.py, app/core/fuzzy_topsis.py). Known issues are
pinned as strict xfails, so a test starts failing once the issue is fixed and the marker
can be removed.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import spearmanr

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from app.core.dematel import DEMATELSolver
from app.core.exceptions import FuzzyTOPSISValidationError, SingularMatrixError
from app.core.fuzzy_topsis import FuzzyTOPSISSolver
from app.core.synthetic import PlatformDatasetGenerator
from app.core.topsis import TOPSISSolver

EXACT_TOL = 1e-12


def _random_direct_matrix(rng: np.random.Generator, n: int) -> np.ndarray:
    z = rng.integers(0, 5, size=(n, n)).astype(float)
    np.fill_diagonal(z, 0.0)
    if z.sum() == 0:
        z[0, 1] = 1.0
    return z


# ── DEMATEL ──────────────────────────────────────────────────────────────────

def test_dematel_total_relation_equals_power_series():
    """T = X + X^2 + X^3 + ... with X = Z / max(max row sum, max column sum)."""
    rng = np.random.default_rng(1)
    for n in (3, 5, 9, 15):
        for _ in range(10):
            z = _random_direct_matrix(rng, n)
            res = DEMATELSolver().analyze(z)
            s = max(z.sum(axis=1).max(), z.sum(axis=0).max())
            x = z / s
            t, power = np.zeros_like(x), np.eye(n)
            for _ in range(3000):
                power = power @ x
                t += power
            assert res.scale_factor == s
            np.testing.assert_allclose(res.normalized_matrix, x, atol=EXACT_TOL)
            np.testing.assert_allclose(res.total_relation_matrix, t, atol=1e-10)


def test_dematel_outputs_follow_from_total_relation():
    rng = np.random.default_rng(2)
    z = _random_direct_matrix(rng, 9)
    res = DEMATELSolver().analyze(z, criteria_names=[f"K{i}" for i in range(9)])
    t = res.total_relation_matrix
    d, r = t.sum(axis=1), t.sum(axis=0)
    np.testing.assert_allclose(res.d_vector, d, atol=EXACT_TOL)
    np.testing.assert_allclose(res.r_vector, r, atol=EXACT_TOL)
    np.testing.assert_allclose(res.prominence, d + r, atol=EXACT_TOL)
    np.testing.assert_allclose(res.relation, d - r, atol=EXACT_TOL)
    w = np.array([res.weights[f"K{i}"] for i in range(9)])
    np.testing.assert_allclose(w, (d + r) / (d + r).sum(), atol=EXACT_TOL)
    assert res.threshold == pytest.approx(t.mean(), abs=EXACT_TOL)
    expected_groups = ["Cause (Dispatcher)" if v > 0 else "Effect (Receiver)" for v in d - r]
    assert res.causal_group == expected_groups


def test_dematel_max_row_normalization():
    z = np.array([[0, 1, 1], [4, 0, 0], [4, 0, 0]], float)  # max row 4, max column 8
    res = DEMATELSolver().analyze(z, norm_method="max_row")
    assert res.scale_factor == 4.0
    default = DEMATELSolver().analyze(z)
    assert default.scale_factor == 8.0


def test_dematel_group_average_of_arrays():
    rng = np.random.default_rng(3)
    experts = [_random_direct_matrix(rng, 5) for _ in range(4)]
    res = DEMATELSolver().analyze(experts, is_group=True)
    np.testing.assert_allclose(res.direct_matrix, np.mean(experts, axis=0), atol=EXACT_TOL)


def test_dematel_equal_row_sums_raise_singular():
    """Limitation of s = 1 / max sum: equal row sums make X row-stochastic, so I - X is singular."""
    uniform = np.full((4, 4), 2.0)
    np.fill_diagonal(uniform, 0.0)
    with pytest.raises(SingularMatrixError):
        DEMATELSolver().analyze(uniform)


_NAMES = ["A", "B", "C"]
_Z = np.array([[0, 3, 0], [0, 0, 2], [4, 0, 0]], float)


@pytest.mark.xfail(strict=True, reason="DataFrame row labels are ignored; rows are read by position")
def test_dematel_dataframe_rows_matched_by_label():
    df = pd.DataFrame(_Z, index=_NAMES, columns=_NAMES)
    reordered = df.loc[["B", "C", "A"]]  # same judgments, rows listed in another order
    w1 = DEMATELSolver().derive_weights(df)
    w2 = DEMATELSolver().derive_weights(reordered)
    assert w1 == pytest.approx(w2)


@pytest.mark.xfail(strict=True, reason="group averaging aligns expert DataFrames by position, not by name")
def test_dematel_group_dataframes_matched_by_label():
    df = pd.DataFrame(_Z, index=_NAMES, columns=_NAMES)
    same_expert_other_order = df.loc[["B", "C", "A"], ["B", "C", "A"]]
    res = DEMATELSolver().analyze([df, same_expert_other_order], is_group=True)
    np.testing.assert_allclose(res.direct_matrix, _Z)


# ── Fuzzy TOPSIS ─────────────────────────────────────────────────────────────

def _reference_fuzzy_topsis(x: np.ndarray, w: np.ndarray, benefit: np.ndarray) -> np.ndarray:
    """Independent implementation of the Methods.tex procedure (TFNs, vertex distance)."""
    m, n, _ = x.shape
    r = np.empty_like(x)
    for j in range(n):
        if benefit[j]:
            r[:, j] = x[:, j] / x[:, j, 2].max()
        else:
            r[:, j] = x[:, j, 0].min() / x[:, j, ::-1]
    v = r * w[None]
    # FPIS: highest upper bound (then middle, lower); FNIS: lowest lower bound (then middle, upper)
    fpis = np.array([v[np.lexsort((v[:, j, 0], v[:, j, 1], v[:, j, 2]))[-1], j] for j in range(n)])
    fnis = np.array([v[np.lexsort((v[:, j, 2], v[:, j, 1], v[:, j, 0]))[0], j] for j in range(n)])
    d_plus = np.sqrt(((v - fpis[None]) ** 2).mean(axis=2)).sum(axis=1)
    d_minus = np.sqrt(((v - fnis[None]) ** 2).mean(axis=2)).sum(axis=1)
    total = d_plus + d_minus
    # An alternative that is both FPIS and FNIS in every column has no distance at all; CC = 0
    return np.divide(d_minus, total, out=np.zeros_like(total), where=total > EXACT_TOL)


def test_fuzzy_topsis_matches_independent_calculation():
    rng = np.random.default_rng(4)
    for _ in range(200):
        m, n = int(rng.integers(2, 12)), int(rng.integers(2, 8))
        x = np.sort(rng.uniform(1.0, 10.0, (m, n, 3)), axis=2)
        w = np.sort(rng.uniform(0.05, 1.0, (n, 3)), axis=1)
        benefit = rng.random(n) > 0.3
        types = ["benefit" if b else "cost" for b in benefit]
        res = FuzzyTOPSISSolver().analyze(x.tolist(), [tuple(row) for row in w], types)
        np.testing.assert_allclose(res.closeness_coefficients, _reference_fuzzy_topsis(x, w, benefit),
                                   atol=EXACT_TOL)


def test_fuzzy_topsis_weight_scale_does_not_matter():
    x = np.sort(np.random.default_rng(5).uniform(1.0, 10.0, (6, 4, 3)), axis=2).tolist()
    small = FuzzyTOPSISSolver().analyze(x, [0.1, 0.2, 0.3, 0.4]).closeness_coefficients
    large = FuzzyTOPSISSolver().analyze(x, [1.0, 2.0, 3.0, 4.0]).closeness_coefficients
    np.testing.assert_allclose(small, large, atol=EXACT_TOL)


def test_fuzzy_topsis_group_linguistic_ratings_aggregate():
    ratings = [[["A", "H"], ["L", "A"]], [["VL", "L"], ["VH", "H"]]]
    got = FuzzyTOPSISSolver.aggregate_group_ratings(ratings)
    expected = np.array([[[3, 6, 9], [1, 4, 7]], [[1, 2, 5], [5, 8, 9]]], float)
    np.testing.assert_allclose(got, expected)


@pytest.mark.xfail(strict=True, reason="cells holding K TFNs form a 4-D array that is read as (K, m, n, 3)")
def test_fuzzy_topsis_cells_with_k_tfns_aggregate_per_cell():
    cells = [[[(3, 5, 7), (5, 7, 9)], [(1, 3, 5), (3, 5, 7)], [(5, 7, 9), (7, 9, 9)]],
             [[(1, 1, 3), (1, 3, 5)], [(7, 9, 9), (5, 7, 9)], [(3, 5, 7), (3, 5, 7)]]]
    words = [[["A", "H"], ["L", "A"], ["H", "VH"]], [["VL", "L"], ["VH", "H"], ["A", "A"]]]
    np.testing.assert_allclose(FuzzyTOPSISSolver.aggregate_group_ratings(cells),
                               FuzzyTOPSISSolver.aggregate_group_ratings(words))


@pytest.mark.xfail(strict=True, reason="solve() returns a new 0..m-1 index, not the input index")
def test_fuzzy_topsis_solve_keeps_input_index():
    scores = pd.DataFrame({"ID": ["x", "y", "z"], "Quality Performance": [5.0, 9.0, 7.0]},
                          index=[10, 20, 30])
    res = FuzzyTOPSISSolver().solve({"Quality Performance": 1.0}, scores)
    assert sorted(res.index) == [10, 20, 30]


@pytest.mark.xfail(strict=True, reason="fuzzify_scalars maps any number, even outside 1-10, without an error")
def test_fuzzify_scalars_rejects_values_outside_1_to_10():
    scores = pd.DataFrame({"ID": [1, 2, 3], "Quality Performance": [-5.0, 0.0, 42.0]})
    with pytest.raises(FuzzyTOPSISValidationError):
        FuzzyTOPSISSolver().solve({"Quality Performance": 1.0}, scores, fuzzify_scalars=True)


# ── Fuzzy TOPSIS on the generated workbook ───────────────────────────────────

@pytest.fixture(scope="module")
def sheets():
    return PlatformDatasetGenerator(seed=42).generate_all(100, 25, 2018, 2023)


def _year_case(sheets, entity: str, year: int):
    ratings = sheets["Supplier_Ratings" if entity == "supplier" else "Buyer_Ratings"]
    scores = (ratings[ratings["year"] == year]
              .pivot(index="entity_id", columns="criterion", values="raw_value")
              .reset_index().rename(columns={"entity_id": "ID"}))
    aw = sheets["AHP_Weights"]
    weights = (aw[(aw["entity_type"] == entity) & (aw["year"] == year)]
               .groupby("criterion")["ahp_weight"].mean().to_dict())
    return scores, weights


@pytest.mark.parametrize("entity", ["supplier", "buyer"])
@pytest.mark.parametrize("year", [2018, 2023])
def test_fuzzy_topsis_on_generated_ratings(sheets, entity, year):
    scores, weights = _year_case(sheets, entity, year)
    res = FuzzyTOPSISSolver().solve(weights, scores).set_index("ID")

    crit = list(weights)
    x = scores[crit].to_numpy(float)
    benefit = np.array([c != "Cost / Price Competitiveness" for c in crit])
    w = np.array([weights[c] for c in crit])
    expected = _reference_fuzzy_topsis(np.repeat(x[:, :, None], 3, axis=2),
                                       np.repeat(w[:, None], 3, axis=1), benefit)
    np.testing.assert_allclose(res.loc[scores["ID"], "Fuzzy_TOPSIS_Score"], expected, atol=EXACT_TOL)

    classic = TOPSISSolver().solve(weights, scores).set_index("ID")
    rho = spearmanr(res["Fuzzy_TOPSIS_Rank"], classic.loc[res.index, "TOPSIS_Rank"])[0]
    assert rho > 0.97, rho
