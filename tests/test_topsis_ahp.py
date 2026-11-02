"""Unit tests for mathematical correctness, input validation, and error prevention in TOPSIS, AHP weighting, and Fuzzy AHP weighting."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.core import ahp, fuzzy_ahp
from app.core.ahp import AHPSolver
from app.core.fuzzy_ahp import FuzzyAHPSolver
from app.core.normalizer import Normalizer
from app.core.solver_engine import MCDMSolverEngine
from app.core.synthetic.ahp_generator import AHPGenerator
from app.core.topsis import TOPSISSolver

# --------------------------------------------------------------------------- #
# Reference Data from Methods.tex (Section 2, 3, 4)
# --------------------------------------------------------------------------- #

PRICE, STORAGE, CAMERA, LOOKS = "Price", "Storage", "Camera", "Looks"
PHONE_TYPES = {PRICE: "cost", STORAGE: "benefit", CAMERA: "benefit", LOOKS: "benefit"}

# 3-Alternative Worked Example (Methods.tex Section 4.4 Part A)
PHONES_3 = pd.DataFrame(
    {
        "ID": ["Mobile 1", "Mobile 2", "Mobile 3"],
        PRICE: [250.0, 200.0, 300.0],
        STORAGE: [16.0, 16.0, 32.0],
        CAMERA: [12.0, 8.0, 16.0],
        LOOKS: [5.0, 3.0, 4.0],
    }
)
EQUAL_W_4 = {PRICE: 0.25, STORAGE: 0.25, CAMERA: 0.25, LOOKS: 0.25}

# 5-Alternative Worked Example (Methods.tex Section 4.4 Part B)
PHONES_5 = pd.DataFrame(
    {
        "ID": ["Mobile 1", "Mobile 2", "Mobile 3", "Mobile 4", "Mobile 5"],
        PRICE: [250.0, 200.0, 300.0, 275.0, 225.0],
        STORAGE: [16.0, 16.0, 32.0, 32.0, 16.0],
        CAMERA: [12.0, 8.0, 16.0, 8.0, 16.0],
        LOOKS: [5.0, 3.0, 4.0, 4.0, 2.0],
    }
)


# =========================================================================== #
# 1. TOPSIS Mathematical Correctness & Worked Examples
# =========================================================================== #

def test_topsis_reproduces_methods_tex_part_a_3_alternatives():
    """Verify exact reproduction of Methods.tex Section 4.4 Part A (Tables 15-18)."""
    solver = TOPSISSolver()
    res = solver.solve(EQUAL_W_4, PHONES_3, criteria_types=PHONE_TYPES)
    
    # Expected scores from Methods.tex Table 18:
    # Mobile 1: 0.4355 (Rank 2)
    # Mobile 2: 0.2687 (Rank 3)
    # Mobile 3: 0.6799 (Rank 1)
    scores = res.set_index("ID")["TOPSIS_Score"]
    ranks = res.set_index("ID")["TOPSIS_Rank"]
    
    assert scores["Mobile 3"] == pytest.approx(0.6799, abs=1e-3)
    assert scores["Mobile 1"] == pytest.approx(0.4355, abs=1e-3)
    assert scores["Mobile 2"] == pytest.approx(0.2687, abs=1e-3)
    
    assert ranks["Mobile 3"] == 1
    assert ranks["Mobile 1"] == 2
    assert ranks["Mobile 2"] == 3


def test_topsis_reproduces_methods_tex_part_b_5_alternatives():
    """Verify exact reproduction of Methods.tex Section 4.4 Part B (Table 19)."""
    solver = TOPSISSolver()
    res = solver.solve(EQUAL_W_4, PHONES_5, criteria_types=PHONE_TYPES)
    
    # Expected scores from Methods.tex Table 19:
    # Mobile 3: 0.6916 (Rank 1)
    # Mobile 4: 0.5347 (Rank 2)
    # Mobile 1: 0.5343 (Rank 3)
    # Mobile 5: 0.4010 (Rank 4)
    # Mobile 2: 0.3084 (Rank 5)
    scores = res.set_index("ID")["TOPSIS_Score"]
    assert scores["Mobile 3"] == pytest.approx(0.6916, abs=1e-3)
    assert scores["Mobile 4"] == pytest.approx(0.5347, abs=1e-3)
    assert scores["Mobile 1"] == pytest.approx(0.5343, abs=1e-3)
    assert scores["Mobile 5"] == pytest.approx(0.4010, abs=1e-3)
    assert scores["Mobile 2"] == pytest.approx(0.3084, abs=1e-3)
    
    assert list(res["ID"]) == ["Mobile 3", "Mobile 4", "Mobile 1", "Mobile 5", "Mobile 2"]
    assert list(res["TOPSIS_Rank"]) == [1, 2, 3, 4, 5]


def test_topsis_ideal_alternative_exact_one():
    """When an alternative matches the ideal best exactly (d_plus = 0, d_minus > 0), score must be 1.0."""
    df = pd.DataFrame(
        {
            "ID": ["Perfect", "Worst"],
            "C1": [10.0, 0.0],
            "C2": [10.0, 0.0],
        }
    )
    res = TOPSISSolver().solve({"C1": 0.5, "C2": 0.5}, df, criteria_types={"C1": "benefit", "C2": "benefit"})
    perf_score = res.set_index("ID").loc["Perfect", "TOPSIS_Score"]
    assert perf_score == pytest.approx(1.0, abs=1e-9)


def test_topsis_identical_alternatives_no_division_by_zero():
    """When all alternatives are identical, d_plus = d_minus = 0; score is 0.0 and all tie at Rank 1."""
    df = pd.DataFrame(
        {
            "ID": ["A", "B", "C"],
            "C1": [5.0, 5.0, 5.0],
            "C2": [8.0, 8.0, 8.0],
        }
    )
    res = TOPSISSolver().solve({"C1": 0.5, "C2": 0.5}, df, criteria_types={"C1": "benefit", "C2": "cost"})
    assert set(res["TOPSIS_Rank"]) == {1}
    assert np.all(np.isfinite(res["TOPSIS_Score"]))
    assert np.allclose(res["TOPSIS_Score"], 0.0)


def test_topsis_zero_column_normalizes_to_zero():
    """A criterion with all zeros produces zero norm factor and contributes 0 without dividing by zero."""
    df = pd.DataFrame(
        {
            "ID": ["A", "B"],
            "C1": [0.0, 0.0],
            "C2": [2.0, 6.0],
        }
    )
    res = TOPSISSolver().solve({"C1": 0.5, "C2": 0.5}, df, criteria_types={"C1": "benefit", "C2": "benefit"})
    assert len(res) == 2
    assert res.set_index("ID").loc["B", "TOPSIS_Rank"] == 1


# =========================================================================== #
# 2. TOPSIS Input Validation & Error Prevention
# =========================================================================== #

def test_topsis_rejects_missing_id():
    with pytest.raises(ValueError, match="ID"):
        TOPSISSolver().solve({"C1": 1.0}, pd.DataFrame({"C1": [1.0, 2.0]}))


def test_topsis_rejects_empty_dataframe():
    with pytest.raises(ValueError, match="at least one alternative"):
        TOPSISSolver().solve({"C1": 1.0}, pd.DataFrame({"ID": [], "C1": []}))


def test_topsis_rejects_empty_weights():
    with pytest.raises(ValueError, match="weight_vector cannot be empty"):
        TOPSISSolver().solve({}, PHONES_3)


@pytest.mark.parametrize("bad_w", [-0.5, np.nan, np.inf])
def test_topsis_rejects_invalid_weights(bad_w):
    with pytest.raises(ValueError, match="Weight for"):
        TOPSISSolver().solve({PRICE: bad_w, STORAGE: 0.5}, PHONES_3)


def test_topsis_rejects_zero_sum_weights():
    with pytest.raises(ValueError, match="positive sum"):
        TOPSISSolver().solve({PRICE: 0.0, STORAGE: 0.0}, PHONES_3)


def test_topsis_warns_on_stray_weights():
    with pytest.warns(UserWarning, match="not found in scores_df"):
        TOPSISSolver().solve(dict(EQUAL_W_4, Ghost=0.5), PHONES_3, criteria_types=PHONE_TYPES)


def test_topsis_case_insensitive_criterion_types():
    """Capitalized 'Benefit' or 'Cost' must not be silently mishandled."""
    res_lower = TOPSISSolver().solve(EQUAL_W_4, PHONES_3, criteria_types=PHONE_TYPES)
    types_mixed = {PRICE: "Cost", STORAGE: "BENEFIT", CAMERA: "Benefit", LOOKS: "benefit "}
    res_mixed = TOPSISSolver().solve(EQUAL_W_4, PHONES_3, criteria_types=types_mixed)
    pd.testing.assert_frame_equal(res_lower, res_mixed)


def test_topsis_rejects_unknown_criterion_type():
    with pytest.raises(ValueError, match="unknown type"):
        TOPSISSolver().solve(EQUAL_W_4, PHONES_3, criteria_types={PRICE: "minimise"})


def test_topsis_rejects_nan_in_scores():
    df = PHONES_3.copy()
    df.loc[0, STORAGE] = np.nan
    with pytest.raises(ValueError, match="NaN or infinite"):
        TOPSISSolver().solve(EQUAL_W_4, df, criteria_types=PHONE_TYPES)


# =========================================================================== #
# 3. Normalizer
# =========================================================================== #

def test_normalizer_minmax_custom_columns_and_case():
    """Normalizer minmax_normalize handles custom columns and case-insensitivity."""
    df = pd.DataFrame(
        {
            "ID": ["A", "B", "C"],
            "CostCol": [10.0, 20.0, 30.0],
            "BenefitCol": [10.0, 20.0, 30.0],
            "FlatCol": [5.0, 5.0, 5.0],
        }
    )
    norm = Normalizer.minmax_normalize(
        df, criteria_types={"CostCol": "Cost", "BenefitCol": "BENEFIT", "FlatCol": "benefit"}
    )
    # CostCol: 10 is best (1.0), 30 is worst (0.0)
    assert norm["CostCol"].tolist() == pytest.approx([1.0, 0.5, 0.0])
    # BenefitCol: 10 is worst (0.0), 30 is best (1.0)
    assert norm["BenefitCol"].tolist() == pytest.approx([0.0, 0.5, 1.0])
    # FlatCol: all identical -> 0.5
    assert norm["FlatCol"].tolist() == pytest.approx([0.5, 0.5, 0.5])


# =========================================================================== #
# 4. Fuzzy AHP Buckley Geometric Mean Weight Derivation
# =========================================================================== #

def test_fuzzy_ahp_methods_tex_table_11_reproduction():
    """Verify Buckley's method on Methods.tex Table 11 fuzzified pairwise matrix."""
    # Pairwise comparisons from Methods.tex Table 11 (upper triangle)
    pairwise_data = [
        {"criterion_i": "Price", "criterion_j": "Storage", "l": 4.0, "m": 5.0, "u": 6.0},
        {"criterion_i": "Price", "criterion_j": "Camera", "l": 3.0, "m": 4.0, "u": 5.0},
        {"criterion_i": "Price", "criterion_j": "Looks", "l": 6.0, "m": 7.0, "u": 8.0},
        {"criterion_i": "Storage", "criterion_j": "Camera", "l": 1/3, "m": 0.5, "u": 1.0},
        {"criterion_i": "Storage", "criterion_j": "Looks", "l": 2.0, "m": 3.0, "u": 4.0},
        {"criterion_i": "Camera", "criterion_j": "Looks", "l": 2.0, "m": 3.0, "u": 4.0},
    ]
    pairwise_df = pd.DataFrame(pairwise_data)
    weights = FuzzyAHPSolver().derive_weights(pairwise_df)

    # Expected normalized weights from Methods.tex Table 13:
    # Price: ~0.5974 (exact: 0.5999)
    # Storage: ~0.1389 (exact: 0.1376)
    # Camera: ~0.1985 (exact: 0.1977)
    # Looks: ~0.0652 (exact: 0.0648)
    assert weights["Price"] == pytest.approx(0.598, abs=3e-3)
    assert weights["Storage"] == pytest.approx(0.138, abs=3e-3)
    assert weights["Camera"] == pytest.approx(0.198, abs=3e-3)
    assert weights["Looks"] == pytest.approx(0.065, abs=3e-3)
    assert sum(weights.values()) == pytest.approx(1.0, abs=1e-9)


