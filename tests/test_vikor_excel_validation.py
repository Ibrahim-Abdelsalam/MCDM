"""Comprehensive validation test suite for VIKOR method using the benchmark Excel dataset.

Audits VIKORSolver against 'tests/syn data corrected 1.xlsx' across:
- Suppliers (100 entities) across longitudinal evaluation years (2018–2023)
- Buyers (25 entities) across longitudinal evaluation years (2018–2023)
- Direct weights vs. AHP pairwise weights
- Parameter sensitivity for v in [0.0, 0.25, 0.50, 0.75, 1.0]
- Mathematical equivalence against the textbook VIKOR reference oracle at 1e-12 tolerance
- VIKOR compromise solution acceptance conditions (C1: acceptable advantage, C2: acceptable stability)
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from scipy.stats import spearmanr

from app.core.criteria import CriteriaConfig
from app.core.vikor import VIKORSolver

EXCEL_PATH = Path(__file__).resolve().parent / "syn data corrected 1.xlsx"


# --------------------------------------------------------------------------- #
# Reference Textbook Oracle
# --------------------------------------------------------------------------- #

def reference_vikor(
    X: np.ndarray,
    w: np.ndarray,
    is_benefit: np.ndarray,
    v: float = 0.5,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Independent reference implementation of textbook VIKOR (Opricovic & Tzeng)."""
    X = np.asarray(X, dtype=float)
    w = np.asarray(w, dtype=float)
    w = w / w.sum()

    best = np.where(is_benefit, X.max(axis=0), X.min(axis=0))
    worst = np.where(is_benefit, X.min(axis=0), X.max(axis=0))
    span = best - worst

    d = np.zeros_like(X)
    nz = np.abs(span) > 1e-12
    d[:, nz] = w[nz] * np.abs(best[nz] - X[:, nz]) / np.abs(span[nz])

    S = d.sum(axis=1)
    R = d.max(axis=1)

    def _scale(arr: np.ndarray) -> np.ndarray:
        rng = arr.max() - arr.min()
        return np.zeros_like(arr) if rng <= 1e-12 else (arr - arr.min()) / rng

    Q = v * _scale(S) + (1.0 - v) * _scale(R)
    return S, R, Q


def reference_compromise(
    ids: list[str],
    S: np.ndarray,
    R: np.ndarray,
    Q: np.ndarray,
    tol: float = 1e-12,
) -> dict:
    """Textbook VIKOR compromise solution condition verification."""
    m = len(Q)
    order = np.argsort(Q, kind="stable")
    if m == 1:
        return {"c1": True, "c2": True, "group": [ids[order[0]]], "status": "unique"}

    dq = 1.0 / (m - 1)
    a1, a2 = order[0], order[1]
    c1 = bool(Q[a2] - Q[a1] >= dq - tol)
    c2 = bool((abs(S[a1] - S.min()) <= tol) or (abs(R[a1] - R.min()) <= tol))

    if c1 and c2:
        grp = [ids[a1]]
        status = "unique"
    elif c1:
        grp = [ids[a1], ids[a2]]
        status = "pair"
    else:
        grp = [ids[i] for i in order if Q[i] - Q[a1] < dq - tol]
        status = "group"

    return {"c1": c1, "c2": c2, "group": grp, "status": status, "dq": dq}


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #

@pytest.fixture(scope="module")
def excel_data():
    """Load benchmark Excel sheets once per module."""
    if not EXCEL_PATH.exists():
        pytest.skip(f"Benchmark Excel file not found: {EXCEL_PATH}")

    xl = pd.ExcelFile(EXCEL_PATH)
    supplier_ratings = pd.read_excel(xl, sheet_name="Supplier_Ratings")
    buyer_ratings = pd.read_excel(xl, sheet_name="Buyer_Ratings")
    ahp_weights = pd.read_excel(xl, sheet_name="AHP_Weights")
    direct_weights = pd.read_excel(xl, sheet_name="Direct_Weights")

    return {
        "supplier_ratings": supplier_ratings,
        "buyer_ratings": buyer_ratings,
        "ahp_weights": ahp_weights,
        "direct_weights": direct_weights,
    }


