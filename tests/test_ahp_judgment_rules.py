"""Judgment rules, tfn_delta and group weights in the AHP and Fuzzy AHP solvers."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.core import data_generator
from app.core.ahp import SAATY_RI_TABLE, AHPSolver, random_index, round_to_saaty_scale
from app.core.fuzzy_ahp import FuzzyAHPSolver, aggregate_expert_tfns, average_expert_weights, fuzzify_judgment, fuzzify_matrix
from app.core.solver_engine import MCDMSolverEngine
from scripts.run_mcdm_pipeline import expert_matrices

NAMES = ["A", "B", "C"]
CLASSIC = np.array([[1.0, 3.0, 5.0], [1 / 3, 1.0, 3.0], [1 / 5, 1 / 3, 1.0]])
PHONES = ["Price", "Storage", "Camera", "Looks"]
TABLE_6 = np.array([[1, 5, 4, 7], [1 / 5, 1, 1 / 2, 3], [1 / 4, 2, 1, 3], [1 / 7, 1 / 3, 1 / 3, 1]], dtype=float)
SECOND_EXPERT = np.array([[1.0, 2.0, 7.0], [1 / 2, 1.0, 1.0], [1 / 7, 1.0, 1.0]])


def crisp_rows(rows) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["criterion_i", "criterion_j", "comparison_value"])


def tfn_rows(rows) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["criterion_i", "criterion_j", "l", "m", "u"])


UPPER = [("A", "B", 3.0), ("A", "C", 5.0), ("B", "C", 3.0)]
UPPER_TFN = [("A", "B", 2.0, 3.0, 4.0), ("A", "C", 4.0, 5.0, 6.0), ("B", "C", 2.0, 3.0, 4.0)]


def buckley(l: np.ndarray, m: np.ndarray, u: np.ndarray) -> np.ndarray:
    """Buckley's method, written separately from the solver."""
    n = len(l)
    r = [np.prod(x, axis=1) ** (1 / n) for x in (l, m, u)]
    coa = (r[0] / r[2].sum() + r[1] / r[1].sum() + r[2] / r[0].sum()) / 3
    return coa / coa.sum()