def test_fuzzy_ahp_full_matrix_no_overwrite_corruption():
    """When both upper and lower triangles are provided, derive_weights must not corrupt the entries."""
    upper = [
        {"criterion_i": "A", "criterion_j": "B", "l": 2.0, "m": 3.0, "u": 4.0},
        {"criterion_i": "B", "criterion_j": "C", "l": 1.0, "m": 2.0, "u": 3.0},
        {"criterion_i": "A", "criterion_j": "C", "l": 3.0, "m": 4.0, "u": 5.0},
    ]
    lower = [
        {"criterion_i": "B", "criterion_j": "A", "l": 1/4, "m": 1/3, "u": 1/2},
        {"criterion_i": "C", "criterion_j": "B", "l": 1/3, "m": 1/2, "u": 1.0},
        {"criterion_i": "C", "criterion_j": "A", "l": 1/5, "m": 1/4, "u": 1/3},
    ]
    df_upper_only = pd.DataFrame(upper)
    df_full = pd.DataFrame(upper + lower)

    w_upper = FuzzyAHPSolver().derive_weights(df_upper_only)
    w_full = FuzzyAHPSolver().derive_weights(df_full)

    for k in w_upper:
        assert w_upper[k] == pytest.approx(w_full[k], abs=1e-12)


def test_fuzzy_ahp_requires_fuzzy_judgments():
    """Crisp judgments must be fuzzified first, so plain geometric mean weights cannot come out of it."""
    crisp = pd.DataFrame([{"criterion_i": "A", "criterion_j": "B", "comparison_value": 3.0}])
    with pytest.raises(ValueError, match="TFN columns"):
        FuzzyAHPSolver().derive_weights(crisp)
    with pytest.raises(ValueError, match="TFN columns"):
        FuzzyAHPSolver().compute_consistency(crisp)


