"""Unit and integration tests for DEMATEL (app/core/dematel.py) and Fuzzy TOPSIS (app/core/fuzzy_topsis.py).

Verifies:
1. Exact mathematical reproduction of the worked examples in `Methods.tex` (Section 1.4 & Section 5.4).
2. Input validation and custom typed exceptions (`DEMATELValidationError`, `SingularMatrixError`,
   `FuzzyTOPSISValidationError`).
3. Boundary and degenerate cases (singular matrices, identical alternatives, single alternative,
   zero-weight criteria, neutral causal classification, trapezoidal fuzzy numbers).
4. End-to-end integration with `MCDMSolverEngine` (DEMATEL weight derivation -> Fuzzy TOPSIS / TOPSIS / VIKOR).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.core.dematel import DEMATELSolver, validate_direct_relation_matrix
from app.core.exceptions import (
    DEMATELValidationError,
    FuzzyTOPSISValidationError,
    MCDMValidationError,
    SingularMatrixError,
)
from app.core.fuzzy_topsis import (
    LINGUISTIC_SCALE_5PT,
    FuzzyTOPSISSolver,
    aggregate_fuzzy_group,
    parse_fuzzy_number,
)
from app.core.solver_engine import MCDMSolverEngine


# =========================================================================== #
# 1. DEMATEL Worked Example (`Methods.tex` Section 1.4, Tables 1-4)
# =========================================================================== #

DEMATEL_CRITERIA = [
    "Price (C1)",
    "Storage Space (C2)",
    "Camera (C3)",
    "Processor (C4)",
]

# Table 1: Direct Relation Matrix Z
DEMATEL_Z = np.array(
    [
        [0, 1, 1, 2],  # Row sum = 4
        [3, 0, 2, 1],  # Row sum = 6
        [2, 1, 0, 1],  # Row sum = 4
        [4, 3, 2, 0],  # Row sum = 9 -> S_max = 9
    ],
    dtype=float,
)


def test_dematel_worked_example_normalization():
    """Verify Step 1 & Step 2 against Table 1 and Table 2 of Methods.tex."""
    solver = DEMATELSolver()
    res = solver.analyze(DEMATEL_Z, criteria_names=DEMATEL_CRITERIA)

    # Row sums = [4, 6, 4, 9], Col sums = [9, 5, 5, 4] -> S_max = 9.0
    assert res.scale_factor == pytest.approx(9.0)

    expected_x = np.array(
        [
            [0.0000, 0.1111, 0.1111, 0.2222],
            [0.3333, 0.0000, 0.2222, 0.1111],
            [0.2222, 0.1111, 0.0000, 0.1111],
            [0.4444, 0.3333, 0.2222, 0.0000],
        ]
    )
    np.testing.assert_allclose(res.normalized_matrix, expected_x, atol=1e-4)


def test_dematel_worked_example_exact_total_relation_and_classification():
    """Verify exact matrix inversion T = X(I - X)^(-1) and causal classification on Table 1."""
    solver = DEMATELSolver()
    res = solver.analyze(DEMATEL_Z, criteria_names=DEMATEL_CRITERIA)

    # Verify T satisfies T * (I - X) == X
    identity = np.eye(4)
    np.testing.assert_allclose(
        res.total_relation_matrix @ (identity - res.normalized_matrix),
        res.normalized_matrix,
        atol=1e-12,
    )

    # Exact D, R, D+R, D-R for Z / 9
    np.testing.assert_allclose(res.d_vector, [1.2807, 1.6172, 1.1719, 2.3687], atol=1e-4)
    np.testing.assert_allclose(res.r_vector, [2.3486, 1.3996, 1.4117, 1.2787], atol=1e-4)
    np.testing.assert_allclose(res.prominence, [3.6293, 3.0168, 2.5836, 3.6474], atol=1e-4)
    np.testing.assert_allclose(res.relation, [-1.0678, 0.2176, -0.2398, 1.0900], atol=1e-4)

    # Causal Group matches Table 4:
    # Price (C1): Effect (Receiver)
    # Storage Space (C2): Cause (Dispatcher)
    # Camera (C3): Effect (Receiver)
    # Processor (C4): Cause (Dispatcher)
    assert res.causal_group == [
        "Effect (Receiver)",
        "Cause (Dispatcher)",
        "Effect (Receiver)",
        "Cause (Dispatcher)",
    ]

    # Derived weights sum to 1.0 and are proportional to D + R
    assert sum(res.weights.values()) == pytest.approx(1.0)
    for name, val in zip(DEMATEL_CRITERIA, res.prominence / res.prominence.sum()):
        assert res.weights[name] == pytest.approx(val, abs=1e-12)


def test_dematel_table3_printed_matrix_sums_match_table4():
    """Verify Step 4 & Step 5 directly on the printed Table 3 matrix from Methods.tex."""
    t_table3 = np.array(
        [
            [0.3152, 0.3221, 0.2854, 0.3142],
            [0.6241, 0.3524, 0.4612, 0.4021],
            [0.4582, 0.3012, 0.2541, 0.2982],
            [0.8542, 0.6124, 0.5482, 0.4046],
        ]
    )
    d_vec, r_vec, prom, rel, groups, weights, theta, df = (
        DEMATELSolver.compute_prominence_and_relation(t_table3, DEMATEL_CRITERIA)
    )

    # Exact row sums D from Table 4: [1.2369, 1.8398, 1.3117, 2.4194]
    np.testing.assert_allclose(d_vec, [1.2369, 1.8398, 1.3117, 2.4194], atol=1e-4)
    # Exact column sums R of Table 3: [2.2517, 1.5881, 1.5489, 1.4191]
    np.testing.assert_allclose(r_vec, [2.2517, 1.5881, 1.5489, 1.4191], atol=1e-4)
    # Relation D - R for C2, C3, C4 in Table 4: [+0.2517, -0.2372, +1.0003]
    np.testing.assert_allclose(rel[1:], [0.2517, -0.2372, 1.0003], atol=1e-4)
    assert groups == [
        "Effect (Receiver)",
        "Cause (Dispatcher)",
        "Effect (Receiver)",
        "Cause (Dispatcher)",
    ]


def test_dematel_group_averaging():
    """Verify Step 1 group averaging across K expert direct relation matrices."""
    expert_1 = np.array([[0, 1, 2], [3, 0, 1], [1, 2, 0]], dtype=float)
    expert_2 = np.array([[0, 3, 0], [1, 0, 3], [3, 0, 0]], dtype=float)
    solver = DEMATELSolver()
    res = solver.analyze([expert_1, expert_2], criteria_names=["A", "B", "C"], is_group=True)
    np.testing.assert_allclose(res.direct_matrix, 0.5 * (expert_1 + expert_2))


def test_dematel_symmetric_matrix_gives_neutral_relation():
    """When Z is symmetric, D_i == R_i and all criteria have D - R = 0 ('Neutral')."""
    sym_z = np.array([[0, 2, 1], [2, 0, 3], [1, 3, 0]], dtype=float)
    res = DEMATELSolver().analyze(sym_z, criteria_names=["C1", "C2", "C3"])
    np.testing.assert_allclose(res.relation, [0.0, 0.0, 0.0], atol=1e-12)
    assert res.causal_group == ["Neutral", "Neutral", "Neutral"]


# =========================================================================== #
# 2. DEMATEL Validation & Error Handling Tests
# =========================================================================== #


def test_dematel_singular_matrix_raises_typed_exception():
    """
    When every row and column of Z has the exact same sum, X = Z / S_max is doubly
    stochastic with eigenvalue 1, making (I - X) singular (det(I - X) == 0).
    DEMATEL must detect this and raise SingularMatrixError.
    """
    # Doubly stochastic after normalization: all row sums = 4, all col sums = 4
    cyclic_z = np.array(
        [
            [0, 4, 0],
            [0, 0, 4],
            [4, 0, 0],
        ],
        dtype=float,
    )
    with pytest.raises(SingularMatrixError, match=r"singular|non-invertible"):
        DEMATELSolver().analyze(cyclic_z)


@pytest.mark.parametrize(
    "bad_matrix, match_pattern",
    [
        (np.array([[0, 1, 2], [1, 0, 2]]), "square"),
        (np.array([[0.0]]), "at least 2 criteria"),
        (np.array([[1.0, 2.0], [2.0, 0.0]]), "Diagonal elements"),
        (np.array([[0.0, -1.0], [2.0, 0.0]]), "non-negative"),
        (np.array([[0.0, np.nan], [2.0, 0.0]]), "NaN or infinite"),
        (np.array([[0.0, np.inf], [2.0, 0.0]]), "NaN or infinite"),
        (np.zeros((3, 3)), "all zeros"),
    ],
)
def test_dematel_invalid_matrices_rejected(bad_matrix, match_pattern):
    with pytest.raises(DEMATELValidationError, match=match_pattern):
        DEMATELSolver().analyze(bad_matrix)


def test_dematel_strict_scale_rejects_values_above_4():
    z = np.array([[0.0, 5.0], [2.0, 0.0]])
    with pytest.raises(DEMATELValidationError, match="exceed maximum scale"):
        DEMATELSolver().analyze(z, strict_scale=True)


def test_dematel_mismatched_criteria_names_rejected():
    with pytest.raises(DEMATELValidationError, match="Length of criteria_names"):
        DEMATELSolver().analyze(DEMATEL_Z, criteria_names=["C1", "C2"])


# =========================================================================== #
# 3. Fuzzy TOPSIS Worked Example (`Methods.tex` Section 5.4, Tables 20-24)
# =========================================================================== #

FTOPSIS_CANDIDATES = ["Candidate 1", "Candidate 2", "Candidate 3", "Candidate 4"]
FTOPSIS_CRITERIA = ["Communication (C1)", "Knowledge (C2)", "Time (C3)"]
FTOPSIS_TYPES = {
    "Communication (C1)": "benefit",
    "Knowledge (C2)": "benefit",
    "Time (C3)": "cost",
}
FTOPSIS_WEIGHTS = {
    "Communication (C1)": "H",   # (5, 7, 9)
    "Knowledge (C2)": "VH",      # (7, 9, 9)
    "Time (C3)": "A",            # (3, 5, 7)
}

# Table 21: Interviewer Linguistic Ratings (DM1, DM2, DM3)
FTOPSIS_RATINGS_GRID = [
    [["A", "H", "A"], ["H", "VH", "VH"], ["H", "H", "H"]],      # Candidate 1
    [["H", "H", "H"], ["H", "VH", "H"], ["A", "H", "A"]],       # Candidate 2
    [["H", "VH", "VH"], ["A", "A", "A"], ["L", "L", "L"]],      # Candidate 3
    [["VL", "L", "L"], ["L", "A", "A"], ["VL", "VL", "VL"]],    # Candidate 4
]


def test_fuzzy_topsis_worked_example_full_steps():
    """Verify every intermediate table (Tables 21, 22, 23, 24) of Methods.tex Section 5.4."""
    solver = FuzzyTOPSISSolver()
    res = solver.analyze(
        FTOPSIS_RATINGS_GRID,
        weights=FTOPSIS_WEIGHTS,
        criteria_types=FTOPSIS_TYPES,
        alternative_ids=FTOPSIS_CANDIDATES,
        criteria_names=FTOPSIS_CRITERIA,
    )

    # Step 1 (Table 21): Combined Fuzzy Decision Matrix X~
    expected_x = np.array(
        [
            [[3.0, 17.0 / 3.0, 9.0], [5.0, 25.0 / 3.0, 9.0], [5.0, 7.0, 9.0]],
            [[5.0, 7.0, 9.0], [5.0, 23.0 / 3.0, 9.0], [3.0, 17.0 / 3.0, 9.0]],
            [[5.0, 25.0 / 3.0, 9.0], [3.0, 5.0, 7.0], [1.0, 3.0, 5.0]],
            [[1.0, 7.0 / 3.0, 5.0], [1.0, 13.0 / 3.0, 7.0], [1.0, 1.0, 3.0]],
        ]
    )
    np.testing.assert_allclose(res.fuzzy_decision_matrix, expected_x, atol=1e-12)

    # Step 2 (Table 22): Normalized Fuzzy Decision Matrix R~
    expected_r = np.array(
        [
            [[0.333, 0.630, 1.000], [0.556, 0.926, 1.000], [0.111, 0.143, 0.200]],
            [[0.556, 0.778, 1.000], [0.556, 0.852, 1.000], [0.111, 0.176, 0.333]],
            [[0.556, 0.926, 1.000], [0.333, 0.556, 0.778], [0.200, 0.333, 1.000]],
            [[0.111, 0.259, 0.556], [0.111, 0.481, 0.778], [0.333, 1.000, 1.000]],
        ]
    )
    np.testing.assert_allclose(res.normalized_fuzzy_matrix, expected_r, atol=1e-3)

    # Step 3 & Step 4 (Table 23): Weighted Normalized V~, FPIS (A*), and FNIS (A-)
    expected_fpis = np.array(
        [
            [2.778, 6.481, 9.000],
            [3.889, 8.333, 9.000],
            [1.000, 5.000, 7.000],
        ]
    )
    expected_fnis = np.array(
        [
            [0.556, 1.815, 5.000],
            [0.778, 4.333, 7.000],
            [0.333, 0.714, 1.400],
        ]
    )
    np.testing.assert_allclose(res.fpis, expected_fpis, atol=1e-3)
    np.testing.assert_allclose(res.fnis, expected_fnis, atol=1e-3)

    # Step 5 & Step 6 (Table 24): Vertex distances d_i*, d_i-, Closeness CC_i, and Rank
    expected_d_plus_mat = np.array(
        [
            [1.358, 0.000, 4.089],
            [0.599, 0.385, 3.614],
            [0.000, 2.417, 1.938],
            [3.773, 3.145, 0.000],
        ]
    )
    expected_d_minus_mat = np.array(
        [
            [2.826, 3.145, 0.000],
            [3.372, 2.875, 0.548],
            [3.773, 0.977, 3.283],
            [0.000, 0.000, 4.089],
        ]
    )
    np.testing.assert_allclose(res.distance_to_fpis_matrix, expected_d_plus_mat, atol=1e-3)
    np.testing.assert_allclose(res.distance_to_fnis_matrix, expected_d_minus_mat, atol=1e-3)

    np.testing.assert_allclose(res.d_plus, [5.448, 4.597, 4.356, 6.919], atol=1e-3)
    np.testing.assert_allclose(res.d_minus, [5.971, 6.794, 8.034, 4.089], atol=1e-3)
    np.testing.assert_allclose(
        res.closeness_coefficients, [0.5229, 0.5964, 0.6484, 0.3715], atol=1e-4
    )

    # Final 4-candidate ranks: Candidate 3 (1), Candidate 2 (2), Candidate 1 (3), Candidate 4 (4)
    assert list(res.ranks) == [3, 2, 1, 4]
    assert list(res.result_df["ID"]) == [
        "Candidate 3",
        "Candidate 2",
        "Candidate 1",
        "Candidate 4",
    ]


def test_fuzzy_topsis_worked_example_three_candidate_subset():
    """Verify the 3-candidate subset {Cand. 1, Cand. 3, Cand. 4} ranking in Table 24."""
    subset_grid = [FTOPSIS_RATINGS_GRID[0], FTOPSIS_RATINGS_GRID[2], FTOPSIS_RATINGS_GRID[3]]
    subset_ids = ["Candidate 1", "Candidate 3", "Candidate 4"]

    res = FuzzyTOPSISSolver().analyze(
        subset_grid,
        weights=FTOPSIS_WEIGHTS,
        criteria_types=FTOPSIS_TYPES,
        alternative_ids=subset_ids,
        criteria_names=FTOPSIS_CRITERIA,
    )
    # In Table 24 column "Rank (4-Cand / 3-Cand)": Cand 1 -> 2, Cand 3 -> 1, Cand 4 -> 3
    assert list(res.ranks) == [2, 1, 3]
    np.testing.assert_allclose(
        res.closeness_coefficients, [0.5229, 0.6484, 0.3715], atol=1e-4
    )


def test_fuzzy_topsis_solve_dataframe_interface():
    """Verify FuzzyTOPSISSolver.solve() works with DataFrames matching TOPSISSolver/VIKORSolver."""
    df = pd.DataFrame(
        {
            "ID": FTOPSIS_CANDIDATES,
            "Communication (C1)": [row[0] for row in FTOPSIS_RATINGS_GRID],
            "Knowledge (C2)": [row[1] for row in FTOPSIS_RATINGS_GRID],
            "Time (C3)": [row[2] for row in FTOPSIS_RATINGS_GRID],
        }
    )
    res_df = FuzzyTOPSISSolver().solve(
        FTOPSIS_WEIGHTS, df, criteria_types=FTOPSIS_TYPES
    )
    assert list(res_df["ID"]) == [
        "Candidate 3",
        "Candidate 2",
        "Candidate 1",
        "Candidate 4",
    ]
    assert list(res_df["Fuzzy_TOPSIS_Rank"]) == [1, 2, 3, 4]
    np.testing.assert_allclose(
        res_df.set_index("ID").loc[FTOPSIS_CANDIDATES, "Fuzzy_TOPSIS_Score"],
        [0.5229, 0.5964, 0.6484, 0.3715],
        atol=1e-4,
    )


# =========================================================================== #
# 4. Fuzzy TOPSIS Boundary, Trapezoidal, and Error Validation Tests
# =========================================================================== #


def test_fuzzy_topsis_trapezoidal_fuzzy_numbers():
    """Verify support for Trapezoidal Fuzzy Numbers (a <= b <= c <= d)."""
    trfn_matrix = [
        [(5.0, 6.0, 7.0, 8.0), (2.0, 3.0, 4.0, 5.0)],
        [(3.0, 4.0, 5.0, 6.0), (1.0, 2.0, 2.0, 3.0)],
    ]
    weights = {"C1": (0.4, 0.5, 0.6, 0.7), "C2": (0.3, 0.4, 0.5, 0.6)}
    types = {"C1": "benefit", "C2": "cost"}
    res = FuzzyTOPSISSolver().analyze(
        trfn_matrix,
        weights=weights,
        criteria_types=types,
        alternative_ids=["Alt1", "Alt2"],
        criteria_names=["C1", "C2"],
    )
    assert len(res.closeness_coefficients) == 2
    assert all(0.0 <= cc <= 1.0 for cc in res.closeness_coefficients)


def test_fuzzy_topsis_identical_alternatives_no_div_by_zero():
    """When all alternatives are identical, d_i^* = d_i^- = 0; CC_i must be finite and tied at Rank 1."""
    df = pd.DataFrame(
        {
            "ID": ["A1", "A2", "A3"],
            "C1": [(5.0, 7.0, 9.0)] * 3,
            "C2": [(3.0, 5.0, 7.0)] * 3,
        }
    )
    res = FuzzyTOPSISSolver().solve(
        {"C1": 0.6, "C2": 0.4}, df, criteria_types={"C1": "benefit", "C2": "cost"}
    )
    assert set(res["Fuzzy_TOPSIS_Rank"]) == {1}
    assert np.all(np.isfinite(res["Fuzzy_TOPSIS_Score"]))


def test_fuzzy_topsis_single_alternative():
    df = pd.DataFrame({"ID": ["OnlyOne"], "C1": [(3.0, 5.0, 7.0)]})
    res = FuzzyTOPSISSolver().solve({"C1": 1.0}, df, criteria_types={"C1": "benefit"})
    assert len(res) == 1
    assert res["Fuzzy_TOPSIS_Rank"].iloc[0] == 1
    assert np.isfinite(res["Fuzzy_TOPSIS_Score"].iloc[0])


@pytest.mark.parametrize(
    "bad_tfn, match_pattern",
    [
        ((5.0, 3.0, 7.0), "ordering"),       # a > b
        ((3.0, 8.0, 7.0), "ordering"),       # b > c
        ((-1.0, 2.0, 3.0), "non-negative"),  # negative component
        ((1.0, 2.0), "3 \\(TFN\\) or 4"),    # wrong tuple length
        ((1.0, np.nan, 3.0), "NaN"),         # NaN
        ("UNKNOWN_TERM", "Unknown linguistic term"),
    ],
)
def test_fuzzy_topsis_invalid_fuzzy_numbers_rejected(bad_tfn, match_pattern):
    with pytest.raises(FuzzyTOPSISValidationError, match=match_pattern):
        parse_fuzzy_number(bad_tfn)


def test_fuzzy_topsis_cost_criterion_zero_value_rejected():
    """Cost normalization divides a_j^- by (c, b, a); zero in a cost criterion must raise FuzzyTOPSISValidationError."""
    df = pd.DataFrame(
        {
            "ID": ["A1", "A2"],
            "CostCol": [(0.0, 1.0, 2.0), (1.0, 2.0, 3.0)],
        }
    )
    with pytest.raises(FuzzyTOPSISValidationError, match="non-positive"):
        FuzzyTOPSISSolver().solve(
            {"CostCol": 1.0}, df, criteria_types={"CostCol": "cost"}
        )


def test_fuzzy_topsis_benefit_all_zero_rejected():
    """Benefit normalization divides by c_j^* = max c_ij; all zeros must raise FuzzyTOPSISValidationError."""
    df = pd.DataFrame(
        {
            "ID": ["A1", "A2"],
            "BenCol": [(0.0, 0.0, 0.0), (0.0, 0.0, 0.0)],
        }
    )
    with pytest.raises(FuzzyTOPSISValidationError, match="c_j\\^\\*"):
        FuzzyTOPSISSolver().solve(
            {"BenCol": 1.0}, df, criteria_types={"BenCol": "benefit"}
        )


def test_fuzzy_topsis_zero_sum_weights_rejected():
    df = pd.DataFrame({"ID": ["A1", "A2"], "C1": [(1, 2, 3), (2, 3, 4)]})
    with pytest.raises(FuzzyTOPSISValidationError, match="positive sum"):
        FuzzyTOPSISSolver().solve({"C1": 0.0}, df, criteria_types={"C1": "benefit"})


# =========================================================================== #
# 5. End-to-End Integration: DEMATEL -> Fuzzy TOPSIS & MCDMSolverEngine
# =========================================================================== #


def test_dematel_to_fuzzy_topsis_and_solver_engine_integration():
    """
    End-to-end integration test:
    1. Run DEMATEL on supplier criteria direct relation matrix to derive prominence weights.
    2. Feed DEMATEL weights into MCDMSolverEngine across TOPSIS, FUZZY_TOPSIS, and VIKOR.
    """
    engine = MCDMSolverEngine()
    supplier_criteria = [
        "Quality Performance",
        "Delivery Performance",
        "Cost / Price Competitiveness",
    ]
    direct_z = np.array(
        [
            [0.0, 2.0, 3.0],
            [1.0, 0.0, 2.0],
            [2.0, 1.0, 0.0],
        ]
    )

    dematel_res = engine.run_dematel(direct_z, criteria_names=supplier_criteria)
    assert set(dematel_res.weights.keys()) == set(supplier_criteria)
    assert sum(dematel_res.weights.values()) == pytest.approx(1.0)

    # Supplier evaluation DataFrame with crisp scores (compatible with all methods)
    scores_df = pd.DataFrame(
        {
            "ID": ["S1", "S2", "S3"],
            "Quality Performance": [9.0, 7.0, 5.0],
            "Delivery Performance": [8.0, 8.0, 6.0],
            "Cost / Price Competitiveness": [4.0, 6.0, 8.0],  # cost criterion (lower is better)
        }
    )

    merged = engine.run_analysis(
        entity_type="supplier",
        scores_df=scores_df,
        weight_scheme_names=["dematel_weights"],
        methods=["TOPSIS", "FUZZY_TOPSIS", "VIKOR"],
        custom_weights={"dematel_weights": dematel_res.weights},
    )

    assert "Fuzzy_TOPSIS_dematel_weights_Score" in merged.columns
    assert "Fuzzy_TOPSIS_dematel_weights_Rank" in merged.columns
    assert "TOPSIS_dematel_weights_Rank" in merged.columns
    assert "VIKOR_dematel_weights_Rank" in merged.columns

    # S1 dominates on both benefit criteria and has the lowest cost -> Rank 1 across all methods
    s1_row = merged.set_index("ID").loc["S1"]
    assert s1_row["Fuzzy_TOPSIS_dematel_weights_Rank"] == 1
    assert s1_row["TOPSIS_dematel_weights_Rank"] == 1
    assert s1_row["VIKOR_dematel_weights_Rank"] == 1
