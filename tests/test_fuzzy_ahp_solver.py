"""FuzzyAHPSolver (app/core/fuzzy_ahp.py) and the AHP -> Fuzzy AHP -> TOPSIS/VIKOR pipeline.

Matrices come from AHP_Pairwise of the generated workbook (seed 42, 100 suppliers, 25 buyers,
2018-2023). The workbook has no fuzzy sheet: Fuzzy AHP fuzzifies those crisp judgments.
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from app.core.ahp import AHPSolver
from app.core.fuzzy_ahp import FuzzyAHPSolver, fuzzify_judgment, fuzzify_matrix
from app.core.solver_engine import MCDMSolverEngine
from app.core.topsis import TOPSISSolver
from app.core.vikor import VIKORSolver
from scripts.run_mcdm_pipeline import unqualified_ids, year_scores

EXACT_TOL = 1e-9


@pytest.fixture(scope="module")
def sheets(platform_sheets):
    return platform_sheets


@pytest.fixture(scope="module")
def matrices(sheets):
    """(key, criteria order, stored 9x9 matrix, pairwise rows, AHP_Weights rows) per expert-year."""
    pw, aw = sheets["AHP_Pairwise"], sheets["AHP_Weights"]
    stored_cr = sheets["AHP_Consistency"].set_index(["expert_id", "year"])["CR"]
    pw_groups = dict(tuple(pw.groupby(["expert_id", "year"], sort=False)))
    out = []
    for key, w_sub in aw.groupby(["expert_id", "year"], sort=False):
        crit = list(w_sub["criterion"])
        idx = {c: i for i, c in enumerate(crit)}
        p_sub = pw_groups[key]
        A = np.ones((len(crit), len(crit)))
        for r in p_sub.itertuples(index=False):
            A[idx[r.criterion_i], idx[r.criterion_j]] = r.comparison_value
            A[idx[r.criterion_j], idx[r.criterion_i]] = 1.0 / r.comparison_value
        out.append((key, crit, A, p_sub, w_sub.assign(CR=stored_cr[key])))
    return out


# Crisp and triangular fuzzy scale of relative importance from Methods.tex
METHODS_SCALE = {
    1: (1.0, 1.0, 1.0),
    2: (1.0, 2.0, 3.0),
    3: (2.0, 3.0, 4.0),
    4: (3.0, 4.0, 5.0),
    5: (4.0, 5.0, 6.0),
    6: (5.0, 6.0, 7.0),
    7: (6.0, 7.0, 8.0),
    8: (7.0, 8.0, 9.0),
    9: (9.0, 9.0, 9.0),
}


def _tfn_rows(A: np.ndarray, crit: list[str]) -> pd.DataFrame:
    """Upper-triangle TFNs of a crisp Saaty matrix, read from the Methods.tex scale."""
    rows = []
    n = len(crit)
    for i in range(n):
        for j in range(i + 1, n):
            v = A[i, j]
            k = v if v >= 1 else A[j, i]  # the integer Saaty judgment of the pair
            l, m, u = METHODS_SCALE[int(round(k))]
            if v < 1:
                l, m, u = 1.0 / u, 1.0 / m, 1.0 / l
            rows.append({"criterion_i": crit[i], "criterion_j": crit[j], "l": l, "m": m, "u": u})
    return pd.DataFrame(rows)


# ── Fuzzification of a Saaty judgment ────────────────────────────────────────

@pytest.mark.parametrize("k, expected", METHODS_SCALE.items())
def test_fuzzify_saaty_judgments(k, expected):
    assert fuzzify_judgment(float(k)) == pytest.approx(expected)


@pytest.mark.parametrize("k", [1.0, 1.4, 2.0, 2.5, 3.0, 5.0, 9.0])
def test_fuzzified_reciprocal_is_one_over_u_m_l(k):
    l, m, u = fuzzify_judgment(k)
    assert fuzzify_judgment(1.0 / k) == pytest.approx((1.0 / u, 1.0 / m, 1.0 / l))
    assert l <= m <= u


def test_fuzzify_combined_judgments_are_interpolated_between_scale_values():
    """A combined judgment such as 1.01 stays close to the fuzzy number of 1."""
    assert fuzzify_judgment(1.5) == pytest.approx((1.0, 1.5, 2.0))
    assert fuzzify_judgment(8.5) == pytest.approx((8.0, 8.5, 9.0))
    for k in METHODS_SCALE:
        for near in (k - 1e-9, k + 1e-9):
            if 1 <= near <= 9:
                assert fuzzify_judgment(near) == pytest.approx(METHODS_SCALE[k], abs=1e-6)


def test_fuzzify_rounded_reciprocal_of_9_keeps_tfn_order():
    """A stored 0.1111 means 1/9, but 1/0.1111 lands just above 9."""
    l, m, u = fuzzify_judgment(0.1111)
    assert l <= m <= u
    assert (l, m, u) == pytest.approx((1 / 9, 1 / 9, 1 / 9), abs=1e-4)


@pytest.mark.parametrize("value", [0.0, -1.0, np.nan])
def test_fuzzify_rejects_invalid_input(value):
    with pytest.raises(ValueError):
        fuzzify_judgment(value)


def test_fuzzy_ahp_reproduces_methods_tables():
    """Methods.tex Table 6 fuzzifies into Table 11, and Buckley's method gives the exact weights."""
    crit = ["Price", "Storage", "Camera", "Looks"]
    A = np.array(
        [
            [1.0, 5.0, 4.0, 7.0],
            [1 / 5, 1.0, 1 / 2, 3.0],
            [1 / 4, 2.0, 1.0, 3.0],
            [1 / 7, 1 / 3, 1 / 3, 1.0],
        ]
    )
    table_11 = [
        (4.0, 5.0, 6.0), (3.0, 4.0, 5.0), (6.0, 7.0, 8.0),
        (1 / 3, 1 / 2, 1.0), (2.0, 3.0, 4.0),
        (2.0, 3.0, 4.0),
    ]
    got = fuzzify_matrix(A, crit)
    np.testing.assert_allclose(got[["l", "m", "u"]].to_numpy(), table_11, atol=EXACT_TOL)

    weights = FuzzyAHPSolver().analyze(AHPSolver().analyze(A, crit)).weights
    # Exact values, computed separately; Table 13 carries rounding errors (see test_topsis_ahp.py)
    expected = {"Price": 0.600646, "Storage": 0.137515, "Camera": 0.196858, "Looks": 0.064982}
    for c, w in expected.items():
        assert weights[c] == pytest.approx(w, abs=1e-6), c