def test_fuzzy_ahp_validation_guards():
    solver = FuzzyAHPSolver()
    with pytest.raises(ValueError, match="cannot be empty"):
        solver.derive_weights(pd.DataFrame())
    with pytest.raises(ValueError, match="criterion_i"):
        solver.derive_weights(pd.DataFrame({"a": [1]}))
    with pytest.raises(ValueError, match="at least 2 criteria"):
        solver.derive_weights(pd.DataFrame({"criterion_i": ["A"], "criterion_j": ["A"], "l": [1], "m": [1], "u": [1]}))
    with pytest.raises(ValueError, match="strictly positive"):
        solver.derive_weights(pd.DataFrame({"criterion_i": ["A", "B"], "criterion_j": ["B", "A"], "l": [-1.0, 1.0], "m": [1.0, 1.0], "u": [2.0, 2.0]}))
    with pytest.raises(ValueError, match="Invalid TFN ordering"):
        solver.derive_weights(pd.DataFrame({"criterion_i": ["A", "B"], "criterion_j": ["B", "A"], "l": [3.0, 1.0], "m": [2.0, 1.0], "u": [1.0, 1.0]}))


# =========================================================================== #
# 5. AHP Weights: Principal Eigenvector & Consistency Check (CI, CR)
# =========================================================================== #

