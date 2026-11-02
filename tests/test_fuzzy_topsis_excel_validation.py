"""Comprehensive validation test suite for Fuzzy TOPSIS using the benchmark Excel dataset.

Audits FuzzyTOPSISSolver against 'tests/syn data corrected 1.xlsx' across:
- Suppliers (100 entities) across longitudinal evaluation years (2018–2023)
- Buyers (25 entities) across longitudinal evaluation years (2018–2023)
- Direct weights vs. AHP pairwise weights
- Input representations: Crisp continuous ratings, Triangular Fuzzy Numbers (TFNs),
  and 5-Point Linguistic ratings (VL, L, M, H, VH)
- Mathematical invariants: CC in [0, 1], d+ >= 0, d- >= 0, CC = d- / (d+ + d-)
- Cost criterion minimization (Chen 2000 linear normalization a- / x_ij)
- Cross-method rank alignment against Classical TOPSIS (rho > 0.98) and VIKOR (rho > 0.90)
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from scipy.stats import spearmanr

from app.core.criteria import CriteriaConfig
from app.core.fuzzy_topsis import FuzzyTOPSISSolver
from app.core.topsis import TOPSISSolver
from app.core.vikor import VIKORSolver

EXCEL_PATH = Path(__file__).resolve().parent / "syn data corrected 1.xlsx"


# --------------------------------------------------------------------------- #
# Fixtures & Helpers
# --------------------------------------------------------------------------- #

@pytest.fixture(scope="module")
def excel_data():
    """Load benchmark Excel sheets once per test module."""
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


def to_linguistic_term(val: float) -> str:
    """Map 1-10 continuous ratings into Table 20 5-point linguistic scale."""
    if val < 3.0:
        return "VL"
    if val < 5.0:
        return "L"
    if val < 7.0:
        return "A"
    if val < 8.5:
        return "H"
    return "VH"


# --------------------------------------------------------------------------- #
# 1. Supplier Longitudinal Validation (2018 - 2023)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("year", [2018, 2019, 2020, 2021, 2022, 2023])
def test_fuzzy_topsis_supplier_longitudinal(excel_data, year):
    """Verify Fuzzy TOPSIS computes correct scores, ranks, and invariants for suppliers."""
    df_s = excel_data["supplier_ratings"]
    df_w = excel_data["ahp_weights"]

    df_year = df_s[df_s["year"] == year]
    matrix = (
        df_year.pivot(index="entity_id", columns="criterion", values="raw_value")
        .reset_index()
        .rename(columns={"entity_id": "ID"})
    )
    assert not matrix.empty
    assert not matrix.isna().any().any()

    # AHP weights for suppliers in given year
    weights = (
        df_w[(df_w["entity_type"] == "supplier") & (df_w["year"] == year)]
        .groupby("criterion")["ahp_weight"]
        .mean()
        .to_dict()
    )
    assert len(weights) == 9

    solver = FuzzyTOPSISSolver()
    res = solver.solve(weights, matrix)

    # Invariants checks
    assert len(res) == len(matrix)
    assert list(res.columns) == [
        "ID",
        "Fuzzy_TOPSIS_Score",
        "Fuzzy_TOPSIS_Rank",
        "Fuzzy_TOPSIS_D_Plus",
        "Fuzzy_TOPSIS_D_Minus",
        "Fuzzy_TOPSIS_CC",
    ]

    cc = res["Fuzzy_TOPSIS_Score"].to_numpy()
    d_plus = res["Fuzzy_TOPSIS_D_Plus"].to_numpy()
    d_minus = res["Fuzzy_TOPSIS_D_Minus"].to_numpy()

    # Bound assertions: CC in [0, 1], d+ >= 0, d- >= 0
    assert (cc >= 0.0).all() and (cc <= 1.0 + 1e-12).all()
    assert (d_plus >= 0.0).all() and (d_minus >= 0.0).all()

    # Closeness coefficient identity: CC = d- / (d+ + d-)
    expected_cc = np.divide(d_minus, d_plus + d_minus, out=np.zeros_like(d_minus), where=(d_plus + d_minus) > 1e-12)
    np.testing.assert_allclose(cc, expected_cc, atol=1e-12)

    # Monotonicity: Rank 1 must have the maximum CC
    ranks = res["Fuzzy_TOPSIS_Rank"].to_numpy()
    assert ranks[0] == 1
    assert cc[0] == np.max(cc)
    assert (np.diff(cc) <= 1e-12).all(), "Results must be sorted descending by closeness coefficient"

    # Comparison with Classical TOPSIS (high rank correlation)
    topsis_res = TOPSISSolver().solve(weights, matrix).set_index("ID")
    rho, _ = spearmanr(ranks, topsis_res.loc[res["ID"], "TOPSIS_Rank"])
    assert rho > 0.98, f"Expected Spearman > 0.98 with classical TOPSIS, got {rho:.4f}"


# --------------------------------------------------------------------------- #
# 2. Buyer Longitudinal Validation (2018 - 2023)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("year", [2018, 2019, 2020, 2021, 2022, 2023])
def test_fuzzy_topsis_buyer_longitudinal(excel_data, year):
    """Verify Fuzzy TOPSIS computes correct scores, ranks, and invariants for buyers."""
    df_b = excel_data["buyer_ratings"]
    df_w = excel_data["ahp_weights"]

    df_year = df_b[df_b["year"] == year]
    matrix = (
        df_year.pivot(index="entity_id", columns="criterion", values="raw_value")
        .reset_index()
        .rename(columns={"entity_id": "ID"})
    )
    assert len(matrix) == 25

    weights = (
        df_w[(df_w["entity_type"] == "buyer") & (df_w["year"] == year)]
        .groupby("criterion")["ahp_weight"]
        .mean()
        .to_dict()
    )
    assert len(weights) == 9

    solver = FuzzyTOPSISSolver()
    res = solver.solve(weights, matrix)

    assert len(res) == 25
    cc = res["Fuzzy_TOPSIS_Score"].to_numpy()
    d_plus = res["Fuzzy_TOPSIS_D_Plus"].to_numpy()
    d_minus = res["Fuzzy_TOPSIS_D_Minus"].to_numpy()

    assert (cc >= 0.0).all() and (cc <= 1.0 + 1e-12).all()
    assert (d_plus >= 0.0).all() and (d_minus >= 0.0).all()

    # Closeness coefficient identity
    expected_cc = np.divide(d_minus, d_plus + d_minus, out=np.zeros_like(d_minus), where=(d_plus + d_minus) > 1e-12)
    np.testing.assert_allclose(cc, expected_cc, atol=1e-12)

    # Monotonicity & ranking correlation
    topsis_res = TOPSISSolver().solve(weights, matrix).set_index("ID")
    rho, _ = spearmanr(res["Fuzzy_TOPSIS_Rank"], topsis_res.loc[res["ID"], "TOPSIS_Rank"])
    assert rho > 0.97, f"Expected Spearman > 0.97 with classical TOPSIS, got {rho:.4f}"


# --------------------------------------------------------------------------- #
# 3. Fuzzy Modalities: Triangular Fuzzy Numbers (TFN) & Linguistic Scale
# --------------------------------------------------------------------------- #

def test_fuzzy_topsis_triangular_fuzzy_numbers_ratings_and_weights(excel_data):
    """Verify Fuzzy TOPSIS when decision matrix and weights are explicit TFNs (a, b, c)."""
    df_s = excel_data["supplier_ratings"]
    df_w = excel_data["ahp_weights"]

    df_2023 = df_s[df_s["year"] == 2023]
    matrix = (
        df_2023.pivot(index="entity_id", columns="criterion", values="raw_value")
        .reset_index()
        .rename(columns={"entity_id": "ID"})
    )
    weights = (
        df_w[(df_w["entity_type"] == "supplier") & (df_w["year"] == 2023)]
        .groupby("criterion")["ahp_weight"]
        .mean()
        .to_dict()
    )

    solver = FuzzyTOPSISSolver()
    res_crisp = solver.solve(weights, matrix).set_index("ID")

    # Build TFN matrix: (max(0.1, x - 0.5), x, x + 0.5)
    matrix_tfn = matrix.copy()
    crit_cols = [c for c in matrix.columns if c != "ID"]
    for col in crit_cols:
        matrix_tfn[col] = matrix[col].apply(lambda x: (max(0.1, x - 0.5), x, x + 0.5))

    # Build TFN weights: (0.8*w, w, 1.2*w)
    weights_tfn = {k: (max(0.001, v * 0.8), v, v * 1.2) for k, v in weights.items()}

    res_tfn = solver.solve(weights_tfn, matrix_tfn).set_index("ID")

    assert len(res_tfn) == len(matrix)
    assert (res_tfn["Fuzzy_TOPSIS_Score"] >= 0.0).all()
    assert (res_tfn["Fuzzy_TOPSIS_Score"] <= 1.0 + 1e-12).all()

    # Ranks should remain highly stable (rho > 0.99)
    rho, _ = spearmanr(res_crisp["Fuzzy_TOPSIS_Rank"], res_tfn.loc[res_crisp.index, "Fuzzy_TOPSIS_Rank"])
    assert rho > 0.99, f"TFN uncertainty should preserve rank topology, got rho = {rho:.4f}"


def test_fuzzy_topsis_5point_linguistic_scale(excel_data):
    """Verify Fuzzy TOPSIS operates seamlessly on 5-point linguistic ratings (VL..VH)."""
    df_s = excel_data["supplier_ratings"]
    df_w = excel_data["ahp_weights"]

    df_2023 = df_s[df_s["year"] == 2023]
    matrix = (
        df_2023.pivot(index="entity_id", columns="criterion", values="raw_value")
        .reset_index()
        .rename(columns={"entity_id": "ID"})
    )
    weights = (
        df_w[(df_w["entity_type"] == "supplier") & (df_w["year"] == 2023)]
        .groupby("criterion")["ahp_weight"]
        .mean()
        .to_dict()
    )

    # Convert to linguistic ratings
    matrix_ling = matrix.copy()
    crit_cols = [c for c in matrix.columns if c != "ID"]
    for col in crit_cols:
        matrix_ling[col] = matrix[col].apply(to_linguistic_term)

    solver = FuzzyTOPSISSolver()
    res_ling = solver.solve(weights, matrix_ling)

    assert len(res_ling) == len(matrix)
    assert (res_ling["Fuzzy_TOPSIS_Score"] >= 0.0).all()
    assert (res_ling["Fuzzy_TOPSIS_Score"] <= 1.0).all()
    assert res_ling["Fuzzy_TOPSIS_Rank"].iloc[0] == 1


# --------------------------------------------------------------------------- #
# 4. Weight Scheme Sensitivity & Cost Directionality
# --------------------------------------------------------------------------- #

def test_fuzzy_topsis_direct_vs_ahp_weights_correlation(excel_data):
    """Verify high ranking alignment between Direct Weights and AHP Weights in Fuzzy TOPSIS."""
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

    solver = FuzzyTOPSISSolver()
    res_ahp = solver.solve(w_ahp, matrix).set_index("ID")
    res_dir = solver.solve(w_dir, matrix).set_index("ID")

    rho, _ = spearmanr(res_ahp["Fuzzy_TOPSIS_Rank"], res_dir.loc[res_ahp.index, "Fuzzy_TOPSIS_Rank"])
    assert rho > 0.85, f"Expected high Spearman correlation between AHP and Direct weights, got {rho:.4f}"


def test_fuzzy_topsis_cost_criterion_directionality():
    """Verify that lower values for cost criteria yield higher Closeness Coefficients."""
    solver = FuzzyTOPSISSolver()
    cfg = CriteriaConfig.get_all_criteria("supplier")
    assert cfg["Cost / Price Competitiveness"]["type"] == "cost"

    crit_names = list(cfg.keys())
    alt_cheap = {c: 6.0 for c in crit_names}
    alt_cheap["Cost / Price Competitiveness"] = 2.0  # cheaper, better
    alt_cheap["ID"] = "SUP_CHEAP"

    alt_expensive = {c: 6.0 for c in crit_names}
    alt_expensive["Cost / Price Competitiveness"] = 9.0  # expensive, worse
    alt_expensive["ID"] = "SUP_EXPENSIVE"

    test_df = pd.DataFrame([alt_cheap, alt_expensive])
    weights = {c: 1.0 / len(crit_names) for c in crit_names}

    res = solver.solve(weights, test_df)
    cheap_row = res[res["ID"] == "SUP_CHEAP"].iloc[0]
    exp_row = res[res["ID"] == "SUP_EXPENSIVE"].iloc[0]

    assert cheap_row["Fuzzy_TOPSIS_Rank"] == 1
    assert exp_row["Fuzzy_TOPSIS_Rank"] == 2
    assert cheap_row["Fuzzy_TOPSIS_Score"] > exp_row["Fuzzy_TOPSIS_Score"]
    assert cheap_row["Fuzzy_TOPSIS_D_Minus"] > exp_row["Fuzzy_TOPSIS_D_Minus"]
    assert cheap_row["Fuzzy_TOPSIS_D_Plus"] < exp_row["Fuzzy_TOPSIS_D_Plus"]


def test_fuzzy_topsis_cross_method_agreement_with_vikor(excel_data):
    """Verify solid rank agreement between Fuzzy TOPSIS and VIKOR on 2023 benchmark."""
    df_s = excel_data["supplier_ratings"]
    df_w = excel_data["ahp_weights"]

    df_2023 = df_s[df_s["year"] == 2023]
    matrix = (
        df_2023.pivot(index="entity_id", columns="criterion", values="raw_value")
        .reset_index()
        .rename(columns={"entity_id": "ID"})
    )
    weights = (
        df_w[(df_w["entity_type"] == "supplier") & (df_w["year"] == 2023)]
        .groupby("criterion")["ahp_weight"]
        .mean()
        .to_dict()
    )

    res_ft = FuzzyTOPSISSolver().solve(weights, matrix).set_index("ID")
    res_vik = VIKORSolver().solve(weights, matrix).set_index("ID")

    rho, _ = spearmanr(res_ft["Fuzzy_TOPSIS_Rank"], res_vik.loc[res_ft.index, "VIKOR_Rank"])
    assert rho > 0.90, f"Expected Spearman > 0.90 between Fuzzy TOPSIS and VIKOR, got {rho:.4f}"

    # Verify top overlap: At least 3 of top 5 match
    top5_ft = set(res_ft.sort_values("Fuzzy_TOPSIS_Rank").head(5).index)
    top5_vik = set(res_vik.sort_values("VIKOR_Rank").head(5).index)
    overlap = len(top5_ft & top5_vik)
    assert overlap >= 3, f"Expected at least 3 matching top-5 entities, got {overlap}"