def tfn_matrices(matrix: np.ndarray, delta: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """TFN matrices from the Methods.tex rule, written separately from the solver."""
    n = len(matrix)
    l, m, u = np.ones((n, n)), np.ones((n, n)), np.ones((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            v = matrix[i, j]
            k = round(v if v >= 1 else 1 / v)
            low, up = (k, k) if k in (1, 9) else (max(1, k - delta), min(9, k + delta))
            t = (low, k, up) if v >= 1 else (1 / up, 1 / k, 1 / low)
            l[i, j], m[i, j], u[i, j] = t
            l[j, i], m[j, i], u[j, i] = 1 / t[2], 1 / t[1], 1 / t[0]
    return l, m, u


# ── AHP input rules ──────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "bad, message",
    [
        (crisp_rows(UPPER[:2]), "missing"),
        (crisp_rows(UPPER + [UPPER[0]]), "Duplicate"),
        (crisp_rows(UPPER + [("B", "A", 9.0)]), "reciprocal"),
        (crisp_rows([("A", "B", 50.0), ("A", "C", 5.0), ("B", "C", 3.0)]), "Saaty's scale"),
        (crisp_rows(UPPER + [("A", "A", 5.0)]), "diagonal"),
        (np.array([[1, 3, 5], [3, 1, 3], [5, 3, 1]], dtype=float), "reciprocal"),
        (np.array([[5, 3, 5], [1 / 3, 5, 3], [1 / 5, 1 / 3, 5]]), "diagonal"),
        (np.array([[1, 50, 200], [1 / 50, 1, 4], [1 / 200, 1 / 4, 1]]), "Saaty's scale"),
        (np.array([[1.0, 3.0], [2.0, 1.0]]), "reciprocal"),
        (np.array([[1.0, 3.0, 5.0], [1 / 3, 1.0, 3.0], [0.14, 1 / 3, 1.0]]), "reciprocal"),
    ],
)
@pytest.mark.parametrize("method", ["analyze", "derive_weights", "compute_consistency"])
def test_ahp_rejects_invalid_judgments(bad, message, method):
    with pytest.raises(ValueError, match=message):
        getattr(AHPSolver(), method)(bad)


def test_ahp_one_missing_pair_of_36_is_rejected(platform_sheets):
    pairs = platform_sheets["AHP_Pairwise"]
    one = pairs[(pairs["expert_id"] == "EXP-00001") & (pairs["year"] == 2018)]
    assert len(one) == 36
    AHPSolver().analyze(one)
    with pytest.raises(ValueError, match="1 pairwise judgment"):
        AHPSolver().analyze(one.iloc[1:])


@pytest.mark.parametrize(
    "matrix",
    [
        [[1, 3, 5], [0.3333, 1, 3], [0.2, 0.3333, 1]],
        [[1, 3, 5], [0.333, 1, 3], [0.2, 0.333, 1]],
        [[1, 7, 9], [0.1429, 1, 3], [0.1111, 0.3333, 1]],
        [[1, 7, 9], [0.142, 1, 3], [0.111, 0.333, 1]],
        [[1, 1.7, 2.3], [1 / 1.7, 1, 1.4], [1 / 2.3, 1 / 1.4, 1]],
    ],
)
def test_rounded_reciprocals_and_combined_judgments_are_accepted(matrix):
    result = AHPSolver().analyze(np.array(matrix, dtype=float), NAMES)
    assert sum(result.weights.values()) == pytest.approx(1)
    assert sum(FuzzyAHPSolver().analyze(result).weights.values()) == pytest.approx(1)


def test_long_format_with_both_directions_is_accepted():
    both = crisp_rows(UPPER + [("B", "A", 1 / 3), ("C", "A", 0.2), ("C", "B", 0.3333)])
    reference = AHPSolver().derive_weights(crisp_rows(UPPER))
    assert AHPSolver().derive_weights(both) == pytest.approx(reference, abs=1e-4)


def test_square_dataframe_rows_are_matched_to_columns_by_name():
    reference = AHPSolver().derive_weights(CLASSIC, NAMES)
    frame = pd.DataFrame(CLASSIC, columns=NAMES, index=NAMES)
    assert AHPSolver().derive_weights(frame.loc[["C", "A", "B"]]) == pytest.approx(reference)
    assert AHPSolver().derive_weights(pd.DataFrame(CLASSIC, columns=NAMES)) == pytest.approx(reference)


def test_square_dataframe_with_unknown_row_labels_is_rejected():
    with pytest.raises(ValueError, match="row labels"):
        AHPSolver().derive_weights(pd.DataFrame(CLASSIC, columns=NAMES, index=["A", "B", "X"]))


def test_duplicate_criterion_names_are_rejected():
    with pytest.raises(ValueError, match="unique"):
        AHPSolver().derive_weights(CLASSIC, ["A", "A", "B"])


@pytest.mark.parametrize("n, ri", [(9, 1.45), (10, 1.49), (11, 1.51), (12, 1.48), (13, 1.56), (14, 1.57), (15, 1.59)])
def test_random_index_uses_the_published_table(n, ri):
    assert random_index(n) == SAATY_RI_TABLE[n] == ri
    assert AHPSolver().analyze(np.ones((n, n))).ri == ri


def test_random_index_beyond_the_table_is_rejected():
    with pytest.raises(ValueError, match="Random Index"):
        AHPSolver().analyze(np.ones((16, 16)))


def test_expert_matrices_are_checked_before_they_are_combined():
    with pytest.raises(ValueError, match="reciprocal"):
        AHPSolver.aggregate_expert_matrices([CLASSIC, np.array([[1, 3, 5], [3, 1, 3], [5, 3, 1]], dtype=float)])


# ── Fuzzy AHP input rules ────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "bad, message",
    [
        (tfn_rows(UPPER_TFN[:2]), "missing"),
        (tfn_rows(UPPER_TFN + [UPPER_TFN[0]]), "Duplicate"),
        (tfn_rows(UPPER_TFN + [("B", "A", 8.0, 9.0, 9.0)]), "reciprocal"),
        (tfn_rows([("A", "B", 40.0, 50.0, 60.0)] + UPPER_TFN[1:]), "Saaty's scale"),
        (tfn_rows(UPPER_TFN + [("A", "A", 2.0, 3.0, 4.0)]), "diagonal"),
    ],
)
@pytest.mark.parametrize("method", ["derive_weights", "derive_fuzzy_weights", "compute_consistency"])
def test_fuzzy_rejects_invalid_judgments(bad, message, method):
    with pytest.raises(ValueError, match=message):
        getattr(FuzzyAHPSolver(), method)(bad)


def test_fuzzy_accepts_rounded_reciprocal_tfns():
    rows = UPPER_TFN + [("B", "A", 0.25, 0.3333, 0.5), ("C", "A", 0.1667, 0.2, 0.25), ("C", "B", 0.25, 0.3333, 0.5)]
    reference = FuzzyAHPSolver().derive_weights(tfn_rows(UPPER_TFN))
    assert FuzzyAHPSolver().derive_weights(tfn_rows(rows)) == pytest.approx(reference, abs=1e-3)


@pytest.mark.parametrize("value", [20.0, 0.01, 0.0, -1.0, np.nan])
def test_fuzzify_judgment_rejects_values_off_the_scale(value):
    with pytest.raises(ValueError):
        fuzzify_judgment(value)


def test_fuzzify_matrix_rejects_a_non_reciprocal_matrix():
    with pytest.raises(ValueError, match="reciprocal"):
        fuzzify_matrix(np.array([[1, 3, 5], [3, 1, 3], [5, 3, 1]], dtype=float), NAMES)


# ── tfn_delta ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "value, delta, expected",
    [
        (3, 2, (1, 3, 5)), (5, 2, (3, 5, 7)), (2, 2, (1, 2, 4)), (8, 2, (6, 8, 9)), (1, 2, (1, 1, 1)), (9, 2, (9, 9, 9)),
        (3, 0, (3, 3, 3)), (1, 0, (1, 1, 1)), (9, 0, (9, 9, 9)), (0.5, 2, (1 / 4, 1 / 2, 1)), (1 / 9, 2, (1 / 9, 1 / 9, 1 / 9)),
    ],
)
def test_fuzzify_judgment_follows_tfn_delta(value, delta, expected):
    assert fuzzify_judgment(value, delta) == pytest.approx(expected)