CLASSIC_3X3 = np.array([[1.0, 3.0, 5.0], [1 / 3, 1.0, 3.0], [1 / 5, 1 / 3, 1.0]])


def test_ahp_consistency_consistent_matrix():
    """Verify Saaty's CR on the consistent 4x4 matrix from Methods.tex Table 6 (CR < 0.10)."""
    # From Methods.tex Table 6
    mat = np.array(
        [
            [1.0, 5.0, 4.0, 7.0],
            [1/5, 1.0, 1/2, 3.0],
            [1/4, 2.0, 1.0, 3.0],
            [1/7, 1/3, 1/3, 1.0],
        ]
    )
    metrics = AHPSolver().compute_consistency(mat)
    # Expected from Methods.tex Table 8 / Eq. 491-497:
    # lambda_max ~ 4.1007, CI ~ 0.0336, CR ~ 0.0373 < 0.10
    assert metrics["lambda_max"] == pytest.approx(4.117, abs=0.03)
    assert metrics["CR"] == pytest.approx(0.04, abs=0.02)
    assert metrics["is_consistent"] is True


def test_ahp_consistency_inconsistent_matrix_detected():
    """An inconsistent pairwise matrix must yield CR > 0.10 and is_consistent = False."""
    mat = np.array(
        [
            [1.0, 9.0, 1/9],
            [1/9, 1.0, 9.0],
            [9.0, 1/9, 1.0],
        ]
    )
    metrics = AHPSolver().compute_consistency(mat)
    assert metrics["CR"] > 0.10
    assert metrics["is_consistent"] is False
    assert AHPSolver().analyze(mat).is_consistent is False