def test_fuzzify_matrix_on_stored_matrices(matrices):
    """Matches an independent fuzzification of each stored matrix, up to the 4-decimal reciprocals."""
    for key, crit, A, _, _ in matrices[::30]:
        got = fuzzify_matrix(A, crit)
        expected = _tfn_rows(A, crit)
        assert len(got) == 36, key
        assert list(got["criterion_i"]) == list(expected["criterion_i"])
        assert list(got["criterion_j"]) == list(expected["criterion_j"])
        for col in ("l", "m", "u"):
            np.testing.assert_allclose(got[col], expected[col], atol=1e-3, err_msg=str(key))


# ── Fuzzy weights ────────────────────────────────────────────────────────────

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


# ── Fuzzy AHP runs on the result of crisp AHP ────────────────────────────────

def test_analyze_uses_the_same_matrix_as_ahp(matrices):
    key, crit, A, _, _ = matrices[0]
    ahp_result = AHPSolver().analyze(A, crit)
    fuzzy = FuzzyAHPSolver().analyze(ahp_result)

    expected = FuzzyAHPSolver().derive_weights(fuzzify_matrix(A, crit))
    assert fuzzy.weights == expected, key
    assert fuzzy.ahp_weights == ahp_result.weights
    assert sum(fuzzy.weights.values()) == pytest.approx(1.0, abs=EXACT_TOL)


def test_analyze_report_shows_crisp_fuzzy_shift_and_ranks(matrices):
    _, crit, A, _, _ = max(matrices, key=lambda m: m[4]["CR"].iloc[0])
    ahp_result = AHPSolver().analyze(A, crit)
    fuzzy = FuzzyAHPSolver().analyze(ahp_result)
    table = fuzzy.comparison_df

    assert list(table.columns) == [
        "Criterion", "AHP_Weight", "Fuzzy_L", "Fuzzy_M", "Fuzzy_U", "Fuzzy_Weight",
        "GM_Weight", "Method_Shift", "Fuzzy_Shift", "Shift", "Rank",
    ]
    assert sorted(table["Criterion"]) == sorted(crit)
    for row in table.itertuples(index=False):
        assert row.AHP_Weight == ahp_result.weights[row.Criterion]
        assert row.Fuzzy_Weight == fuzzy.weights[row.Criterion]
        assert row.Shift == pytest.approx(row.Fuzzy_Weight - row.AHP_Weight, abs=EXACT_TOL)
        assert row.Fuzzy_L <= row.Fuzzy_M <= row.Fuzzy_U
        assert fuzzy.criteria_ranks[row.Criterion] == row.Rank
    assert table["Fuzzy_Weight"].is_monotonic_decreasing
    assert list(table["Rank"]) == list(range(1, len(crit) + 1))
    assert table["Shift"].abs().max() > 1e-3  # the uncertainty adjustment is visible


def test_analyze_does_not_depend_on_criterion_order(matrices):
    _, crit, A, _, _ = matrices[3]
    order = list(np.random.default_rng(7).permutation(len(crit)))
    reordered = A[np.ix_(order, order)]
    names = [crit[i] for i in order]
    a = FuzzyAHPSolver().analyze(AHPSolver().analyze(A, crit)).weights
    b = FuzzyAHPSolver().analyze(AHPSolver().analyze(reordered, names)).weights
    for c in crit:
        assert a[c] == pytest.approx(b[c], abs=1e-3), c  # stored reciprocals have 4 decimals