@pytest.mark.parametrize("delta", [0, 0.5, 1, 2, 3])
def test_solver_and_generator_agree_on_every_saaty_judgment(delta):
    for k in range(1, 10):
        for value in (float(k), 1 / k):
            assert fuzzify_judgment(value, delta) == pytest.approx(data_generator.tfn_from_judgment(value, delta))


def test_negative_tfn_delta_is_rejected():
    with pytest.raises(ValueError, match="tfn_delta"):
        fuzzify_judgment(3.0, -1)


@pytest.mark.parametrize("delta", [0, 1, 2, 3])
def test_analyze_honours_tfn_delta(delta):
    result = FuzzyAHPSolver().analyze(AHPSolver().analyze(TABLE_6, PHONES), tfn_delta=delta)
    expected = buckley(*tfn_matrices(TABLE_6, delta))
    assert [result.weights[c] for c in PHONES] == pytest.approx(list(expected), abs=1e-12)


def test_tfn_delta_zero_gives_the_plain_geometric_mean():
    result = FuzzyAHPSolver().analyze(AHPSolver().analyze(TABLE_6, PHONES), tfn_delta=0)
    geometric = np.prod(TABLE_6, axis=1) ** (1 / 4)
    assert [result.weights[c] for c in PHONES] == pytest.approx(list(geometric / geometric.sum()), abs=1e-12)


def test_tfn_delta_reaches_the_pipeline():
    names = ["Quality Performance", "Delivery Performance", "Cost / Price Competitiveness"]
    scores = pd.DataFrame({"ID": ["A", "B"], names[0]: [5.0, 7.0], names[1]: [6.0, 4.0], names[2]: [3.0, 8.0]})
    engine = MCDMSolverEngine()
    default = engine.run_pipeline(CLASSIC, scores, names)
    wider = engine.run_pipeline(CLASSIC, scores, names, tfn_delta=2)
    assert default.final_weights == engine.run_pipeline(CLASSIC, scores, names, tfn_delta=1).final_weights
    assert wider.final_weights != default.final_weights
    assert wider.ahp.weights == default.ahp.weights
    assert wider.final_weights == FuzzyAHPSolver().analyze(wider.ahp, tfn_delta=2).weights


# ── Consistency of fuzzy judgments ───────────────────────────────────────────