def test_ahp_known_answer_weights_and_consistency():
    """Published principal eigenvector values of the classic 3x3 matrix."""
    res = AHPSolver().analyze(CLASSIC_3X3, ["A", "B", "C"])
    assert [res.weights[c] for c in "ABC"] == pytest.approx([0.63698557, 0.25828499, 0.10472943], abs=1e-8)
    assert res.lambda_max == pytest.approx(3.03851109, abs=1e-8)
    assert res.ci == pytest.approx(0.01925555, abs=1e-8)
    assert res.ri == 0.58
    assert res.cr == pytest.approx(0.03319922, abs=1e-8)
    assert res.is_consistent is True


def test_ahp_weights_solve_the_eigenproblem():
    """A w = lambda_max w, with w positive and summing to 1, also on an inconsistent matrix."""
    mat = np.array(
        [[1.0, 2.0, 9.0, 1.0], [0.5, 1.0, 1.0, 5.0], [1 / 9, 1.0, 1.0, 3.0], [1.0, 0.2, 1 / 3, 1.0]]
    )
    names = ["A", "B", "C", "D"]
    res = AHPSolver().analyze(mat, names)
    w = np.array([res.weights[c] for c in names])
    assert w.sum() == pytest.approx(1.0, abs=1e-12)
    assert (w > 0).all()
    np.testing.assert_allclose(mat @ w, res.lambda_max * w, atol=1e-10)
    assert res.ci == pytest.approx((res.lambda_max - 4) / 3, abs=1e-12)
    assert res.cr == pytest.approx(res.ci / 0.90, abs=1e-12)

    # The geometric mean differs on this matrix, so the eigenvector really is what is returned
    gm = np.prod(mat, axis=1) ** (1 / 4)
    assert not np.allclose(w, gm / gm.sum(), atol=1e-3)


def test_ahp_input_formats_agree():
    names = ["A", "B", "C"]
    from_array = AHPSolver().derive_weights(CLASSIC_3X3, names)
    from_square = AHPSolver().derive_weights(pd.DataFrame(CLASSIC_3X3, columns=names))
    upper = pd.DataFrame(
        [("A", "B", 3.0), ("A", "C", 5.0), ("B", "C", 3.0)],
        columns=["criterion_i", "criterion_j", "comparison_value"],
    )
    from_upper = AHPSolver().derive_weights(upper)
    full = pd.DataFrame(
        [(names[i], names[j], CLASSIC_3X3[i, j]) for i in range(3) for j in range(3)],
        columns=["criterion_i", "criterion_j", "comparison_value"],
    )
    from_full = AHPSolver().derive_weights(full)
    for other in (from_square, from_upper, from_full):
        for c in names:
            assert other[c] == pytest.approx(from_array[c], abs=1e-12)


def test_ahp_all_ones_gives_equal_weights_and_zero_cr():
    res = AHPSolver().analyze(np.ones((9, 9)))
    assert list(res.weights.values()) == pytest.approx([1 / 9] * 9, abs=1e-12)
    assert res.ci == 0.0 and res.cr == 0.0  # clipped, not -1.5e-16


