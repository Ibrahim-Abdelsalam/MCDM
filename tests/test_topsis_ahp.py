"""Unit tests for mathematical correctness, input validation, and error prevention in TOPSIS, AHP, and Fuzzy AHP."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.core.ahp import AHPSolver
from app.core.normalizer import Normalizer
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
# 3. AHP Solver & Normalizer
# =========================================================================== #

def test_ahp_solve_validation():
    solver = AHPSolver()
    with pytest.raises(ValueError, match="ID"):
        solver.solve({"C1": 1.0}, pd.DataFrame({"C1": [1.0]}))
    with pytest.raises(ValueError, match="at least one alternative"):
        solver.solve({"C1": 1.0}, pd.DataFrame({"ID": []}))
    with pytest.raises(ValueError, match="cannot be empty"):
        solver.solve({}, PHONES_3)
    with pytest.raises(ValueError, match="finite and >= 0"):
        solver.solve({"C1": -1.0}, PHONES_3)
    with pytest.raises(ValueError, match="positive sum"):
        solver.solve({PRICE: 0.0}, PHONES_3)


def test_ahp_solve_warns_stray_weights():
    with pytest.warns(UserWarning, match="not found in scores_df"):
        AHPSolver().solve(dict(EQUAL_W_4, Ghost=0.5), PHONES_3)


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
    weights = AHPSolver().derive_weights(pairwise_df)
    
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
    
    w_upper = AHPSolver().derive_weights(df_upper_only)
    w_full = AHPSolver().derive_weights(df_full)
    
    for k in w_upper:
        assert w_upper[k] == pytest.approx(w_full[k], abs=1e-12)


def test_fuzzy_ahp_crisp_comparison_value_supported():
    """Crisp pairwise comparison values in derive_weights produce valid geometric mean weights."""
    data = [
        {"criterion_i": "A", "criterion_j": "B", "comparison_value": 3.0},
        {"criterion_i": "B", "criterion_j": "C", "comparison_value": 2.0},
        {"criterion_i": "A", "criterion_j": "C", "comparison_value": 6.0},
    ]
    w = AHPSolver().derive_weights(pd.DataFrame(data))
    assert sum(w.values()) == pytest.approx(1.0)
    assert w["A"] > w["B"] > w["C"]


def test_fuzzy_ahp_validation_guards():
    solver = AHPSolver()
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
# 5. AHP Consistency Check (CI, CR)
# =========================================================================== #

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
    """An inconsistent pairwise matrix must yield CR >= 0.10 and is_consistent = False."""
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
