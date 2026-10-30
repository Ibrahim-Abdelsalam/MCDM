"""Regression tests for AHP consistency metrics computation and reference values."""

from __future__ import annotations

import sys
from pathlib import Path
import numpy as np
import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from app.core.synthetic import PlatformDatasetGenerator
from app.core.synthetic.ahp_generator import AHPGenerator
from app.core.synthetic import config


def test_ri_table():
    """Verify Saaty Random Index lookup table values."""
    assert config.SAATY_RI[3] == 0.58
    assert config.SAATY_RI[4] == 0.90
    assert config.SAATY_RI[9] == 1.45


def test_3x3_matrix_metrics():
    """Verify metrics for standard 3x3 reciprocal matrix."""
    gen = AHPGenerator(seed=42)
    matrix = np.array([
        [1.0, 3.0, 5.0],
        [1.0 / 3.0, 1.0, 3.0],
        [1.0 / 5.0, 1.0 / 3.0, 1.0],
    ], dtype=float)
    w, l_max, ci, cr = gen._compute_ahp_metrics(matrix)
    
    expected_w = np.array([0.63698557, 0.25828499, 0.10472943])
    np.testing.assert_allclose(np.round(w, 8), expected_w, atol=1e-8)
    assert round(l_max, 8) == 3.03851109
    assert round(ci, 8) == 0.01925555
    assert round(cr, 8) == 0.03319922
    assert cr < 0.1


def test_4x4_consistent_matrix_metrics():
    """Verify metrics for perfectly consistent 4x4 matrix."""
    gen = AHPGenerator(seed=42)
    matrix = np.array([
        [1.0, 2.0, 4.0, 8.0],
        [0.5, 1.0, 2.0, 4.0],
        [0.25, 0.5, 1.0, 2.0],
        [0.125, 0.25, 0.5, 1.0],
    ], dtype=float)
    w, l_max, ci, cr = gen._compute_ahp_metrics(matrix)
    
    expected_w = np.array([0.53333333, 0.26666667, 0.13333333, 0.06666667])
    np.testing.assert_allclose(np.round(w, 8), expected_w, atol=1e-8)
    assert round(l_max, 8) == 4.0
    assert round(ci, 8) == 0.0
    assert round(cr, 8) == 0.0
    assert ci >= 0.0
    assert cr >= 0.0


def test_3x3_inconsistent_matrix_metrics():
    """Verify metrics for 3x3 inconsistent matrix."""
    gen = AHPGenerator(seed=42)
    matrix = np.array([
        [1.0, 5.0, 9.0],
        [0.2, 1.0, 0.5],
        [1.0 / 9.0, 2.0, 1.0],
    ], dtype=float)
    w, l_max, ci, cr = gen._compute_ahp_metrics(matrix)
    
    assert round(l_max, 8) == 3.18509680
    assert round(ci, 8) == 0.09254840
    assert round(cr, 8) == 0.15956621
    assert cr > 0.1


def test_seed_42_scenario_exp_00001():
    """Verify EXP-00001 / SCN-2023-FMC / 2023 scenario consistency metrics."""
    platform_gen = PlatformDatasetGenerator(seed=42)
    sheets = platform_gen.generate_all(100, 25, 2018, 2023)
    
    pairwise_df = sheets["AHP_Pairwise"]
    weights_df = sheets["AHP_Weights"]
    
    expert_id = "EXP-00001"
    year = 2023
    scenario_id = "SCN-2023-FMC"
    
    p_sub = pairwise_df[(pairwise_df["expert_id"] == expert_id) & (pairwise_df["year"] == year) & (pairwise_df["scenario_id"] == scenario_id)]
    w_sub = weights_df[(weights_df["expert_id"] == expert_id) & (weights_df["year"] == year)]
    c_sub = w_sub.iloc[0]
    
    criteria_order = list(w_sub["criterion"].values)
    n = len(criteria_order)
    c_idx = {c: i for i, c in enumerate(criteria_order)}
    # AHP_Pairwise stores the full 9x9 matrix (81 rows): rebuild it exactly as stored
    assert len(p_sub) == n * n
    matrix = np.full((n, n), np.nan)
    for _, row in p_sub.iterrows():
        i = c_idx[row["criterion_i"]]
        j = c_idx[row["criterion_j"]]
        matrix[i, j] = float(row["comparison_value"])
    assert not np.isnan(matrix).any()

    evals, evecs = np.linalg.eig(matrix)
    max_idx = np.argmax(np.real(evals))
    l_max_indep = float(np.real(evals[max_idx]))
    ci_indep = max(0.0, float((l_max_indep - n) / (n - 1)))
    ri_indep = config.SAATY_RI.get(n, 1.45)
    cr_indep = max(0.0, float(ci_indep / ri_indep)) if ri_indep > 0 else 0.0
    
    # Assert lambda_max and CR match independently computed values to 4 decimals
    assert c_sub["lambda_max"] == pytest.approx(round(l_max_indep, 4), abs=5e-5)
    assert c_sub["CI"] == pytest.approx(round(ci_indep, 4), abs=5e-5)
    assert c_sub["CR"] == pytest.approx(round(cr_indep, 4), abs=5e-5)

    # Verify close to reference values (~9.167160 and ~0.014410)
    assert round(l_max_indep, 4) == 9.1672
    assert round(cr_indep, 4) == 0.0144


def test_all_ones_matrix_has_zero_cr():
    """Equal-weight matrices (all comparisons = 1) must give CR = 0 exactly."""
    gen = AHPGenerator(seed=42)
    w, l_max, ci, cr = gen._compute_ahp_metrics(np.ones((9, 9)))
    np.testing.assert_allclose(w, np.full(9, 1 / 9), atol=1e-12)
    assert round(cr, 4) == 0.0
    assert ci >= 0.0 and cr >= 0.0