# --------------------------------------------------------------------------- #
# Validation Tests: Supplier Longitudinal Evaluations (2018 - 2023)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("year", [2018, 2019, 2020, 2021, 2022, 2023])
def test_vikor_supplier_longitudinal_matches_oracle(excel_data, year):
    """Verify VIKOR solver exactly matches textbook oracle for suppliers in each year."""
    df_s = excel_data["supplier_ratings"]
    df_w = excel_data["ahp_weights"]

    # Filter year & pivot to decision matrix (use raw_value so Cost is inverted only once)
    df_year = df_s[df_s["year"] == year]
    matrix = (
        df_year.pivot(index="entity_id", columns="criterion", values="raw_value")
        .reset_index()
        .rename(columns={"entity_id": "ID"})
    )
    assert not matrix.empty, f"No supplier data for year {year}"
    assert not matrix.isna().any().any(), f"Matrix contains NaNs for year {year}"

    # Mean AHP weights for suppliers in that year
    w_series = (
        df_w[(df_w["entity_type"] == "supplier") & (df_w["year"] == year)]
        .groupby("criterion")["ahp_weight"]
        .mean()
    )
    weights = w_series.to_dict()
    assert len(weights) == 9

    # Solver run
    solver = VIKORSolver()
    res = solver.solve(weights, matrix, v=0.5)

    # Invariants checks
    assert len(res) == len(matrix)
    assert list(res.columns) == ["ID", "VIKOR_Score", "VIKOR_Rank", "VIKOR_S", "VIKOR_R", "VIKOR_Q"]
    assert (res["VIKOR_Score"] >= 0.0).all() and (res["VIKOR_Score"] <= 1.0 + 1e-12).all()
    assert (res["VIKOR_Rank"] >= 1).all() and (res["VIKOR_Rank"] <= len(res)).all()
    np.testing.assert_allclose(res["VIKOR_Score"].to_numpy(), 1.0 - res["VIKOR_Q"].to_numpy(), atol=1e-12)

    # Textbook oracle comparison
    criteria_names = [k for k in weights if k in matrix.columns]
    X = matrix[criteria_names].to_numpy(dtype=float)
    w_vec = np.array([weights[k] for k in criteria_names], dtype=float)
    cfg = CriteriaConfig.get_all_criteria("supplier")
    is_benefit = np.array([cfg[k]["type"].lower() == "benefit" for k in criteria_names], dtype=bool)

    ref_S, ref_R, ref_Q = reference_vikor(X, w_vec, is_benefit, v=0.5)

    res_indexed = res.set_index("ID").loc[matrix["ID"]]
    np.testing.assert_allclose(res_indexed["VIKOR_S"].to_numpy(), ref_S, atol=1e-12)
    np.testing.assert_allclose(res_indexed["VIKOR_R"].to_numpy(), ref_R, atol=1e-12)
    np.testing.assert_allclose(res_indexed["VIKOR_Q"].to_numpy(), ref_Q, atol=1e-12)

    # Compromise solution verification
    comp = solver.compromise_solution(res)
    ref_comp = reference_compromise(list(matrix["ID"]), ref_S, ref_R, ref_Q)

    assert comp["condition_1"] == ref_comp["c1"]
    assert comp["condition_2"] == ref_comp["c2"]
    assert comp["group"] == ref_comp["group"]
    assert comp["status"] == ref_comp["status"]


# --------------------------------------------------------------------------- #
# Validation Tests: Buyer Longitudinal Evaluations (2018 - 2023)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("year", [2018, 2019, 2020, 2021, 2022, 2023])
def test_vikor_buyer_longitudinal_matches_oracle(excel_data, year):
    """Verify VIKOR solver exactly matches textbook oracle for buyers in each year."""
    df_b = excel_data["buyer_ratings"]
    df_w = excel_data["ahp_weights"]

    df_year = df_b[df_b["year"] == year]
    matrix = (
        df_year.pivot(index="entity_id", columns="criterion", values="raw_value")
        .reset_index()
        .rename(columns={"entity_id": "ID"})
    )
    assert len(matrix) == 25

    w_series = (
        df_w[(df_w["entity_type"] == "buyer") & (df_w["year"] == year)]
        .groupby("criterion")["ahp_weight"]
        .mean()
    )
    weights = w_series.to_dict()
    assert len(weights) == 9

    solver = VIKORSolver()
    res = solver.solve(weights, matrix, v=0.5)

    assert len(res) == 25
    assert (res["VIKOR_Score"] >= 0.0).all() and (res["VIKOR_Score"] <= 1.0 + 1e-12).all()

    criteria_names = [k for k in weights if k in matrix.columns]
    X = matrix[criteria_names].to_numpy(dtype=float)
    w_vec = np.array([weights[k] for k in criteria_names], dtype=float)
    cfg = CriteriaConfig.get_all_criteria("buyer")
    is_benefit = np.array([cfg[k]["type"].lower() == "benefit" for k in criteria_names], dtype=bool)

    ref_S, ref_R, ref_Q = reference_vikor(X, w_vec, is_benefit, v=0.5)

    res_indexed = res.set_index("ID").loc[matrix["ID"]]
    np.testing.assert_allclose(res_indexed["VIKOR_S"].to_numpy(), ref_S, atol=1e-12)
    np.testing.assert_allclose(res_indexed["VIKOR_R"].to_numpy(), ref_R, atol=1e-12)
    np.testing.assert_allclose(res_indexed["VIKOR_Q"].to_numpy(), ref_Q, atol=1e-12)

    comp = solver.compromise_solution(res)
    ref_comp = reference_compromise(list(matrix["ID"]), ref_S, ref_R, ref_Q)
    assert comp["group"] == ref_comp["group"]
    assert comp["status"] == ref_comp["status"]