def test_ahp_cr_of_exactly_010_counts_as_consistent(monkeypatch):
    """Only CR > 0.10 is flagged; RI is set so the classic 3x3 matrix lands exactly on 0.10."""
    ci = AHPSolver().compute_consistency(CLASSIC_3X3)["CI"]
    monkeypatch.setitem(ahp.SAATY_RI_TABLE, 3, ci * 10)
    metrics = AHPSolver().compute_consistency(CLASSIC_3X3)
    assert metrics["CR"] == 0.10
    assert metrics["is_consistent"] is True


def test_ahp_validation_guards():
    solver = AHPSolver()
    with pytest.raises(ValueError, match="cannot be empty"):
        solver.derive_weights(pd.DataFrame())
    with pytest.raises(ValueError, match="square matrix"):
        solver.derive_weights(pd.DataFrame({"a": [1, 2]}))
    with pytest.raises(ValueError, match="at least 2 criteria"):
        solver.derive_weights(np.ones((1, 1)))
    with pytest.raises(ValueError, match="square 2D"):
        solver.derive_weights(np.ones((2, 3)))
    with pytest.raises(ValueError, match="strictly positive"):
        solver.derive_weights(np.array([[1.0, -2.0], [-0.5, 1.0]]))
    with pytest.raises(ValueError, match="use FuzzyAHPSolver"):
        solver.derive_weights(pd.DataFrame({"criterion_i": ["A"], "criterion_j": ["B"], "l": [1], "m": [2], "u": [3]}))
    with pytest.raises(ValueError, match="criteria_names length"):
        solver.derive_weights(np.ones((3, 3)), ["A", "B"])


def test_ahp_aggregate_expert_matrices_is_reciprocal_geometric_mean():
    first = np.array([[1.0, 2.0, 4.0], [0.5, 1.0, 1.0], [0.25, 1.0, 1.0]])
    second = np.array([[1.0, 8.0, 1.0], [0.125, 1.0, 1.0], [1.0, 1.0, 1.0]])
    combined = AHPSolver.aggregate_expert_matrices([first, second])
    expected = np.array([[1.0, 4.0, 2.0], [0.25, 1.0, 1.0], [0.5, 1.0, 1.0]])
    np.testing.assert_allclose(combined, expected, atol=1e-12)
    with pytest.raises(ValueError, match="At least one"):
        AHPSolver.aggregate_expert_matrices([])


# =========================================================================== #
# 6. AHP and Fuzzy AHP Only Weight Criteria
# =========================================================================== #

@pytest.mark.parametrize("solver_cls", [AHPSolver, FuzzyAHPSolver])
def test_ahp_modules_do_not_rank_alternatives(solver_cls):
    assert not hasattr(solver_cls, "solve")


def test_ahp_modules_do_not_use_minmax_normalization():
    for module in (ahp, fuzzy_ahp):
        assert not hasattr(module, "Normalizer")
        assert not hasattr(module, "AHP_NORMALIZATION_WARNING")


def test_ahp_has_no_alternative_derivation_method():
    with pytest.raises(TypeError):
        AHPSolver().derive_weights(CLASSIC_3X3, method="geometric_mean")


# =========================================================================== #
# 7. Dedicated FuzzyAHPSolver in app/core/fuzzy_ahp.py
# =========================================================================== #

