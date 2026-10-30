"""Default-run workbook audit: AHP metrics rebuilt from the written AHP_Pairwise sheet,
and every Validation row PASS.

The workbook is written to Excel and read back, so the matrices checked here are exactly
the values stored in the file.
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

from app.core.synthetic import PlatformDatasetGenerator

TOL_4DP = 5e-5 + 1e-12


@pytest.fixture(scope="module")
def workbook(tmp_path_factory):
    gen = PlatformDatasetGenerator(seed=42)
    sheets = gen.generate_all(100, 25, 2018, 2023)
    path = tmp_path_factory.mktemp("wb") / "syn_data_platform.xlsx"
    gen.export_to_excel(sheets, path)
    return pd.read_excel(path, sheet_name=None)


def test_workbook_layout(workbook):
    assert len(workbook) == 16
    assert workbook["AHP_Pairwise"].shape == (420 * 81, 9)
    assert workbook["AHP_Weights"].shape == (420 * 9, 19)


def test_ahp_metrics_rebuilt_from_pairwise(workbook):
    pw, aw = workbook["AHP_Pairwise"], workbook["AHP_Weights"]
    pw_groups = dict(tuple(pw.groupby(["expert_id", "year"], sort=False)))
    checked = 0
    for key, w_sub in aw.groupby(["expert_id", "year"], sort=False):
        crit = list(w_sub["criterion"])
        n = len(crit)
        idx = {c: i for i, c in enumerate(crit)}
        p_sub = pw_groups[key]
        assert len(p_sub) == n * n, key

        A = np.full((n, n), np.nan)
        for r in p_sub.itertuples(index=False):
            A[idx[r.criterion_i], idx[r.criterion_j]] = r.comparison_value
        assert not np.isnan(A).any(), key

        evals, evecs = np.linalg.eig(A)
        k = int(np.argmax(np.real(evals)))
        lam = float(np.real(evals[k]))
        w = np.real(evecs[:, k])
        w = w / w.sum()
        ci = max(0.0, (lam - n) / (n - 1))
        cr = max(0.0, ci / 1.45)

        first = w_sub.iloc[0]
        assert first["RI"] == 1.45
        np.testing.assert_allclose(w_sub["ahp_weight"].to_numpy(float), w, atol=TOL_4DP, rtol=0, err_msg=str(key))
        assert first["lambda_max"] == pytest.approx(lam, abs=TOL_4DP), key
        assert first["CI"] == pytest.approx(ci, abs=TOL_4DP), key
        assert first["CR"] == pytest.approx(cr, abs=TOL_4DP), key
        assert first["CR"] <= 0.10, key
        checked += 1
    assert checked == 420


def test_every_validation_row_passes(workbook):
    val = workbook["Validation"]
    assert len(val) == 37
    failed = val[val["result"] != "PASS"]
    assert failed.empty, failed.to_string()