def test_analyze_consistent_matrix_keeps_the_ranking():
    """On a perfectly consistent matrix the fuzzy adjustment must not reorder the criteria."""
    priorities = np.array([8.0, 4.0, 2.0, 1.0])
    A = np.outer(priorities, 1.0 / priorities)
    names = ["A", "B", "C", "D"]
    ahp_result = AHPSolver().analyze(A, names)
    fuzzy = FuzzyAHPSolver().analyze(ahp_result)
    assert ahp_result.cr == pytest.approx(0.0, abs=1e-9)
    assert [ahp_result.weights[c] for c in names] == pytest.approx(list(priorities / priorities.sum()), abs=1e-12)
    assert fuzzy.criteria_ranks == {"A": 1, "B": 2, "C": 3, "D": 4}


# ── Pipeline: AHP -> Fuzzy AHP -> TOPSIS and VIKOR ───────────────────────────

@pytest.mark.parametrize("entity, sheet", [("supplier", "Supplier_Ratings"), ("buyer", "Buyer_Ratings")])
@pytest.mark.parametrize("year", range(2018, 2024))
def test_pipeline_script_only_ranks_qualified_companies(sheets, entity, sheet, year):
    ratings = sheets[sheet]
    ratings = ratings[ratings["year"] == year]
    # A company is unqualified exactly when one of its gated criteria fails
    failed = set(ratings.loc[ratings["gate_status"] == "fail", "entity_id"])

    assert set(unqualified_ids(sheets, entity, year)) == failed
    assert set(year_scores(sheets, entity, year)["ID"]) == set(ratings["entity_id"]) - failed


@pytest.fixture(scope="module")
def ranking_case(sheets, matrices):
    sr = sheets["Supplier_Ratings"]
    scores = sr[sr["year"] == 2023].pivot(index="entity_id", columns="criterion", values="raw_value")
    scores = scores.reset_index().rename(columns={"entity_id": "ID"})
    _, crit, A, _, _ = next(m for m in matrices if m[0] == ("EXP-00001", 2023))
    return scores, crit, A


def test_pipeline_ranks_with_the_final_fuzzy_weights(ranking_case):
    scores, crit, A = ranking_case
    result = MCDMSolverEngine().run_pipeline(A, scores, crit, v=0.5)

    assert result.ahp.weights == AHPSolver().analyze(A, crit).weights
    assert result.final_weights == result.fuzzy_ahp.weights
    pd.testing.assert_frame_equal(result.topsis, TOPSISSolver().solve(result.final_weights, scores))
    pd.testing.assert_frame_equal(result.vikor, VIKORSolver().solve(result.final_weights, scores, v=0.5))
    assert sorted(result.topsis["TOPSIS_Rank"])[0] == 1
    assert sorted(result.vikor["VIKOR_Rank"])[0] == 1


def test_pipeline_with_crisp_ahp_weights_would_differ(ranking_case):
    """The fuzzy step really feeds the ranking: crisp AHP weights give different TOPSIS scores."""
    scores, crit, A = ranking_case
    result = MCDMSolverEngine().run_pipeline(A, scores, crit)
    crisp = TOPSISSolver().solve(result.ahp.weights, scores)
    assert not np.allclose(
        result.topsis.set_index("ID")["TOPSIS_Score"],
        crisp.set_index("ID")["TOPSIS_Score"].reindex(result.topsis["ID"]),
        atol=1e-6,
    )


def test_pipeline_flags_inconsistent_matrix_and_still_completes():
    mat = np.array([[1.0, 9.0, 1 / 9], [1 / 9, 1.0, 9.0], [9.0, 1 / 9, 1.0]])
    names = ["Quality Performance", "Delivery Performance", "Cost / Price Competitiveness"]
    scores = pd.DataFrame({"ID": ["A", "B"], names[0]: [5.0, 7.0], names[1]: [6.0, 4.0], names[2]: [3.0, 8.0]})
    with pytest.warns(UserWarning, match="inconsistent: CR = .* > 0.10"):
        result = MCDMSolverEngine().run_pipeline(mat, scores, names)
    assert result.ahp.is_consistent is False
    assert result.ahp.cr > 0.10
    assert len(result.topsis) == 2 and len(result.vikor) == 2


def test_pipeline_applies_custom_cost_criteria_to_topsis_and_vikor():
    names = ["Price", "Looks"]
    scores = pd.DataFrame({"ID": ["Cheap", "Mid", "Dear"], "Price": [100.0, 200.0, 300.0], "Looks": [5.0, 4.0, 3.0]})
    result = MCDMSolverEngine().run_pipeline(
        np.array([[1.0, 4.0], [0.25, 1.0]]),
        scores,
        names,
        criteria_types={"Price": "cost", "Looks": "benefit"},
    )
    assert list(result.topsis["ID"]) == ["Cheap", "Mid", "Dear"]
    assert list(result.vikor["ID"]) == ["Cheap", "Mid", "Dear"]


def test_pipeline_consistent_matrix_does_not_warn(ranking_case):
    scores, crit, A = ranking_case
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        MCDMSolverEngine().run_pipeline(A, scores, crit)