def test_fuzzy_ahp_solver_isolated_module():
    """Verify FuzzyAHPSolver operates independently in app/core/fuzzy_ahp.py."""
    pairwise_data = [
        {"criterion_i": "Price", "criterion_j": "Storage", "l": 4.0, "m": 5.0, "u": 6.0},
        {"criterion_i": "Price", "criterion_j": "Camera", "l": 3.0, "m": 4.0, "u": 5.0},
        {"criterion_i": "Price", "criterion_j": "Looks", "l": 6.0, "m": 7.0, "u": 8.0},
        {"criterion_i": "Storage", "criterion_j": "Camera", "l": 1/3, "m": 0.5, "u": 1.0},
        {"criterion_i": "Storage", "criterion_j": "Looks", "l": 2.0, "m": 3.0, "u": 4.0},
        {"criterion_i": "Camera", "criterion_j": "Looks", "l": 2.0, "m": 3.0, "u": 4.0},
    ]
    pairwise_df = pd.DataFrame(pairwise_data)

    solver = FuzzyAHPSolver()
    weights = solver.derive_weights(pairwise_df)
    assert weights["Price"] == pytest.approx(0.598, abs=3e-3)
    assert sum(weights.values()) == pytest.approx(1.0, abs=1e-9)

    # Fuzzy non-defuzzified weights
    fuzzy_w = solver.derive_fuzzy_weights(pairwise_df)
    assert len(fuzzy_w) == 4
    for k, (wl, wm, wu) in fuzzy_w.items():
        assert wl <= wm <= wu
        assert wl > 0


def test_fuzzy_ahp_compute_consistency_methods():
    pairwise_data = [
        {"criterion_i": "A", "criterion_j": "B", "l": 2.0, "m": 3.0, "u": 4.0},
        {"criterion_i": "B", "criterion_j": "C", "l": 1.0, "m": 2.0, "u": 3.0},
        {"criterion_i": "A", "criterion_j": "C", "l": 4.0, "m": 6.0, "u": 8.0},
    ]
    df = pd.DataFrame(pairwise_data)
    solver = FuzzyAHPSolver()

    c_graded = solver.compute_consistency(df, defuzz_method="graded_mean")
    c_tri = solver.compute_consistency(df, defuzz_method="triangular_mean")
    c_modal = solver.compute_consistency(df, defuzz_method="modal")

    assert c_graded["is_consistent"] is True
    assert c_tri["is_consistent"] is True
    assert c_modal["is_consistent"] is True


# =========================================================================== #
# 8. Saaty Scale 1-9 in AHPGenerator
# =========================================================================== #

def test_ahp_generator_saaty_scale_1_to_9():
    """Verify that AHPGenerator._to_tfn supports the full Saaty 1-9 scale without truncation at 6."""
    gen = AHPGenerator()

    # Check values 7, 8, 9
    tfn_7 = gen._to_tfn(7.0)
    assert tfn_7 == (6.0, 7.0, 8.0)

    tfn_8 = gen._to_tfn(8.0)
    assert tfn_8 == (7.0, 8.0, 9.0)

    tfn_9 = gen._to_tfn(9.0)
    assert tfn_9 == (8.0, 9.0, 9.0)

    # Check reciprocals 1/9, 1/8, 1/7
    inv_9 = gen._to_tfn(1.0 / 9.0)
    assert inv_9 == (1.0 / 9.0, 1.0 / 9.0, 1.0 / 8.0)

    inv_7 = gen._to_tfn(1.0 / 7.0)
    assert inv_7 == (1.0 / 8.0, 1.0 / 7.0, 1.0 / 6.0)


# =========================================================================== #
# 9. MCDMSolverEngine Ranks with TOPSIS and VIKOR Only
# =========================================================================== #

@pytest.mark.parametrize("method", ["AHP", "FUZZY_AHP"])
def test_solver_engine_rejects_ahp_as_ranking_method(method):
    with pytest.raises(ValueError, match="Unknown methods"):
        MCDMSolverEngine().run_analysis(
            entity_type="supplier",
            scores_df=PHONES_3,
            weight_scheme_names=["custom_w"],
            methods=[method, "TOPSIS"],
            custom_weights={"custom_w": EQUAL_W_4},
        )


def test_solver_engine_ranking_methods_use_custom_weights():
    res = MCDMSolverEngine().run_analysis(
        entity_type="supplier",
        scores_df=PHONES_3,
        weight_scheme_names=["custom_w"],
        methods=["TOPSIS", "VIKOR"],
        custom_weights={"custom_w": EQUAL_W_4},
    )
    assert "TOPSIS_custom_w_Rank" in res.columns
    assert "VIKOR_custom_w_Rank" in res.columns
    assert not any("AHP" in col for col in res.columns)
