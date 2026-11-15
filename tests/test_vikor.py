"""Unit tests for app/core/vikor.py (VIKOR method).

Run against the shipped implementation:
    python -m pytest tests/test_vikor.py -v

Run against an alternative implementation (e.g. a proposed fix):
    $env:VIKOR_IMPL_PATH="C:/path/to/vikor_fixed.py"; python -m pytest tests/test_vikor.py -v
"""

from __future__ import annotations

import importlib
import importlib.util
import os

import numpy as np
import pandas as pd
import pytest

# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

PRICE, STORAGE, CAMERA, LOOKS = "Price", "Storage", "Camera", "Looks"
PHONE_TYPES = {PRICE: "cost", STORAGE: "benefit", CAMERA: "benefit", LOOKS: "benefit"}
PHONE_W = {PRICE: 0.35, STORAGE: 0.30, CAMERA: 0.20, LOOKS: 0.15}

# Raw matrix from the VIKOR reference material (Mobile 1..5)
PHONES_5 = pd.DataFrame(
    {
        "ID": ["M1", "M2", "M3", "M4", "M5"],
        PRICE: [250, 200, 300, 275, 225],
        STORAGE: [16, 16, 32, 32, 16],
        CAMERA: [12, 8, 16, 8, 16],
        LOOKS: [5, 3, 4, 4, 2],
    }
)
PHONES_3 = PHONES_5.iloc[:3].reset_index(drop=True)