# --------------------------------------------------------------------------- #
# Sensitivity & Monotonicity Tests
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("v", [0.0, 0.25, 0.50, 0.75, 1.0])
def test_vikor_v_parameter_sensitivity(excel_data, v):
    """Verify VIKOR correctly shifts between consensus (v=1) and regret veto (v=0)."""
    df_s = excel_data["supplier_ratings"]
    df_w = excel_data["ahp_weights"]

    df_2023 = df_s[df_s["year"] == 2023]
    matrix = (
        df_2023.pivot(index="entity_id", columns="criterion", values="raw_value")
        .reset_index()
        .rename(columns={"entity_id": "ID"})
    )
    w_series = (
        df_w[(df_w["entity_type"] == "supplier") & (df_w["year"] == 2023)]
        .groupby("criterion")["ahp_weight"]
        .mean()
    )
    weights = w_series.to_dict()

    solver = VIKORSolver()
    res = solver.solve(weights, matrix, v=v)

    # At v=1, Q is strictly normalized S
    s = res["VIKOR_S"].to_numpy()
    r = res["VIKOR_R"].to_numpy()
    q = res["VIKOR_Q"].to_numpy()

    s_norm = (s - s.min()) / (s.max() - s.min())
    r_norm = (r - r.min()) / (r.max() - r.min())
    expected_q = v * s_norm + (1.0 - v) * r_norm

    np.testing.assert_allclose(q, expected_q, atol=1e-12)


def test_vikor_direct_vs_ahp_weights_correlation(excel_data):
    """Verify high ranking alignment between Direct Weights and AHP Weights on suppliers."""
    df_s = excel_data["supplier_ratings"]
    df_ahp = excel_data["ahp_weights"]
    df_dir = excel_data["direct_weights"]

    df_2023 = df_s[df_s["year"] == 2023]
    matrix = (
        df_2023.pivot(index="entity_id", columns="criterion", values="raw_value")
        .reset_index()
        .rename(columns={"entity_id": "ID"})
    )

    w_ahp = (
        df_ahp[(df_ahp["entity_type"] == "supplier") & (df_ahp["year"] == 2023)]
        .groupby("criterion")["ahp_weight"]
        .mean()
        .to_dict()
    )
    w_dir = (
        df_dir[(df_dir["entity_type"] == "supplier") & (df_dir["year"] == 2023)]
        .groupby("criterion")["direct_weight"]
        .mean()
        .to_dict()
    )

    solver = VIKORSolver()
    res_ahp = solver.solve(w_ahp, matrix, v=0.5).set_index("ID")
    res_dir = solver.solve(w_dir, matrix, v=0.5).set_index("ID")

    # Calculate Spearman correlation
    rho, pval = spearmanr(res_ahp["VIKOR_Rank"], res_dir["VIKOR_Rank"])
    assert rho > 0.85, f"Expected high Spearman correlation between AHP and Direct weights, got {rho:.4f}"