def _flipped(rows: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({"criterion_i": rows.criterion_j, "criterion_j": rows.criterion_i, "l": 1 / rows.u, "m": 1 / rows.m, "u": 1 / rows.l})


def test_default_fuzzy_consistency_matches_crisp_cr():
    rows = fuzzify_matrix(TABLE_6, PHONES)
    assert FuzzyAHPSolver().compute_consistency(rows)["CR"] == pytest.approx(AHPSolver().analyze(TABLE_6, PHONES).cr, abs=1e-12)


@pytest.mark.parametrize("method", ["modal", "graded_mean", "triangular_mean"])
def test_fuzzy_consistency_does_not_depend_on_how_pairs_are_stored(method):
    rows = fuzzify_matrix(TABLE_6, PHONES)
    upper = FuzzyAHPSolver().compute_consistency(rows, defuzz_method=method)["CR"]
    assert FuzzyAHPSolver().compute_consistency(_flipped(rows), defuzz_method=method)["CR"] == pytest.approx(upper, abs=1e-12)
    both = pd.concat([rows, _flipped(rows)], ignore_index=True)
    assert FuzzyAHPSolver().compute_consistency(both, defuzz_method=method)["CR"] == pytest.approx(upper, abs=1e-12)


def test_unknown_defuzz_method_is_rejected():
    with pytest.raises(ValueError, match="defuzz_method"):
        FuzzyAHPSolver().compute_consistency(tfn_rows(UPPER_TFN), defuzz_method="median")


# ── Several experts ──────────────────────────────────────────────────────────

def test_aggregate_expert_tfns_is_the_geometric_mean_of_their_tfns():
    rows = aggregate_expert_tfns([CLASSIC, SECOND_EXPERT], NAMES)
    first = rows[(rows.criterion_i == "A") & (rows.criterion_j == "B")].iloc[0]
    # A vs B: expert 1 says 3 -> (2, 3, 4), expert 2 says 2 -> (1, 2, 3)
    assert (first.l, first.m, first.u) == pytest.approx((np.sqrt(2), np.sqrt(6), np.sqrt(12)))
    second = rows[(rows.criterion_i == "B") & (rows.criterion_j == "C")].iloc[0]
    # B vs C: expert 1 says 3 -> (2, 3, 4), expert 2 says 1 -> (1, 1, 1)
    assert (second.l, second.m, second.u) == pytest.approx((np.sqrt(2), np.sqrt(3), 2.0))


def test_group_fuzzy_ahp_matches_a_separate_calculation():
    experts = [CLASSIC, SECOND_EXPERT]
    combined = AHPSolver.aggregate_expert_matrices(experts)
    ahp_result = AHPSolver().analyze(combined, NAMES)
    result = FuzzyAHPSolver().analyze(ahp_result, expert_matrices=experts)

    parts = [tfn_matrices(m, 1) for m in experts]
    l, m, u = (np.exp(np.mean(np.log([p[i] for p in parts]), axis=0)) for i in range(3))
    assert [result.weights[c] for c in NAMES] == pytest.approx(list(buckley(l, m, u)), abs=1e-12)
    # The middle values are the combined crisp judgments, so both steps start from the same matrix
    np.testing.assert_allclose(m, combined, atol=1e-12)
    assert result.ahp_weights == ahp_result.weights


def test_group_pipeline_on_generated_data(platform_sheets):
    matrices, crits, _ = expert_matrices(platform_sheets, "supplier", 2023)
    ratings = platform_sheets["Supplier_Ratings"]
    scores = ratings[ratings["year"] == 2023].pivot(index="entity_id", columns="criterion", values="raw_value").reset_index().rename(columns={"entity_id": "ID"})
    result = MCDMSolverEngine().run_group_pipeline(matrices, scores, crits)

    assert result.ahp.weights == AHPSolver().analyze(AHPSolver.aggregate_expert_matrices(matrices), crits).weights
    assert result.final_weights == FuzzyAHPSolver().analyze(result.ahp, expert_matrices=matrices).weights
    assert sum(result.final_weights.values()) == pytest.approx(1)
    parts = [tfn_matrices(m, 1) for m in matrices]
    l, m, u = (np.exp(np.mean(np.log([p[i] for p in parts]), axis=0)) for i in range(3))
    assert [result.final_weights[c] for c in crits] == pytest.approx(list(buckley(l, m, u)), abs=1e-12)


# ── The shift split into its method and fuzzy parts ──────────────────────────

def _table(matrix, names, **kwargs):
    return FuzzyAHPSolver().analyze(AHPSolver().analyze(matrix, names), **kwargs).comparison_df.set_index("Criterion")


def test_gm_weight_is_the_plain_geometric_mean_and_the_parts_add_up():
    table = _table(TABLE_6, PHONES)
    geometric = np.prod(TABLE_6, axis=1) ** (1 / 4)
    geometric = geometric / geometric.sum()
    assert list(table.loc[PHONES, "GM_Weight"]) == pytest.approx(list(geometric), abs=1e-12)
    np.testing.assert_allclose(table.GM_Weight - table.AHP_Weight, table.Method_Shift, atol=1e-12)
    np.testing.assert_allclose(table.Fuzzy_Weight - table.GM_Weight, table.Fuzzy_Shift, atol=1e-12)
    np.testing.assert_allclose(table.Method_Shift + table.Fuzzy_Shift, table.Shift, atol=1e-12)


def test_consistent_matrix_has_no_method_shift():
    priorities = np.array([8.0, 4.0, 2.0, 1.0])
    table = _table(np.outer(priorities, 1 / priorities), PHONES)
    assert table.Method_Shift.abs().max() < 1e-12
    assert table.Fuzzy_Shift.abs().max() > 1e-3


def test_tfn_delta_zero_has_no_fuzzy_shift():
    table = _table(TABLE_6, PHONES, tfn_delta=0)
    assert table.Fuzzy_Shift.abs().max() < 1e-12
    np.testing.assert_allclose(table.Method_Shift, table.Shift, atol=1e-12)


def test_group_gm_weight_is_the_geometric_mean_of_the_combined_judgments():
    experts = [CLASSIC, SECOND_EXPERT]
    combined = AHPSolver.aggregate_expert_matrices(experts)
    table = FuzzyAHPSolver().analyze(AHPSolver().analyze(combined, NAMES), expert_matrices=experts).comparison_df.set_index("Criterion")
    geometric = np.prod(combined, axis=1) ** (1 / 3)
    assert list(table.loc[NAMES, "GM_Weight"]) == pytest.approx(list(geometric / geometric.sum()), abs=1e-12)


# ── Exact known answers for the Methods.tex example ──────────────────────────

def test_methods_example_exact_values():
    ahp_result = AHPSolver().analyze(TABLE_6, PHONES)
    assert [ahp_result.weights[c] for c in PHONES] == pytest.approx([0.6088, 0.1322, 0.1957, 0.0633], abs=5e-5)
    assert ahp_result.lambda_max == pytest.approx(4.0992, abs=5e-5)
    assert ahp_result.cr == pytest.approx(0.0367, abs=5e-5)

    fuzzy = FuzzyAHPSolver().analyze(ahp_result)
    assert [fuzzy.weights[c] for c in PHONES] == pytest.approx([0.6006, 0.1375, 0.1969, 0.0650], abs=5e-5)
    assert fuzzy.fuzzy_weights["Price"] == pytest.approx((0.428, 0.610, 0.859), abs=5e-4)


def test_round_to_saaty_scale_gives_crisp_reciprocal_judgments():
    averaged = np.array([[1.0, 2.47, 0.62, 7.6], [1 / 2.47, 1.0, 1.5, 0.29], [1 / 0.62, 1 / 1.5, 1.0, 12.0], [1 / 7.6, 1 / 0.29, 1 / 12.0, 1.0]])
    rounded = round_to_saaty_scale(averaged)
    # 2.47 -> 2, 0.62 -> 1/2 (1/0.62 = 1.61), 7.6 -> 8, 1.5 -> 2 (halves round up), 0.29 -> 1/3, 12 -> 9 (the top of the scale)
    assert rounded[0, 1:].tolist() == pytest.approx([2, 1 / 2, 8])
    assert rounded[1, 2:].tolist() == pytest.approx([2, 1 / 3])
    assert rounded[2, 3] == 9
    assert np.allclose(rounded * rounded.T, 1) and np.all(np.diag(rounded) == 1)
    assert np.array_equal(round_to_saaty_scale(TABLE_6), round_to_saaty_scale(round_to_saaty_scale(TABLE_6)))
    with pytest.raises(ValueError):
        round_to_saaty_scale(np.array([[1.0, -2.0], [0.5, 1.0]]))


def test_expert_panel_weights_are_the_average_of_each_experts_own_weights():
    panel = average_expert_weights([CLASSIC, SECOND_EXPERT], NAMES, tfn_delta=1)
    first, second = AHPSolver().analyze(CLASSIC, NAMES), AHPSolver().analyze(SECOND_EXPERT, NAMES)
    first_fuzzy = FuzzyAHPSolver().analyze(first, 1)
    second_fuzzy = FuzzyAHPSolver().analyze(second, 1)
    for c in NAMES:
        assert panel.crisp_average[c] == pytest.approx((first.weights[c] + second.weights[c]) / 2)
        assert panel.fuzzy_average[c] == pytest.approx((first_fuzzy.weights[c] + second_fuzzy.weights[c]) / 2)
    assert sum(panel.crisp_average.values()) == pytest.approx(1) and sum(panel.fuzzy_average.values()) == pytest.approx(1)
    # Each expert keeps their own consistency check, since their judgments are never merged
    assert [a.cr for a, _ in panel.experts] == pytest.approx([first.cr, second.cr])
    # Averaging weights is not the same as weighting the merged matrix
    merged = AHPSolver().analyze(AHPSolver.aggregate_expert_matrices([CLASSIC, SECOND_EXPERT]), NAMES)
    assert max(abs(merged.weights[c] - panel.crisp_average[c]) for c in NAMES) > 1e-4
    with pytest.raises(ValueError):
        average_expert_weights([], NAMES)