def _load_module():
    path = os.environ.get("VIKOR_IMPL_PATH")
    if path:
        spec = importlib.util.spec_from_file_location("vikor_under_test", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    return importlib.import_module("app.core.vikor")


@pytest.fixture()
def mod():
    return _load_module()


@pytest.fixture()
def solve(mod, monkeypatch):
    """solve(df, weights, types, v) -> result DataFrame (criteria config mocked)."""

    def _solve(df, weights, types=None, v=0.5):
        types = types if types is not None else {}
        supplier = {k: {"type": t, "range": [1, 10]} for k, t in types.items()}
        monkeypatch.setattr(
            mod.CriteriaConfig,
            "get_all_criteria",
            lambda entity_type: supplier if entity_type == "supplier" else {},
        )
        return mod.VIKORSolver().solve(weights, df, v=v)

    return _solve


def q_of(result: pd.DataFrame) -> pd.Series:
    """Recover Q (lower = better) from the exported score (score = 1 - Q)."""
    return (1.0 - result.set_index("ID")["VIKOR_Score"]).sort_index()


def reference_vikor(X, w, is_benefit, v=0.5):
    """Independent textbook VIKOR. Returns S, R, Q (arrays)."""
    X = np.asarray(X, float)
    w = np.asarray(w, float)
    w = w / w.sum()
    best = np.where(is_benefit, X.max(0), X.min(0))
    worst = np.where(is_benefit, X.min(0), X.max(0))
    rng = best - worst
    d = np.zeros_like(X)
    nz = rng != 0
    d[:, nz] = w[nz] * (best[nz] - X[:, nz]) / rng[nz]
    S, R = d.sum(1), d.max(1)

    def scale(a):
        return np.zeros_like(a) if a.max() == a.min() else (a - a.min()) / (a.max() - a.min())

    return S, R, v * scale(S) + (1 - v) * scale(R)


def reference_group(ids, S, R, Q, tol=1e-12):
    m = len(Q)
    order = np.argsort(Q, kind="stable")
    if m == 1:
        return {"c1": True, "c2": True, "group": [ids[order[0]]]}
    dq = 1.0 / (m - 1)
    a1, a2 = order[0], order[1]
    c1 = Q[a2] - Q[a1] >= dq - tol
    c2 = (abs(S[a1] - S.min()) <= tol) or (abs(R[a1] - R.min()) <= tol)
    if c1 and c2:
        grp = [a1]
    elif c1 and not c2:
        grp = [a1, a2]
    else:
        grp = [i for i in order if Q[i] - Q[a1] < dq - tol]
    return {"c1": bool(c1), "c2": bool(c2), "group": [ids[i] for i in grp]}


# --------------------------------------------------------------------------- #
# 1. Known worked examples (hand-verified)
# --------------------------------------------------------------------------- #


def test_reference_matches_handcalc_part_b():
    """Sanity: the test oracle reproduces the hand-computed S, R of Part B."""
    X = PHONES_5[[PRICE, STORAGE, CAMERA, LOOKS]].to_numpy()
    S, R, Q = reference_vikor(X, list(PHONE_W.values()), [False, True, True, True])
    np.testing.assert_allclose(S, [0.5750, 0.6000, 0.4000, 0.5125, 0.5375], atol=1e-4)
    np.testing.assert_allclose(R, [0.3000, 0.3000, 0.3500, 0.2625, 0.3000], atol=1e-4)
    np.testing.assert_allclose(Q, [0.6518, 0.7143, 0.5000, 0.2813, 0.5580], atol=1e-4)


def test_three_alternative_example_q_values(solve):
    q = q_of(solve(PHONES_3, PHONE_W, PHONE_TYPES))
    assert q["M1"] == pytest.approx(0.3333, abs=1e-4)
    assert q["M2"] == pytest.approx(0.5000, abs=1e-4)
    assert q["M3"] == pytest.approx(0.5000, abs=1e-4)


def test_three_alternative_example_ranks_with_tie(solve):
    r = solve(PHONES_3, PHONE_W, PHONE_TYPES).set_index("ID")["VIKOR_Rank"]
    assert r["M1"] == 1
    assert r["M2"] == 2 and r["M3"] == 2  # exact tie must remain a tie


def test_five_alternative_example_q_values(solve):
    q = q_of(solve(PHONES_5, PHONE_W, PHONE_TYPES))
    expected = {"M1": 0.6518, "M2": 0.7143, "M3": 0.5000, "M4": 0.2813, "M5": 0.5580}
    for k, val in expected.items():
        assert q[k] == pytest.approx(val, abs=1e-4), k


def test_five_alternative_example_ranking(solve):
    res = solve(PHONES_5, PHONE_W, PHONE_TYPES)
    assert list(res["ID"]) == ["M4", "M3", "M5", "M1", "M2"]
    assert list(res["VIKOR_Rank"]) == [1, 2, 3, 4, 5]


# --------------------------------------------------------------------------- #
# 2. Parameter v, weights, directions
# --------------------------------------------------------------------------- #


def test_v_one_ranks_by_group_utility_only(solve):
    q = q_of(solve(PHONES_5, PHONE_W, PHONE_TYPES, v=1.0))
    S = np.array([0.5750, 0.6000, 0.4000, 0.5125, 0.5375])
    np.testing.assert_allclose(q.to_numpy(), (S - S.min()) / (S.max() - S.min()), atol=1e-4)


def test_v_zero_ranks_by_regret_only(solve):
    q = q_of(solve(PHONES_5, PHONE_W, PHONE_TYPES, v=0.0))
    R = np.array([0.3000, 0.3000, 0.3500, 0.2625, 0.3000])
    np.testing.assert_allclose(q.to_numpy(), (R - R.min()) / (R.max() - R.min()), atol=1e-4)


@pytest.mark.parametrize("bad_v", [-0.01, 1.01, float("nan"), 5])
def test_invalid_v_rejected(solve, bad_v):
    with pytest.raises(ValueError):
        solve(PHONES_5, PHONE_W, PHONE_TYPES, v=bad_v)


@pytest.mark.parametrize("v", [0.0, 1.0])
def test_v_boundaries_accepted(solve, v):
    assert len(solve(PHONES_5, PHONE_W, PHONE_TYPES, v=v)) == 5


def test_unnormalised_weights_give_same_result(solve):
    a = q_of(solve(PHONES_5, PHONE_W, PHONE_TYPES))
    b = q_of(solve(PHONES_5, {k: w * 100 for k, w in PHONE_W.items()}, PHONE_TYPES))
    pd.testing.assert_series_equal(a, b, atol=1e-9)


def test_weight_for_missing_column_does_not_change_q(solve):
    """Q is scale invariant, so a stray weight must not alter the ranking."""
    w = dict(PHONE_W, Ghost=0.5)
    a = q_of(solve(PHONES_5, PHONE_W, PHONE_TYPES))
    b = q_of(solve(PHONES_5, w, PHONE_TYPES))
    pd.testing.assert_series_equal(a, b, atol=1e-9)


def test_stray_weight_is_reported(solve):
    """A weight naming a non-existent column should be reported, not silently ignored."""
    with pytest.warns(UserWarning):
        solve(PHONES_5, dict(PHONE_W, Ghost=0.5), PHONE_TYPES)


def test_mixed_direction_equivalence(solve):
    """Cost column == benefit column with negated values."""
    flipped = PHONES_5.copy()
    flipped[PRICE] = -flipped[PRICE]
    types = dict(PHONE_TYPES, **{PRICE: "benefit"})
    a = q_of(solve(PHONES_5, PHONE_W, PHONE_TYPES))
    b = q_of(solve(flipped, PHONE_W, types))
    pd.testing.assert_series_equal(a, b, atol=1e-9)


def test_cost_direction_matters(solve):
    a = q_of(solve(PHONES_5, PHONE_W, PHONE_TYPES))
    b = q_of(solve(PHONES_5, PHONE_W, dict(PHONE_TYPES, **{PRICE: "benefit"})))
    assert not np.allclose(a.to_numpy(), b.to_numpy())


def test_capitalised_type_is_not_silently_treated_as_cost(solve):
    """'Benefit' (capital B) must behave like 'benefit'."""
    a = q_of(solve(PHONES_5, PHONE_W, PHONE_TYPES))
    b = q_of(solve(PHONES_5, PHONE_W, {k: t.capitalize() for k, t in PHONE_TYPES.items()}))
    pd.testing.assert_series_equal(a, b, atol=1e-9)


# --------------------------------------------------------------------------- #
# 3. Edge cases
# --------------------------------------------------------------------------- #


def test_single_alternative(solve):
    df = PHONES_5.iloc[[0]]
    res = solve(df, PHONE_W, PHONE_TYPES)
    assert len(res) == 1
    assert res["VIKOR_Rank"].iloc[0] == 1
    assert np.isfinite(res["VIKOR_Score"].iloc[0])


def test_identical_alternatives_all_tied(solve):
    df = pd.DataFrame({"ID": list("ABC"), PRICE: [5, 5, 5], STORAGE: [8, 8, 8]})
    res = solve(df, {PRICE: 0.5, STORAGE: 0.5}, {PRICE: "cost", STORAGE: "benefit"})
    assert set(res["VIKOR_Rank"]) == {1}
    assert np.all(np.isfinite(res["VIKOR_Score"]))


def test_constant_criterion_column_is_neutral(solve):
    """A column on which all alternatives tie contributes nothing."""
    with_const = PHONES_5.copy()
    with_const["Const"] = 7.0
    w = dict(PHONE_W, Const=0.25)
    t = dict(PHONE_TYPES, Const="benefit")
    a = q_of(solve(PHONES_5, PHONE_W, PHONE_TYPES))
    b = q_of(solve(with_const, w, t))
    # Adding a neutral column rescales S,R by the same factor -> Q unchanged
    pd.testing.assert_series_equal(a, b, atol=1e-9)


def test_zero_S_range_nonzero_R_range(solve):
    df = pd.DataFrame({"ID": list("ABC"), "c1": [10, 0, 5], "c2": [0, 10, 5]})
    q = q_of(solve(df, {"c1": 0.5, "c2": 0.5}, {"c1": "benefit", "c2": "benefit"}))
    # S = .5,.5,.5 ; R = .5,.5,.25 -> Q = (1-v)*(R-R*)/(R- - R*)
    assert q["C"] == pytest.approx(0.0, abs=1e-6)
    assert q["A"] == pytest.approx(0.5, abs=1e-6)
    assert q["B"] == pytest.approx(0.5, abs=1e-6)


def test_zero_R_range_nonzero_S_range(solve):
    df = pd.DataFrame({"ID": list("ABC"), "c1": [10, 0, 0], "c2": [0, 10, 0]})
    q = q_of(solve(df, {"c1": 0.5, "c2": 0.5}, {"c1": "benefit", "c2": "benefit"}))
    # S = .5,.5,1 ; R = .5,.5,.5 -> Q = v*(S-S*)/(S- - S*)
    assert q["A"] == pytest.approx(0.0, abs=1e-6)
    assert q["B"] == pytest.approx(0.0, abs=1e-6)
    assert q["C"] == pytest.approx(0.5, abs=1e-6)


def test_two_alternatives_extreme(solve):
    df = pd.DataFrame({"ID": ["A", "B"], "c": [1, 9]})
    res = solve(df, {"c": 1.0}, {"c": "benefit"}).set_index("ID")
    assert res.loc["B", "VIKOR_Rank"] == 1 and res.loc["A", "VIKOR_Rank"] == 2
    assert res.loc["B", "VIKOR_Score"] == pytest.approx(1.0)
    assert res.loc["A", "VIKOR_Score"] == pytest.approx(0.0)


def test_scores_within_unit_interval(solve):
    res = solve(PHONES_5, PHONE_W, PHONE_TYPES)
    assert res["VIKOR_Score"].between(-1e-12, 1 + 1e-12).all()


def test_output_columns_and_sorted_by_rank(solve):
    res = solve(PHONES_5, PHONE_W, PHONE_TYPES)
    assert {"ID", "VIKOR_Score", "VIKOR_Rank"} <= set(res.columns)
    assert res["VIKOR_Rank"].is_monotonic_increasing


def test_non_default_index_preserved(solve):
    df = PHONES_5.copy()
    df.index = [40, 30, 20, 10, 0]
    res = solve(df, PHONE_W, PHONE_TYPES)
    assert set(res.index) == {40, 30, 20, 10, 0}
    assert res.loc[10, "ID"] == "M4"


def test_input_dataframe_not_mutated(solve):
    before = PHONES_5.copy(deep=True)
    solve(PHONES_5, PHONE_W, PHONE_TYPES)
    pd.testing.assert_frame_equal(before, PHONES_5)


def test_row_order_invariance(solve):
    a = q_of(solve(PHONES_5, PHONE_W, PHONE_TYPES))
    b = q_of(solve(PHONES_5.sample(frac=1, random_state=3), PHONE_W, PHONE_TYPES))
    pd.testing.assert_series_equal(a, b, atol=1e-9)


# --------------------------------------------------------------------------- #
# 4. Invalid input
# --------------------------------------------------------------------------- #


def test_negative_weight_rejected(solve):
    with pytest.raises(ValueError):
        solve(PHONES_5, dict(PHONE_W, **{PRICE: -0.35}), PHONE_TYPES)


def test_zero_sum_weights_rejected_with_valueerror(solve):
    with pytest.raises(ValueError):
        solve(PHONES_5, {k: 0.0 for k in PHONE_W}, PHONE_TYPES)


def test_nan_weight_rejected(solve):
    with pytest.raises(ValueError):
        solve(PHONES_5, dict(PHONE_W, **{PRICE: float("nan")}), PHONE_TYPES)


def test_empty_weight_vector_rejected(solve):
    with pytest.raises(ValueError):
        solve(PHONES_5, {}, PHONE_TYPES)


def test_no_matching_criteria_rejected(solve):
    with pytest.raises(ValueError):
        solve(PHONES_5, {"Nope": 1.0}, PHONE_TYPES)


def test_nan_in_scores_rejected(solve):
    df = PHONES_5.copy()
    df.loc[2, STORAGE] = np.nan
    with pytest.raises(ValueError):
        solve(df, PHONE_W, PHONE_TYPES)


def test_empty_dataframe_rejected(solve):
    with pytest.raises(ValueError):
        solve(PHONES_5.iloc[0:0], PHONE_W, PHONE_TYPES)


def test_unknown_criterion_type_rejected(solve):
    with pytest.raises(ValueError):
        solve(PHONES_5, PHONE_W, dict(PHONE_TYPES, **{PRICE: "minimise"}))


def test_explicit_criteria_types_parameter_overrides_config(mod):
    """Passing criteria_types directly to VIKORSolver.solve() works without CriteriaConfig."""
    res = mod.VIKORSolver().solve(PHONE_W, PHONES_5, v=0.5, criteria_types=PHONE_TYPES)
    assert list(res["ID"]) == ["M4", "M3", "M5", "M1", "M2"]
    q = q_of(res)
    assert q["M4"] == pytest.approx(0.2813, abs=1e-4)


def test_unregistered_criterion_emits_warning_when_criteria_types_omitted(mod):
    """An unregistered criterion not in criteria_types or CriteriaConfig warns before defaulting."""
    df = pd.DataFrame({"ID": ["A", "B"], "Unregistered_Crit": [10.0, 20.0]})
    with pytest.warns(UserWarning, match="not found in criteria_types or CriteriaConfig"):
        mod.VIKORSolver().solve({"Unregistered_Crit": 1.0}, df, v=0.5)


# --------------------------------------------------------------------------- #
# 5. Randomised cross-check against the textbook oracle
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("seed", range(50))
def test_random_matrices_match_reference(solve, seed):
    rng = np.random.default_rng(seed)
    m, n = int(rng.integers(2, 9)), int(rng.integers(2, 6))
    X = rng.integers(1, 11, size=(m, n)).astype(float)
    w = rng.random(n) + 0.05
    benefit = rng.random(n) > 0.5
    v = float(rng.choice([0.0, 0.25, 0.5, 0.75, 1.0]))
    cols = [f"c{j}" for j in range(n)]
    df = pd.DataFrame(X, columns=cols)
    df.insert(0, "ID", [f"A{i}" for i in range(m)])
    types = {c: ("benefit" if b else "cost") for c, b in zip(cols, benefit)}
    _, _, Q = reference_vikor(X, w, benefit, v)
    got = q_of(solve(df, dict(zip(cols, w)), types, v))
    exp = pd.Series(Q, index=df["ID"]).sort_index()
    np.testing.assert_allclose(got.to_numpy(), exp.to_numpy(), atol=1e-8)


# --------------------------------------------------------------------------- #
# 6. Compromise-solution conditions (C1 acceptable advantage, C2 stability)
# --------------------------------------------------------------------------- #


def _compromise(mod, solve, df, weights, types, v=0.5):
    res = solve(df, weights, types, v)
    assert hasattr(mod.VIKORSolver, "compromise_solution"), (
        "VIKORSolver has no compromise_solution(): DQ / Condition 1 / Condition 2 "
        "/ compromise group are not implemented"
    )
    for col in ("VIKOR_S", "VIKOR_R", "VIKOR_Q"):
        assert col in res.columns, f"solve() does not expose {col}"
    return mod.VIKORSolver().compromise_solution(res)


def test_part_a_compromise_group(mod, solve):
    out = _compromise(mod, solve, PHONES_3, PHONE_W, PHONE_TYPES)
    assert out["dq"] == pytest.approx(0.5)
    assert out["condition_1"] is False
    assert out["condition_2"] is True
    assert set(out["group"]) == {"M1", "M2", "M3"}
    assert out["group"][0] == "M1"


def test_part_b_compromise_group(mod, solve):
    out = _compromise(mod, solve, PHONES_5, PHONE_W, PHONE_TYPES)
    assert out["dq"] == pytest.approx(0.25)
    assert out["condition_1"] is False  # 0.2187 < 0.25
    assert out["condition_2"] is True  # M4 is best in R
    assert out["group"] == ["M4", "M3"]


def test_unique_winner_when_both_conditions_hold(mod, solve):
    df = pd.DataFrame({"ID": ["A", "B", "C"], "c1": [10, 2, 1], "c2": [10, 3, 1]})
    out = _compromise(mod, solve, df, {"c1": 0.5, "c2": 0.5}, {"c1": "benefit", "c2": "benefit"})
    assert out["condition_1"] and out["condition_2"]
    assert out["group"] == ["A"]


def test_single_alternative_compromise(mod, solve):
    out = _compromise(mod, solve, PHONES_5.iloc[[0]], PHONE_W, PHONE_TYPES)
    assert out["group"] == ["M1"]


@pytest.mark.parametrize("seed", range(40))
def test_random_compromise_matches_reference(mod, solve, seed):
    rng = np.random.default_rng(1000 + seed)
    m, n = int(rng.integers(2, 8)), int(rng.integers(2, 5))
    X = rng.integers(1, 11, size=(m, n)).astype(float)
    w = rng.random(n) + 0.05
    benefit = rng.random(n) > 0.5
    v = float(rng.choice([0.0, 0.3, 0.5, 0.7, 1.0]))
    cols = [f"c{j}" for j in range(n)]
    df = pd.DataFrame(X, columns=cols)
    df.insert(0, "ID", [f"A{i}" for i in range(m)])
    types = {c: ("benefit" if b else "cost") for c, b in zip(cols, benefit)}
    S, R, Q = reference_vikor(X, w, benefit, v)
    exp = reference_group(list(df["ID"]), S, R, Q)
    out = _compromise(mod, solve, df, dict(zip(cols, w)), types, v)
    assert out["condition_1"] == exp["c1"]
    assert out["condition_2"] == exp["c2"]
    assert out["group"] == exp["group"]


# --------------------------------------------------------------------------- #
# 7. Pure vikor(), Multi-Year Contexts & AHP vs Fuzzy AHP Comparison
# --------------------------------------------------------------------------- #


def _build_synthetic_multiyear_data():
    """Construct a small deterministic multi-year ratings, qualification, and entities dataset."""
    entities = pd.DataFrame(
        [
            {"entity_id": "SUP-01", "industry": "FMCG"},
            {"entity_id": "SUP-02", "industry": "FMCG"},
            {"entity_id": "SUP-03", "industry": "FMCG"},
            {"entity_id": "SUP-04", "industry": "FMCG"},
            {"entity_id": "SUP-05", "industry": "Tech"},
            {"entity_id": "SUP-06", "industry": "Tech"},
            {"entity_id": "SUP-07", "industry": "Tech"},
            {"entity_id": "SUP-08", "industry": "SoloInd"},  # single-entity industry -> skipped
        ]
    )
    criteria_df = pd.DataFrame(
        [
            {"entity_type": "supplier", "criterion": "Quality", "direction": "benefit"},
            {"entity_type": "supplier", "criterion": "Delivery", "direction": "benefit"},
            {"entity_type": "supplier", "criterion": "Cost", "direction": "cost"},
        ]
    )
    # Scores across 2020, 2021, 2022 (SUP-04 missing in 2020; SUP-03 disqualified in 2021)
    raw_records = [
        # 2020
        ("SUP-01", 2020, 8.5, 7.5, 3.0, True),
        ("SUP-02", 2020, 6.5, 8.0, 5.0, True),
        ("SUP-03", 2020, 7.0, 6.0, 4.0, True),
        ("SUP-05", 2020, 9.0, 8.0, 3.5, True),
        ("SUP-06", 2020, 5.5, 6.5, 7.0, True),
        ("SUP-07", 2020, 7.5, 7.0, 5.5, True),
        ("SUP-08", 2020, 8.0, 8.0, 4.0, True),
        # 2021
        ("SUP-01", 2021, 9.0, 8.0, 2.5, True),
        ("SUP-02", 2021, 6.0, 8.5, 5.5, True),
        ("SUP-03", 2021, 9.5, 9.5, 1.5, False),  # disqualified in 2021
        ("SUP-04", 2021, 7.0, 7.0, 4.5, True),
        ("SUP-05", 2021, 8.5, 8.5, 3.0, True),
        ("SUP-06", 2021, 6.0, 6.0, 6.5, True),
        ("SUP-07", 2021, 7.0, 7.5, 5.0, True),
        ("SUP-08", 2021, 8.0, 8.0, 4.0, True),
        # 2022
        ("SUP-01", 2022, 8.0, 8.5, 3.5, True),
        ("SUP-02", 2022, 7.0, 7.5, 4.5, True),
        ("SUP-03", 2022, 6.5, 6.5, 6.0, True),
        ("SUP-04", 2022, 7.5, 8.0, 4.0, True),
        ("SUP-05", 2022, 9.2, 8.8, 2.8, True),
        ("SUP-06", 2022, 5.8, 6.2, 7.2, True),
        ("SUP-07", 2022, 7.8, 7.2, 4.8, True),
    ]
    rating_rows = []
    qual_rows = []
    for eid, yr, q_val, d_val, c_val, is_qual in raw_records:
        qual_rows.append({"entity_id": eid, "year": yr, "is_qualified": is_qual})
        for crit, val in (("Quality", q_val), ("Delivery", d_val), ("Cost", c_val)):
            rating_rows.append(
                {"entity_id": eid, "year": yr, "criterion": crit, "raw_value": val}
            )
    return pd.DataFrame(rating_rows), pd.DataFrame(qual_rows), entities, criteria_df


def test_pure_vikor_missing_criterion_type_raises(mod):
    df = pd.DataFrame({"UnknownCrit": [5.0, 8.0]}, index=["A1", "A2"])
    with pytest.raises(ValueError, match="no type"):
        mod.vikor(df, {"UnknownCrit": 1.0}, criterion_types={})


@pytest.mark.parametrize("bad_val", [0.5, -2.0, 10.5, 25.0])
def test_pure_vikor_out_of_range_scores_rejected(mod, bad_val):
    df = pd.DataFrame({"c1": [5.0, bad_val], "c2": [4.0, 7.0]}, index=["A1", "A2"])
    with pytest.raises(ValueError, match="within \\[1.0, 10.0\\]"):
        mod.vikor(df, {"c1": 0.5, "c2": 0.5}, {"c1": "benefit", "c2": "cost"})


def test_pure_vikor_constant_column_reported_and_neutral(mod):
    df = pd.DataFrame(
        {"c1": [2.0, 6.0, 9.0], "c2": [8.0, 4.0, 2.0], "const_col": [5.0, 5.0, 5.0]},
        index=["A1", "A2", "A3"],
    )
    res, det = mod.vikor(
        df,
        {"c1": 0.4, "c2": 0.4, "const_col": 0.2},
        {"c1": "benefit", "c2": "cost", "const_col": "benefit"},
        return_details=True,
    )
    assert det["constant_columns"] == ["const_col"]
    assert np.allclose(det["d_matrix"]["const_col"].to_numpy(), 0.0)


def test_pure_vikor_all_identical_sets_half_with_context_warning(mod):
    df = pd.DataFrame({"c1": [6.0, 6.0, 6.0], "c2": [4.0, 4.0, 4.0]}, index=["A1", "A2", "A3"])
    with pytest.warns(UserWarning, match="ctx_test_ident"):
        res = mod.vikor(
            df,
            {"c1": 0.5, "c2": 0.5},
            {"c1": "benefit", "c2": "cost"},
            context_name="ctx_test_ident",
        )
    assert np.allclose(res["VIKOR_Score"].to_numpy(), 0.5)
    assert set(res["VIKOR_Rank"]) == {1}


def test_multiyear_isolation_and_qualification_and_skip(mod):
    ratings, qual, entities, criteria_df = _build_synthetic_multiyear_data()
    w = {"Quality": 0.4, "Delivery": 0.3, "Cost": 0.3}

    res_2021, info_2021 = mod.run_vikor_contexts(
        ratings,
        w,
        qualification_df=qual,
        entities_df=entities,
        criteria_df=criteria_df,
        mode="year",
        year=2021,
        group_by="industry",
        return_details=True,
        verbose=False,
    )
    # SUP-03 was disqualified in 2021 FMCG -> excluded
    assert "SUP-03" not in set(res_2021["entity_id"])
    assert info_2021["excluded_unqualified"]["2021_FMCG"] == 1
    # SoloInd has only 1 entity (SUP-08) -> skipped before VIKOR
    skipped_names = [s["context"] for s in info_2021["skipped_contexts"]]
    assert "2021_SoloInd" in skipped_names

    # Year isolation: mutating 2022 ratings must not change 2021 results
    ratings_mut = ratings.copy()
    ratings_mut.loc[ratings_mut["year"] == 2022, "raw_value"] = 9.9
    res_2021_after = mod.run_vikor_contexts(
        ratings_mut,
        w,
        qualification_df=qual,
        entities_df=entities,
        criteria_df=criteria_df,
        mode="year",
        year=2021,
        group_by="industry",
        verbose=False,
    )
    pd.testing.assert_frame_equal(res_2021, res_2021_after)


def test_window_mode_equals_manual_mean_and_reports_drops(mod):
    ratings, qual, entities, criteria_df = _build_synthetic_multiyear_data()
    w = {"Quality": 0.5, "Delivery": 0.3, "Cost": 0.2}

    # Window [2020, 2022], group_by="industry":
    # In FMCG: SUP-01 and SUP-02 are qualified and present in all 3 years (2020, 2021, 2022).
    # SUP-03 fails 2021 qualification; SUP-04 is missing 2020 -> dropped for missing years.
    res_win, info_win = mod.run_vikor_contexts(
        ratings,
        w,
        qualification_df=qual,
        entities_df=entities,
        criteria_df=criteria_df,
        mode="window",
        window=(2020, 2022),
        group_by="industry",
        return_details=True,
        verbose=False,
    )
    assert set(res_win["year"].unique()) == {2022}
    fmcg_stats = info_win["window_stats"]["2022_FMCG"]
    assert fmcg_stats["before_window"] == 4  # SUP-01..SUP-04 qualified in 2022
    assert fmcg_stats["dropped_missing_years"] == 2  # SUP-03 missing 2021, SUP-04 missing 2020
    assert fmcg_stats["remaining"] == 2  # SUP-01, SUP-02

    # Manual mean on Tech (SUP-05, SUP-06, SUP-07 all complete across 2020..2022)
    tech_sub = ratings[
        ratings["entity_id"].isin(["SUP-05", "SUP-06", "SUP-07"])
        & ratings["year"].isin([2020, 2021, 2022])
    ]
    manual_piv = tech_sub.groupby(["entity_id", "criterion"])["raw_value"].mean().unstack("criterion")
    manual_res = mod.vikor(
        manual_piv,
        w,
        {"Quality": "benefit", "Delivery": "benefit", "Cost": "cost"},
    )
    win_tech = res_win[res_win["context"] == "2022_Tech"].set_index("entity_id")
    np.testing.assert_allclose(
        win_tech.loc[manual_res["entity_id"], "VIKOR_Score"].to_numpy(),
        manual_res["VIKOR_Score"].to_numpy(),
        atol=1e-12,
    )


def test_group_by_industry_vs_none(mod):
    ratings, qual, entities, criteria_df = _build_synthetic_multiyear_data()
    w = {"Quality": 0.4, "Delivery": 0.3, "Cost": 0.3}

    res_ind = mod.run_vikor_contexts(
        ratings, w, qualification_df=qual, entities_df=entities, criteria_df=criteria_df,
        mode="year", year=2022, group_by="industry", verbose=False
    )
    res_all = mod.run_vikor_contexts(
        ratings, w, qualification_df=qual, entities_df=entities, criteria_df=criteria_df,
        mode="year", year=2022, group_by=None, verbose=False
    )
    assert set(res_ind["context"].unique()) == {"2022_FMCG", "2022_Tech"}
    assert set(res_all["context"].unique()) == {"2022"}
    assert len(res_all) == 7


def test_compare_weighting_properties(mod):
    ratings, qual, entities, criteria_df = _build_synthetic_multiyear_data()
    loader_args = {
        "ratings_df": ratings,
        "qualification_df": qual,
        "entities_df": entities,
        "criteria_df": criteria_df,
        "mode": "per_year",
        "group_by": "industry",
        "verbose": False,
    }
    w1 = {"Quality": 0.5, "Delivery": 0.3, "Cost": 0.2}
    w1_perm = {"Cost": 0.2, "Quality": 0.5, "Delivery": 0.3}

    # Identical / permuted weights -> Spearman = 1, Kendall = 1, rank_diff = 0, same top-1
    cmp_same = mod.compare_weighting(loader_args, w1, w1_perm)
    assert (cmp_same["rankings"]["rank_diff"] == 0).all()
    assert cmp_same["summary"]["mean_spearman_rho"] == pytest.approx(1.0)
    assert cmp_same["summary"]["mean_kendall_tau"] == pytest.approx(1.0)
    assert cmp_same["summary"]["same_top1_rate"] == pytest.approx(1.0)

    # Distinct weights -> matches independent runs
    w2 = {"Quality": 0.2, "Delivery": 0.2, "Cost": 0.6}
    cmp_diff = mod.compare_weighting(loader_args, w1, w2)
    assert not np.allclose(cmp_diff["rankings"]["score_AHP"], cmp_diff["rankings"]["score_FAHP"])

    # Differing criterion sets -> ValueError
    with pytest.raises(ValueError, match="same criterion set"):
        mod.compare_weighting(loader_args, w1, {"Quality": 0.5, "Delivery": 0.5})

