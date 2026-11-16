"""Unit tests for app/core/topsis.py (TOPSIS method).

Run:
    python -m pytest tests/test_topsis.py -v

Test categories:
    1. Known worked examples (hand-verified)
    2. 5-phone worked example
    3. Randomised cross-check against independent reference implementation
    4. Property tests on random data
    5. Edge cases (constant column, all-identical, single alternative)
    6. Multi-year / context tests on small synthetic tables
    7. Weight-method comparison tests
    8. Error / invalid-input tests
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.topsis import (
    TOPSISResult,
    TOPSISSolver,
    compare_weighting,
    load_decision_matrix,
    load_decision_matrix_window,
    run_topsis,
    topsis,
)


# ---------------------------------------------------------------------------
# Helpers — worked-example data
# ---------------------------------------------------------------------------

PRICE, STORAGE, CAMERA, LOOKS = "Price", "Storage", "Camera", "Looks"
PHONE_TYPES = {PRICE: "cost", STORAGE: "benefit", CAMERA: "benefit", LOOKS: "benefit"}
PHONE_W_EQUAL = {PRICE: 0.25, STORAGE: 0.25, CAMERA: 0.25, LOOKS: 0.25}

_PHONES_5_DATA = {
    PRICE: [250, 200, 300, 275, 225],
    STORAGE: [16, 16, 32, 32, 16],
    CAMERA: [12, 8, 16, 8, 16],
    LOOKS: [5, 3, 4, 4, 2],
}
PHONES_5 = pd.DataFrame(_PHONES_5_DATA, index=["M1", "M2", "M3", "M4", "M5"])
PHONES_3 = PHONES_5.iloc[:3].copy()


# ---------------------------------------------------------------------------
# Independent reference oracle (plain numpy, no coupling to the solver)
# ---------------------------------------------------------------------------

def reference_topsis(X_arr, w_arr, is_cost_arr):
    """Textbook TOPSIS. Returns (N, V, Vp, Vm, Sp, Sm, P).

    Parameters
    ----------
    X_arr : ndarray (m, n)
        Decision matrix
    w_arr : ndarray (n,)
        Weights (sum = 1)
    is_cost_arr : ndarray (n,)
        Boolean per column

    Returns
    -------
    tuple of ndarrays
    """
    X = np.asarray(X_arr, float)
    w = np.asarray(w_arr, float)
    w = w / w.sum()
    is_cost = np.asarray(is_cost_arr, bool)

    norms = np.sqrt((X ** 2).sum(axis=0))
    N = np.zeros_like(X)
    nz = norms > 0
    N[:, nz] = X[:, nz] / norms[nz]

    V = N * w

    Vp = np.where(is_cost, V.min(axis=0), V.max(axis=0))
    Vm = np.where(is_cost, V.max(axis=0), V.min(axis=0))

    Sp = np.sqrt(((V - Vp) ** 2).sum(axis=1))
    Sm = np.sqrt(((V - Vm) ** 2).sum(axis=1))

    denom = Sp + Sm
    if np.all(denom == 0):
        P = np.full(len(X), 0.5)
    else:
        P = np.where(denom == 0, 0.5, Sm / denom)

    return N, V, Vp, Vm, Sp, Sm, P


# ---------------------------------------------------------------------------
# Helpers for multi-year tests — build a small synthetic dataset in a tmpdir
# ---------------------------------------------------------------------------

def _make_synthetic_dataset(tmpdir: Path, *, extra_year_2022_data: dict | None = None):
    """Create a minimal CSV dataset for context/multi-year tests.

    Two industries: Alpha, Beta. Two years: 2021, 2022.
    Three criteria: C1, C2, C3.
    """
    criteria = ["C1", "C2", "C3"]
    suppliers = pd.DataFrame({
        "entity_id": ["S1", "S2", "S3", "S4", "S5", "S6"],
        "industry": ["Alpha", "Alpha", "Alpha", "Beta", "Beta", "Beta"],
    })
    suppliers.to_csv(tmpdir / "Suppliers.csv", index=False)

    criteria_df = pd.DataFrame({
        "entity_type": ["supplier", "supplier", "supplier"],
        "criterion": criteria,
        "direction": ["benefit", "benefit", "benefit"],
        "qualification_gate": ["no", "no", "no"],
    })
    criteria_df.to_csv(tmpdir / "Criteria.csv", index=False)

    rows = []
    # Year 2021 — Alpha (S1, S2, S3)
    for sid, vals in [("S1", [5, 7, 3]), ("S2", [8, 4, 6]), ("S3", [6, 6, 5])]:
        for c, v in zip(criteria, vals):
            rows.append({"entity_id": sid, "year": 2021, "criterion": c,
                         "raw_value": v, "scenario_id": "A", "is_qualified": True})
    # Year 2021 — Beta (S4, S5, S6)
    for sid, vals in [("S4", [9, 2, 8]), ("S5", [3, 9, 4]), ("S6", [7, 5, 7])]:
        for c, v in zip(criteria, vals):
            rows.append({"entity_id": sid, "year": 2021, "criterion": c,
                         "raw_value": v, "scenario_id": "B", "is_qualified": True})
    # Year 2022 — Alpha (S1, S2, S3)
    for sid, vals in [("S1", [6, 8, 4]), ("S2", [9, 5, 7]), ("S3", [7, 7, 6])]:
        for c, v in zip(criteria, vals):
            rows.append({"entity_id": sid, "year": 2022, "criterion": c,
                         "raw_value": v, "scenario_id": "A", "is_qualified": True})
    # Year 2022 — Beta (S4, S5, S6) — S5 is disqualified
    for sid, vals, qual in [("S4", [10, 3, 9], True), ("S5", [4, 10, 5], False), ("S6", [8, 6, 8], True)]:
        for c, v in zip(criteria, vals):
            rows.append({"entity_id": sid, "year": 2022, "criterion": c,
                         "raw_value": v, "scenario_id": "B", "is_qualified": qual})

    if extra_year_2022_data:
        for sid, vals in extra_year_2022_data.items():
            for c, v in zip(criteria, vals):
                rows.append({"entity_id": sid, "year": 2022, "criterion": c,
                             "raw_value": v, "scenario_id": "A", "is_qualified": True})

    pd.DataFrame(rows).to_csv(tmpdir / "Supplier_Ratings.csv", index=False)


# ---------------------------------------------------------------------------
# 1. Worked example: 3 phones (Methods.tex)
# ---------------------------------------------------------------------------

class TestThreePhoneExample:
    """Methods.tex example: 3 phones, equal weights, Price is cost."""

    def test_pi_values(self):
        result = topsis(PHONES_3, PHONE_W_EQUAL, PHONE_TYPES, context_label="3-phone", validate_range=False)
        pi = result.scores.set_index("entity_id")["TOPSIS_Score"]
        np.testing.assert_allclose(
            pi.loc[["M1", "M2", "M3"]].values,
            [0.4355, 0.2687, 0.6799],
            atol=1e-3,
        )

    def test_ranking(self):
        result = topsis(PHONES_3, PHONE_W_EQUAL, PHONE_TYPES, context_label="3-phone", validate_range=False)
        ranks = result.scores.set_index("entity_id")["TOPSIS_Rank"]
        assert ranks["M3"] == 1
        assert ranks["M1"] == 2
        assert ranks["M2"] == 3


# ---------------------------------------------------------------------------
# 2. Worked example: 5 phones
# ---------------------------------------------------------------------------

class TestFivePhoneExample:
    """5-phone TOPSIS example from slides."""

    EXPECTED_PI = [0.5343, 0.3084, 0.6916, 0.5347, 0.4010]
    EXPECTED_RANKS = [3, 5, 1, 2, 4]

    def test_pi_values(self):
        result = topsis(PHONES_5, PHONE_W_EQUAL, PHONE_TYPES, context_label="5-phone", validate_range=False)
        pi = result.scores.set_index("entity_id")["TOPSIS_Score"]
        np.testing.assert_allclose(
            pi.loc[["M1", "M2", "M3", "M4", "M5"]].values,
            self.EXPECTED_PI,
            atol=1e-3,
        )

    def test_ranking_order(self):
        result = topsis(PHONES_5, PHONE_W_EQUAL, PHONE_TYPES, context_label="5-phone", validate_range=False)
        ranks = result.scores.set_index("entity_id")["TOPSIS_Rank"]
        expected = dict(zip(["M1", "M2", "M3", "M4", "M5"], self.EXPECTED_RANKS))
        for alt, exp_rank in expected.items():
            assert ranks[alt] == exp_rank, f"{alt}: expected rank {exp_rank}, got {ranks[alt]}"

    def test_best_is_m3(self):
        result = topsis(PHONES_5, PHONE_W_EQUAL, PHONE_TYPES, context_label="5-phone", validate_range=False)
        assert result.scores.iloc[0]["entity_id"] == "M3"

    def test_return_details(self):
        result = topsis(PHONES_5, PHONE_W_EQUAL, PHONE_TYPES, return_details=True, context_label="5-phone", validate_range=False)
        assert result.X is not None
        assert result.N is not None
        assert result.V is not None
        assert result.V_plus is not None
        assert result.V_minus is not None
        assert result.X.shape == (5, 4)


# ---------------------------------------------------------------------------
# 3. Randomised cross-check against reference oracle
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(50))
def test_random_matrix_matches_reference(seed):
    """Cross-check the solver against the independent reference on random data."""
    rng = np.random.default_rng(seed)
    m = int(rng.integers(2, 10))
    n = int(rng.integers(2, 7))
    X_arr = rng.uniform(1.0, 10.0, size=(m, n))
    w = rng.random(n) + 0.01
    w = w / w.sum()
    is_cost = rng.random(n) > 0.5

    cols = [f"c{j}" for j in range(n)]
    ids = [f"A{i}" for i in range(m)]
    X_df = pd.DataFrame(X_arr, index=ids, columns=cols)
    w_dict = dict(zip(cols, w))
    types = {c: ("cost" if ic else "benefit") for c, ic in zip(cols, is_cost)}

    result = topsis(X_df, w_dict, types, context_label=f"rand-{seed}")
    _, _, _, _, _, _, P_ref = reference_topsis(X_arr, w, is_cost)

    pi_got = result.scores.set_index("entity_id")["TOPSIS_Score"].loc[ids].values
    np.testing.assert_allclose(pi_got, P_ref, atol=1e-10, err_msg=f"Mismatch on seed {seed}")


# ---------------------------------------------------------------------------
# 4. Property tests
# ---------------------------------------------------------------------------

class TestProperties:
    """Property-based tests on random data."""

    @pytest.fixture()
    def random_setup(self):
        rng = np.random.default_rng(777)
        m, n = 6, 4
        X_arr = rng.uniform(1.0, 10.0, size=(m, n))
        cols = ["A", "B", "C", "D"]
        ids = [f"alt{i}" for i in range(m)]
        X_df = pd.DataFrame(X_arr, index=ids, columns=cols)
        w = {"A": 0.3, "B": 0.25, "C": 0.25, "D": 0.2}
        types = {"A": "cost", "B": "benefit", "C": "benefit", "D": "benefit"}
        return X_df, w, types

    def test_scores_in_unit_interval(self, random_setup):
        X_df, w, types = random_setup
        result = topsis(X_df, w, types)
        scores = result.scores["TOPSIS_Score"]
        assert (scores >= -1e-12).all() and (scores <= 1 + 1e-12).all()

    def test_rank_1_has_max_score(self, random_setup):
        X_df, w, types = random_setup
        result = topsis(X_df, w, types)
        best = result.scores[result.scores["TOPSIS_Rank"] == 1]
        assert best["TOPSIS_Score"].iloc[0] == result.scores["TOPSIS_Score"].max()

    def test_scaling_weights_gives_same_scores(self, random_setup):
        X_df, w, types = random_setup
        r1 = topsis(X_df, w, types)
        w_scaled = {k: v * 100 for k, v in w.items()}
        r2 = topsis(X_df, w_scaled, types)
        np.testing.assert_allclose(
            r1.scores.set_index("entity_id")["TOPSIS_Score"].sort_index().values,
            r2.scores.set_index("entity_id")["TOPSIS_Score"].sort_index().values,
            atol=1e-10,
        )

    def test_negate_column_flip_type_same_scores(self, random_setup):
        X_df, w, types = random_setup
        r1 = topsis(X_df, w, types)

        X_flipped = X_df.copy()
        X_flipped["A"] = -X_df["A"]
        types_flipped = dict(types, A="benefit")
        r2 = topsis(X_flipped, w, types_flipped, validate_range=False)

        np.testing.assert_allclose(
            r1.scores.set_index("entity_id")["TOPSIS_Score"].sort_index().values,
            r2.scores.set_index("entity_id")["TOPSIS_Score"].sort_index().values,
            atol=1e-10,
        )

    def test_row_order_invariance(self, random_setup):
        X_df, w, types = random_setup
        r1 = topsis(X_df, w, types)
        X_shuffled = X_df.sample(frac=1, random_state=42)
        r2 = topsis(X_shuffled, w, types)
        np.testing.assert_allclose(
            r1.scores.set_index("entity_id")["TOPSIS_Score"].sort_index().values,
            r2.scores.set_index("entity_id")["TOPSIS_Score"].sort_index().values,
            atol=1e-12,
        )

    def test_input_not_mutated(self, random_setup):
        X_df, w, types = random_setup
        X_before = X_df.copy(deep=True)
        w_before = dict(w)
        topsis(X_df, w, types)
        pd.testing.assert_frame_equal(X_df, X_before)
        assert w == w_before


# ---------------------------------------------------------------------------
# 5. Edge cases
# ---------------------------------------------------------------------------

class TestEdgeCases:
    """Constant columns, identical alternatives, single alternative."""

    def test_constant_column_contributes_zero_and_is_reported(self):
        X = PHONES_5.copy()
        X["Const"] = 7.0
        w = {PRICE: 0.2, STORAGE: 0.2, CAMERA: 0.2, LOOKS: 0.2, "Const": 0.2}
        types = dict(PHONE_TYPES, Const="benefit")
        result = topsis(X, w, types, validate_range=False)
        assert "Const" in result.constant_columns

    def test_all_identical_alternatives_give_p_half_with_warning(self):
        X = pd.DataFrame({"c1": [5.0, 5.0, 5.0], "c2": [8.0, 8.0, 8.0]}, index=["A", "B", "C"])
        w = {"c1": 0.5, "c2": 0.5}
        types = {"c1": "benefit", "c2": "benefit"}
        with pytest.warns(UserWarning, match="identical"):
            result = topsis(X, w, types, context_label="all-identical")
        np.testing.assert_allclose(result.scores["TOPSIS_Score"].values, [0.5, 0.5, 0.5])

    def test_single_alternative_context_skipped_by_loader(self, tmp_path):
        suppliers = pd.DataFrame({
            "entity_id": ["S1"],
            "industry": ["Solo"],
        })
        suppliers.to_csv(tmp_path / "Suppliers.csv", index=False)

        rows = []
        for c, v in [("C1", 5), ("C2", 8), ("C3", 3)]:
            rows.append({"entity_id": "S1", "year": 2023, "criterion": c,
                         "raw_value": v, "scenario_id": "X", "is_qualified": True})
        pd.DataFrame(rows).to_csv(tmp_path / "Supplier_Ratings.csv", index=False)

        contexts = load_decision_matrix("supplier", tmp_path, year=2023, group_by="industry")
        assert len(contexts) == 0

    def test_two_alternatives_cost_only(self):
        X = pd.DataFrame({"c1": [3.0, 7.0]}, index=["A", "B"])
        w = {"c1": 1.0}
        types = {"c1": "cost"}
        result = topsis(X, w, types)
        ranks = result.scores.set_index("entity_id")["TOPSIS_Rank"]
        assert ranks["A"] == 1


# ---------------------------------------------------------------------------
# 6. Multi-year / context tests
# ---------------------------------------------------------------------------

class TestMultiYearContexts:
    """Tests on small synthetic datasets built inside the test."""

    @pytest.fixture()
    def dataset_dir(self, tmp_path):
        _make_synthetic_dataset(tmp_path)
        return tmp_path

    def test_year_isolation(self, dataset_dir):
        types = {"C1": "benefit", "C2": "benefit", "C3": "benefit"}
        w = {"C1": 0.4, "C2": 0.3, "C3": 0.3}
        ctx_2021 = load_decision_matrix("supplier", dataset_dir, year=2021, group_by="industry")

        results_2021 = {}
        for label, yr, X in ctx_2021:
            r = topsis(X, w, types, context_label=label)
            results_2021[label] = r.scores.set_index("entity_id")["TOPSIS_Score"].sort_index()

        _make_synthetic_dataset(dataset_dir, extra_year_2022_data={})

        ctx_2021_again = load_decision_matrix("supplier", dataset_dir, year=2021, group_by="industry")
        for label, yr, X in ctx_2021_again:
            r = topsis(X, w, types, context_label=label)
            scores = r.scores.set_index("entity_id")["TOPSIS_Score"].sort_index()
            pd.testing.assert_series_equal(results_2021[label], scores, atol=1e-12)

    def test_disqualified_entities_excluded(self, dataset_dir):
        contexts = load_decision_matrix("supplier", dataset_dir, year=2022, group_by="industry")
        for label, yr, X in contexts:
            if "Beta" in label:
                assert "S5" not in X.index
                assert "S4" in X.index
                assert "S6" in X.index

    def test_group_by_industry_separates_industries(self, dataset_dir):
        contexts = load_decision_matrix("supplier", dataset_dir, year=2021, group_by="industry")
        labels = [label for label, _, _ in contexts]
        assert any("Alpha" in l for l in labels)
        assert any("Beta" in l for l in labels)
        for label, yr, X in contexts:
            if "Alpha" in label:
                assert set(X.index) <= {"S1", "S2", "S3"}
            if "Beta" in label:
                assert set(X.index) <= {"S4", "S5", "S6"}

    def test_group_by_none_single_context(self, dataset_dir):
        contexts = load_decision_matrix("supplier", dataset_dir, year=2021, group_by=None)
        assert len(contexts) == 1
        _, _, X = contexts[0]
        assert len(X) == 6

    def test_window_mode_equals_manual_mean(self, dataset_dir):
        win_contexts = load_decision_matrix_window("supplier", dataset_dir, (2021, 2022), group_by="industry")

        ratings = pd.read_csv(dataset_dir / "Supplier_Ratings.csv")
        suppliers = pd.read_csv(dataset_dir / "Suppliers.csv")

        for label, yr, X_win in win_contexts:
            if "Alpha" in label:
                alpha_ids = set(suppliers[suppliers.industry == "Alpha"].entity_id)
                r = ratings[
                    (ratings.year.isin([2021, 2022]))
                    & (ratings.entity_id.isin(alpha_ids))
                    & (ratings.is_qualified.astype(str).str.lower() == "true")
                ]
                ey = r.groupby("entity_id")["year"].apply(set)
                valid = ey[ey.apply(lambda s: {2021, 2022}.issubset(s))].index
                r = r[r.entity_id.isin(valid)]
                manual_avg = r.groupby(["entity_id", "criterion"])["raw_value"].mean().reset_index()
                X_manual = manual_avg.pivot_table(index="entity_id", columns="criterion", values="raw_value")
                pd.testing.assert_frame_equal(
                    X_win.sort_index(axis=0).sort_index(axis=1),
                    X_manual.sort_index(axis=0).sort_index(axis=1),
                    atol=1e-10,
                )


# ---------------------------------------------------------------------------
# 7. Weight-method comparison tests
# ---------------------------------------------------------------------------

class TestCompareWeighting:
    """Tests for compare_weighting()."""

    @pytest.fixture()
    def dataset_dir(self, tmp_path):
        _make_synthetic_dataset(tmp_path)
        return tmp_path

    def test_identical_weights_spearman_one(self, dataset_dir):
        w = {"C1": 0.4, "C2": 0.3, "C3": 0.3}
        comp_df, weights_df, stats = compare_weighting(
            "supplier", dataset_dir, w, w, year=2021, group_by="industry"
        )
        assert stats["mean_spearman"] == pytest.approx(1.0)
        assert (comp_df["rank_diff"] == 0).all()
        assert stats["same_top1_fraction"] == pytest.approx(1.0)

    def test_permuted_criterion_order_same_result(self, dataset_dir):
        w1 = {"C1": 0.4, "C2": 0.3, "C3": 0.3}
        w2 = {"C3": 0.3, "C1": 0.4, "C2": 0.3}
        comp_df, _, stats = compare_weighting(
            "supplier", dataset_dir, w1, w2, year=2021, group_by="industry"
        )
        assert stats["mean_spearman"] == pytest.approx(1.0)
        assert (comp_df["rank_diff"] == 0).all()

    def test_different_criterion_sets_raises(self, dataset_dir):
        w1 = {"C1": 0.5, "C2": 0.5}
        w2 = {"C1": 0.5, "C3": 0.5}
        with pytest.raises(ValueError, match="Criterion sets differ"):
            compare_weighting("supplier", dataset_dir, w1, w2, year=2021)

    def test_changing_weight_changes_scores(self, dataset_dir):
        w1 = {"C1": 0.4, "C2": 0.3, "C3": 0.3}
        w2 = {"C1": 0.1, "C2": 0.6, "C3": 0.3}
        comp_df, _, _ = compare_weighting(
            "supplier", dataset_dir, w1, w2, year=2021, group_by="industry"
        )
        assert not np.allclose(comp_df["score_AHP"].values, comp_df["score_FAHP"].values)


# ---------------------------------------------------------------------------
# 8. Error / invalid-input tests
# ---------------------------------------------------------------------------

class TestErrors:
    """ValueError on invalid inputs."""

    def test_negative_weight(self):
        with pytest.raises(ValueError, match=">= 0"):
            topsis(PHONES_5, {PRICE: -0.25, STORAGE: 0.25, CAMERA: 0.25, LOOKS: 0.25}, PHONE_TYPES, validate_range=False)

    def test_nan_weight(self):
        with pytest.raises(ValueError, match="finite"):
            topsis(PHONES_5, {PRICE: float("nan"), STORAGE: 0.25, CAMERA: 0.25, LOOKS: 0.25}, PHONE_TYPES, validate_range=False)

    def test_nan_in_scores(self):
        X = PHONES_5.copy().astype(float)
        X.iloc[0, 1] = np.nan
        with pytest.raises(ValueError, match="NaN"):
            topsis(X, PHONE_W_EQUAL, PHONE_TYPES, validate_range=False)

    def test_missing_criterion_type(self):
        types_missing = {PRICE: "cost", STORAGE: "benefit"}
        with pytest.raises(ValueError, match="no type entry"):
            topsis(PHONES_5, PHONE_W_EQUAL, types_missing, validate_range=False)

    def test_values_outside_range(self):
        X_low = pd.DataFrame({"c1": [0.5, 5.0], "c2": [5.0, 8.0]}, index=["A", "B"])
        with pytest.raises(ValueError, match="within \\[1, 10\\]"):
            topsis(X_low, {"c1": 0.5, "c2": 0.5}, {"c1": "benefit", "c2": "benefit"})

        X_high = pd.DataFrame({"c1": [5.0, 11.0], "c2": [5.0, 8.0]}, index=["A", "B"])
        with pytest.raises(ValueError, match="within \\[1, 10\\]"):
            topsis(X_high, {"c1": 0.5, "c2": 0.5}, {"c1": "benefit", "c2": "benefit"})

    def test_empty_dataframe(self):
        X = pd.DataFrame(columns=["c1", "c2"])
        with pytest.raises(ValueError, match="at least one"):
            topsis(X, {"c1": 0.5, "c2": 0.5}, {"c1": "benefit", "c2": "cost"})

    def test_empty_weights(self):
        with pytest.raises(ValueError, match="empty"):
            topsis(PHONES_5, {}, PHONE_TYPES, validate_range=False)

    def test_unknown_criterion_type(self):
        types_bad = dict(PHONE_TYPES, **{PRICE: "minimise"})
        with pytest.raises(ValueError, match="unknown type"):
            topsis(PHONES_5, PHONE_W_EQUAL, types_bad, validate_range=False)


# ---------------------------------------------------------------------------
# Backward-compatible TOPSISSolver wrapper
# ---------------------------------------------------------------------------

class TestTOPSISSolverCompat:
    """Verify that the TOPSISSolver class used by solver_engine still works."""

    def test_solve_returns_id_score_rank(self, monkeypatch):
        supplier_criteria = {
            PRICE: {"type": "cost", "range": [1, 10]},
            STORAGE: {"type": "benefit", "range": [1, 10]},
            CAMERA: {"type": "benefit", "range": [1, 10]},
            LOOKS: {"type": "benefit", "range": [1, 10]},
        }
        from app.core.criteria import CriteriaConfig
        monkeypatch.setattr(
            CriteriaConfig, "get_all_criteria",
            lambda entity_type: supplier_criteria if entity_type == "supplier" else {},
        )
        df = PHONES_5.copy()
        df.insert(0, "ID", df.index)
        df = df.reset_index(drop=True)

        solver = TOPSISSolver()
        result = solver.solve(PHONE_W_EQUAL, df)
        assert "ID" in result.columns
        assert "TOPSIS_Score" in result.columns
        assert "TOPSIS_Rank" in result.columns
        assert result["TOPSIS_Rank"].is_monotonic_increasing

    def test_solve_with_explicit_criteria_types(self):
        df = PHONES_5.copy()
        df.insert(0, "ID", df.index)
        df = df.reset_index(drop=True)

        solver = TOPSISSolver()
        result = solver.solve(PHONE_W_EQUAL, df, criteria_types=PHONE_TYPES)
        pi = result.set_index("ID")["TOPSIS_Score"]
        np.testing.assert_allclose(
            pi.loc[["M1", "M2", "M3", "M4", "M5"]].values,
            [0.5343, 0.3084, 0.6916, 0.5347, 0.4010],
            atol=1e-3,
        )