def test_vikor_cost_criterion_directionality():
    """Verify Cost / Price Competitiveness is properly treated as a cost criterion."""
    solver = VIKORSolver()
    # 2 alternatives identical in all criteria except Cost
    cfg = CriteriaConfig.get_all_criteria("supplier")
    assert cfg["Cost / Price Competitiveness"]["type"] == "cost"

    crit_names = list(cfg.keys())
    alt_low_cost = {c: 5.0 for c in crit_names}
    alt_low_cost["Cost / Price Competitiveness"] = 2.0  # cheaper, better
    alt_low_cost["ID"] = "SUP_CHEAP"

    alt_high_cost = {c: 5.0 for c in crit_names}
    alt_high_cost["Cost / Price Competitiveness"] = 9.0  # expensive, worse
    alt_high_cost["ID"] = "SUP_EXPENSIVE"

    test_df = pd.DataFrame([alt_low_cost, alt_high_cost])
    equal_weights = {c: 1.0 / len(crit_names) for c in crit_names}

    res = solver.solve(equal_weights, test_df)
    cheap_row = res[res["ID"] == "SUP_CHEAP"].iloc[0]
    expensive_row = res[res["ID"] == "SUP_EXPENSIVE"].iloc[0]

    assert cheap_row["VIKOR_Rank"] == 1
    assert expensive_row["VIKOR_Rank"] == 2
    assert cheap_row["VIKOR_Score"] > expensive_row["VIKOR_Score"]
    assert cheap_row["VIKOR_Q"] < expensive_row["VIKOR_Q"]


def test_raw_value_cost_equals_normalized_rating_all_benefit(excel_data):
    """Verify raw_value (Cost='cost') matches normalized_rating (all='benefit') with zero double-inversion."""
    df_s = excel_data["supplier_ratings"]
    df_w = excel_data["ahp_weights"]

    df_2023 = df_s[df_s["year"] == 2023]
    mat_raw = (
        df_2023.pivot(index="entity_id", columns="criterion", values="raw_value")
        .reset_index()
        .rename(columns={"entity_id": "ID"})
    )
    mat_norm = (
        df_2023.pivot(index="entity_id", columns="criterion", values="normalized_rating")
        .reset_index()
        .rename(columns={"entity_id": "ID"})
    )
    weights = (
        df_w[(df_w["entity_type"] == "supplier") & (df_w["year"] == 2023)]
        .groupby("criterion")["ahp_weight"]
        .mean()
        .to_dict()
    )

    solver = VIKORSolver()
    # 1. Solve on raw_value using canonical types (Cost / Price Competitiveness = 'cost')
    res_raw = solver.solve(weights, mat_raw, v=0.5).set_index("ID")

    # 2. Solve on normalized_rating with all criteria treated as 'benefit' (since normalized_rating is pre-oriented)
    all_benefit_types = {c: "benefit" for c in weights}
    res_norm_benefit = solver.solve(
        weights, mat_norm, v=0.5, criteria_types=all_benefit_types
    ).set_index("ID").loc[res_raw.index]

    # Stored raw_value (2 decimals) and normalized_rating (4 decimals) agree within rounding tolerance (1e-4)
    # and produce 100% identical rankings across all 97 suppliers
    np.testing.assert_allclose(res_raw["VIKOR_S"], res_norm_benefit["VIKOR_S"], atol=1e-4)
    np.testing.assert_allclose(res_raw["VIKOR_R"], res_norm_benefit["VIKOR_R"], atol=1e-4)
    np.testing.assert_allclose(res_raw["VIKOR_Q"], res_norm_benefit["VIKOR_Q"], atol=1e-4)
    np.testing.assert_allclose(res_raw["VIKOR_Score"], res_norm_benefit["VIKOR_Score"], atol=1e-4)
    assert (res_raw["VIKOR_Rank"] == res_norm_benefit["VIKOR_Rank"]).all()

    # Exact affine-invariance proof (atol=1e-12) when normalizing unrounded from mat_raw
    mat_exact_norm = mat_raw.copy()
    for c in weights:
        if c == "Cost / Price Competitiveness":
            mat_exact_norm[c] = (10.0 - mat_raw[c]) / 9.0
        else:
            mat_exact_norm[c] = (mat_raw[c] - 1.0) / 9.0
    res_exact_norm = solver.solve(
        weights, mat_exact_norm, v=0.5, criteria_types=all_benefit_types
    ).set_index("ID").loc[res_raw.index]
    np.testing.assert_allclose(res_raw["VIKOR_Q"], res_exact_norm["VIKOR_Q"], atol=1e-12)

