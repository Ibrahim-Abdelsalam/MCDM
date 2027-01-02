"""Part B: Functional tests for scoring, inputs, API routes, history, Gurobi failures, and E2E markets.

Covers:
  B1. Hand-recalculated TOPSIS, VIKOR, and Fuzzy TOPSIS scores vs scores.py, year weights,
      0.0001 floor, and per-company expert isolation.
  B2. Inputs: gate exclusion, terminated pairs (end_year <= T vs > T), seed determinism.
  B3. API endpoints (/api/gurobi-matching/* and /api/matching/*) valid/invalid/missing payloads.
  B4. History isolation (never touches app/data/matching_runs), notes, export, damaged files, 404/500.
  B5. Gurobi failures: missing package, missing/expired license, size-limit license, time limit.
  B6. End-to-end across all allowed industries and years verified by independent stability checker.
"""

from __future__ import annotations

import json
from pathlib import Path

import gurobipy as gp
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.core import data_generator as dg, gurobi_runtime
from app.core.exceptions import OptimizationSolverError
from app.core.gurobi_matching import history, inputs as gm_inputs, runner, solver
from app.core.gurobi_matching.solver import Market
from app.core.matching import METHODS, yearly_scores
from app.core.matching.scores import MIN_COMPANIES, MIN_SATISFACTION
from backend.main import app
from tests.test_matching_math import independent_check

client = TestClient(app)
GM_URL = "/api/gurobi-matching"
REAL_HISTORY_DIR = Path(__file__).resolve().parent.parent / "app" / "data" / "matching_runs"


@pytest.fixture(autouse=True)
def isolated_history(tmp_path, monkeypatch):
    """Ensure no test ever creates or writes to app/data/matching_runs."""
    existed_before = REAL_HISTORY_DIR.exists()
    monkeypatch.setattr(history, "HISTORY_DIR", tmp_path / "runs")
    yield tmp_path / "runs"
    if not existed_before:
        assert not REAL_HISTORY_DIR.exists(), "Test unexpectedly created app/data/matching_runs!"


# ---------------------------------------------------------------------------
# Hand-written standalone MCDM reference calculators (no project solvers)
# ---------------------------------------------------------------------------


def _hand_topsis(table: pd.DataFrame, weights: dict[str, float], types: dict[str, str]) -> pd.Series:
    cols = list(table.columns)
    mat = table.to_numpy(dtype=float)
    w = np.array([weights[c] for c in cols], dtype=float)
    w = w / w.sum()
    denom = np.sqrt((mat**2).sum(axis=0))
    denom = np.where(denom == 0, 1.0, denom)
    weighted = (mat / denom) * w
    is_cost = np.array([types[c] == "cost" for c in cols])
    pis = np.where(is_cost, weighted.min(axis=0), weighted.max(axis=0))
    nis = np.where(is_cost, weighted.max(axis=0), weighted.min(axis=0))
    d_pos = np.sqrt(((weighted - pis) ** 2).sum(axis=1))
    d_neg = np.sqrt(((weighted - nis) ** 2).sum(axis=1))
    score = np.where((d_pos + d_neg) == 0, 0.0, d_neg / (d_pos + d_neg))
    return pd.Series(score, index=table.index)


def _hand_vikor(table: pd.DataFrame, weights: dict[str, float], types: dict[str, str], v: float = 0.5) -> pd.Series:
    cols = list(table.columns)
    mat = table.to_numpy(dtype=float)
    w = np.array([weights[c] for c in cols], dtype=float)
    w = w / w.sum()
    is_cost = np.array([types[c] == "cost" for c in cols])
    f_star = np.where(is_cost, mat.min(axis=0), mat.max(axis=0))
    f_minus = np.where(is_cost, mat.max(axis=0), mat.min(axis=0))
    span = np.where(is_cost, f_minus - f_star, f_star - f_minus)
    norm = np.zeros_like(mat)
    for j in range(len(cols)):
        if span[j] != 0:
            norm[:, j] = (mat[:, j] - f_star[j]) / span[j] if is_cost[j] else (f_star[j] - mat[:, j]) / span[j]
    w_norm = norm * w
    s_vals = w_norm.sum(axis=1)
    r_vals = w_norm.max(axis=1)
    s_star, s_minus = s_vals.min(), s_vals.max()
    r_star, r_minus = r_vals.min(), r_vals.max()
    s_term = (s_vals - s_star) / (s_minus - s_star) if s_minus > s_star else np.zeros_like(s_vals)
    r_term = (r_vals - r_star) / (r_minus - r_star) if r_minus > r_star else np.zeros_like(r_vals)
    q_vals = v * s_term + (1.0 - v) * r_term
    return pd.Series(1.0 - q_vals, index=table.index)


def _hand_fuzzy_topsis(
    ratings_df: pd.DataFrame,
    alternatives: list[str],
    criteria: list[str],
    weights: dict[str, float],
    types: dict[str, str],
) -> pd.Series:
    # Aggregate expert ratings: (min l, mean m, max u)
    agg = np.zeros((len(alternatives), len(criteria), 3), dtype=float)
    grouped = ratings_df.groupby(["entity_id", "criterion"])
    for i, alt in enumerate(alternatives):
        for j, crit in enumerate(criteria):
            g = grouped.get_group((alt, crit))
            agg[i, j, 0] = g["l"].min()
            agg[i, j, 1] = g["m"].mean()
            agg[i, j, 2] = g["u"].max()
    # Chen normalization
    norm = np.zeros_like(agg)
    for j, crit in enumerate(criteria):
        if types[crit] == "cost":
            c_min = agg[:, j, 0].min()
            norm[:, j, 0] = c_min / agg[:, j, 2]
            norm[:, j, 1] = c_min / agg[:, j, 1]
            norm[:, j, 2] = c_min / agg[:, j, 0]
        else:
            c_max = agg[:, j, 2].max()
            norm[:, j, :] = agg[:, j, :] / c_max
    w = np.array([weights[c] for c in criteria], dtype=float)
    w = w / w.sum()
    weighted = norm * w[None, :, None]
    # Chen (2000) / Manoj Mathew FPIS & FNIS: full TFN triplets in column j
    fpis = np.zeros((len(criteria), 3), dtype=float)
    fnis = np.zeros((len(criteria), 3), dtype=float)
    for j in range(len(criteria)):
        col = weighted[:, j, :]
        best_i = max(range(len(alternatives)), key=lambda i: (col[i, 2], col[i, 1], col[i, 0]))
        worst_i = min(range(len(alternatives)), key=lambda i: (col[i, 0], col[i, 1], col[i, 2]))
        fpis[j] = col[best_i]
        fnis[j] = col[worst_i]
    d_pos = np.zeros(len(alternatives))
    d_neg = np.zeros(len(alternatives))
    for i in range(len(alternatives)):
        for j in range(len(criteria)):
            d_pos[i] += np.sqrt(np.mean((weighted[i, j, :] - fpis[j]) ** 2))
            d_neg[i] += np.sqrt(np.mean((weighted[i, j, :] - fnis[j]) ** 2))
    cc = np.where((d_pos + d_neg) == 0, 0.0, d_neg / (d_pos + d_neg))
    return pd.Series(cc, index=alternatives)


# ---------------------------------------------------------------------------
# B1. Hand-recalculated scores vs scores.py
# ---------------------------------------------------------------------------


def test_b1_hand_recalculated_topsis_vikor_fuzzy_topsis(standard_sheets):
    year = 2023
    ys = yearly_scores(standard_sheets, year, "Automotive", n_years=1, weight_source="crisp_ahp")
    avg_w = standard_sheets["AHP_Weights_Avg"].set_index(["company_id", "year"])
    experts = standard_sheets["Experts"]
    f_ratings = standard_sheets["Fuzzy_TOPSIS_Ratings"]

    for side, judge_side, raw_sheet, judges, judged in (
        ("supplier", "buyer", "Supplier_Ratings", ys.buyers, ys.suppliers),
        ("buyer", "supplier", "Buyer_Ratings", ys.suppliers, ys.buyers),
    ):
        crit_rows = standard_sheets["Criteria"][standard_sheets["Criteria"]["entity_type"] == side]
        types = {r.criterion: r.direction.split()[0] for r in crit_rows.itertuples()}
        criteria = list(types)
        raw = standard_sheets[raw_sheet]
        table = raw[(raw["year"] == year) & raw["entity_id"].isin(judged)].pivot(
            index="entity_id", columns="criterion", values="raw_value"
        ).loc[list(judged), criteria]

        for j, judge in enumerate(judges):
            w_dict = avg_w.loc[(judge, year)].set_index("criterion")["avg_ahp_weight"].to_dict()
            exp_topsis = _hand_topsis(table, w_dict, types).to_numpy()
            exp_vikor = _hand_vikor(table, w_dict, types, v=0.5).to_numpy()
            panel = list(experts.loc[experts["company_id"] == judge, "expert_id"])
            panel_ratings = f_ratings[(f_ratings["year"] == year) & f_ratings["expert_id"].isin(panel)]
            exp_ftopsis = _hand_fuzzy_topsis(panel_ratings, list(judged), criteria, w_dict, types).to_numpy()

            got_t = ys.buyer_scores["TOPSIS"][0, j] if side == "supplier" else ys.supplier_scores["TOPSIS"][0, :, j]
            got_v = ys.buyer_scores["VIKOR"][0, j] if side == "supplier" else ys.supplier_scores["VIKOR"][0, :, j]
            got_f = ys.buyer_scores["FUZZY_TOPSIS"][0, j] if side == "supplier" else ys.supplier_scores["FUZZY_TOPSIS"][0, :, j]

            # 5e-4 tolerance because AHP_Weights_Avg stores rounded weights
            assert got_t == pytest.approx(exp_topsis, abs=5e-4)
            assert got_v == pytest.approx(exp_vikor, abs=5e-4)
            assert got_f == pytest.approx(exp_ftopsis, abs=5e-4)

    # Confirm VIKOR floor: raw VIKOR zeros are clipped to MIN_SATISFACTION (1e-4)
    u_v, v_v = ys.satisfaction("VIKOR", [1])
    raw_u_min = ys.buyer_scores["VIKOR"][0].min()
    raw_v_min = ys.supplier_scores["VIKOR"][0].min()
    assert u_v.min() == pytest.approx(max(MIN_SATISFACTION, raw_u_min), abs=1e-9)
    assert v_v.min() == pytest.approx(max(MIN_SATISFACTION, raw_v_min), abs=1e-9)
    assert u_v.min() > 0 and v_v.min() > 0


def test_b1_each_company_uses_only_its_own_expert_for_weights_and_ratings(standard_sheets):
    base = yearly_scores(standard_sheets, 2023, "Automotive", n_years=1, weight_source="crisp_ahp")
    target_buyer = base.buyers[0]
    exp_id = standard_sheets["Experts"].loc[standard_sheets["Experts"]["company_id"] == target_buyer, "expert_id"].iloc[0]

    # Mutate only that buyer's expert Fuzzy TOPSIS ratings in 2023
    mod_ratings = standard_sheets["Fuzzy_TOPSIS_Ratings"].copy()
    mask = (mod_ratings["expert_id"] == exp_id) & (mod_ratings["year"] == 2023)
    mod_ratings.loc[mask, ["l", "m", "u"]] = [1, 1, 3]
    changed = yearly_scores({**standard_sheets, "Fuzzy_TOPSIS_Ratings": mod_ratings}, 2023, "Automotive", n_years=1, weight_source="crisp_ahp")

    # Other buyers' Fuzzy TOPSIS rows must remain identical
    for j in range(1, len(base.buyers)):
        np.testing.assert_allclose(changed.buyer_scores["FUZZY_TOPSIS"][0, j], base.buyer_scores["FUZZY_TOPSIS"][0, j], atol=1e-12)
    # Suppliers' ratings must remain identical
    np.testing.assert_allclose(changed.supplier_scores["FUZZY_TOPSIS"], base.supplier_scores["FUZZY_TOPSIS"], atol=1e-12)


# ---------------------------------------------------------------------------
# B2. Inputs: gates, termination end_year boundary, and seed determinism
# ---------------------------------------------------------------------------


def test_b2_inputs_gates_termination_boundary_and_determinism(standard_sheets):
    # Determinism
    a = gm_inputs.build_inputs(standard_sheets, seed=42, year=2023, industry="Automotive")
    b = gm_inputs.build_inputs(standard_sheets, seed=42, year=2023, industry="Automotive")
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)

    # Different seed alters terminated pairs
    other_end = gm_inputs._terminated_pairs(99, standard_sheets["Buyers"], standard_sheets["Suppliers"])
    assert other_end != a["terminated_pairs"]

    # Company failing a gate in 2023 never appears in pairs
    qual = standard_sheets["Qualification"].copy()
    victim = "SUP-00001"
    qual.loc[(qual["entity_id"] == victim) & (qual["year"] == 2023), "is_qualified"] = False
    mod = gm_inputs.build_inputs({**standard_sheets, "Qualification": qual}, seed=42, year=2023, industry="Automotive")
    assert all(p["supplier_id"] != victim for p in mod["pairs"])
    assert any(s["entity_id"] == victim and not s["qualified"] for s in mod["suppliers"])

    # Termination boundary: end_year == year -> barred; end_year == year + 1 -> NOT barred
    ended = a["terminated_pairs"]
    assert ended, "Expected at least one terminated pair in Automotive"
    sample = ended[0]
    for check_year in (sample["end_year"] - 1, sample["end_year"], sample["end_year"] + 1):
        if check_year not in dg.YEARS:
            continue
        inp = gm_inputs.build_inputs(standard_sheets, seed=42, year=check_year, industry="Automotive")
        matches = [p for p in inp["pairs"] if p["buyer_id"] == sample["buyer_id"] and p["supplier_id"] == sample["supplier_id"]]
        if matches:
            assert matches[0]["terminated"] is (sample["end_year"] <= check_year)


# ---------------------------------------------------------------------------
# B3 & B4. API endpoints and history integrity
# ---------------------------------------------------------------------------


def test_b3_api_nan_omega_returns_422():
    # JSON NaN triggers RequestValidationError whose default JSON encoder crashes with ValueError (500)
    resp = client.post(f"{GM_URL}/solve", content='{"omega": NaN}', headers={"Content-Type": "application/json"})
    assert resp.status_code == 422


def test_b3_api_all_endpoints_valid_and_invalid():
    # Gurobi matching solve: valid default
    res = client.post(f"{GM_URL}/solve", json={})
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "solved"
    run_id = body["id"]

    # Invalid Pydantic types -> 422
    assert client.post(f"{GM_URL}/solve", json={"omega": "abc"}).status_code == 422

    # Invalid range values checked inside run -> 200 failed & saved in history
    for payload, exp_stage in [
        ({"omega": -0.1}, "settings"),
        ({"omega": 1.1}, "settings"),
        ({"q_b": 0}, "settings"),
        ({"q_s": -1}, "settings"),
        ({"year": 2017}, "input data"),
        ({"year": 2030}, "input data"),
        ({"industry": "Mars"}, "input data"),
    ]:
        r_fail = client.post(f"{GM_URL}/solve", json=payload)
        assert r_fail.status_code == 200
        assert r_fail.json()["status"] == "failed"
        assert r_fail.json()["error"]["stage"] == exp_stage

    # History get / note / export / errors
    assert client.get(f"{GM_URL}/history/{run_id}").status_code == 200
    assert client.get(f"{GM_URL}/history/20270101T000000Z-000000").status_code == 404
    assert client.get(f"{GM_URL}/history/bad-id").status_code == 404

    assert client.put(f"{GM_URL}/history/{run_id}/note", json={"note": "  defense check  "}).json()["note"] == "defense check"
    assert client.put(f"{GM_URL}/history/{run_id}/note", json={"note": "x" * 2001}).status_code == 422
    assert client.put(f"{GM_URL}/history/{run_id}/note", json={}).status_code == 422
    assert client.put(f"{GM_URL}/history/20270101T000000Z-000000/note", json={"note": "x"}).status_code == 404

    exp = client.get(f"{GM_URL}/history/export")
    assert exp.status_code == 200
    assert "application/x-ndjson" in exp.headers["content-type"]
    assert "matching_history.jsonl" in exp.headers["content-disposition"]
    exported_rows = [json.loads(line) for line in exp.text.splitlines()]
    assert len(exported_rows) == 8
    assert all("summary" not in row for row in exported_rows)

    # Partner rankings API endpoints
    assert client.get("/api/matching/industries").status_code == 200
    assert client.get("/api/matching/industries", params={"year": 2018}).status_code == 422
    assert client.get("/api/matching/industries", params={"seed": -5}).status_code == 422
    assert client.post("/api/matching/scores", json={"weight_source": "invalid"}).status_code == 422
    assert client.post("/api/matching/scores", json={"year_weights": [1, 2]}).status_code == 422
    assert client.post("/api/matching/scores", json={"year": 2018}).status_code == 422
    assert client.post("/api/matching/scores", json={"industry": "Unknown"}).status_code == 422


def test_b4_damaged_history_file_returns_500(isolated_history):
    bad_id = "20270102T120000Z-deadbe"
    isolated_history.mkdir(parents=True, exist_ok=True)
    (isolated_history / f"{bad_id}.json").write_text("{corrupt", encoding="utf-8")

    listing = client.get(f"{GM_URL}/history").json()
    assert f"{bad_id}.json" in listing["unreadable_files"]

    res = client.get(f"{GM_URL}/history/{bad_id}")
    assert res.status_code == 500
    assert "damaged" in res.json()["detail"].lower()


# ---------------------------------------------------------------------------
# B5. Gurobi failure modes (missing pkg, license, size-limit, time limit)
# ---------------------------------------------------------------------------


def test_b5_gurobi_missing_package(monkeypatch, standard_sheets):
    monkeypatch.setattr(gurobi_runtime, "gp", None)
    monkeypatch.setattr(runner, "gp", None)
    req = {"seed": 42, "tfn_delta": 1.0, "n_suppliers": 15, "n_buyers": 5, "market_industry": "Automotive", "year": 2023, "industry": "Automotive", "omega": 0.5, "q_b": 2, "q_s": 2}
    res = runner.run_matching(req, lambda: standard_sheets)
    assert res["status"] == "failed" and res["error"]["stage"] == "solver"
    assert "gurobipy is not installed" in res["error"]["message"].lower()


def test_b5_gurobi_missing_or_expired_license(monkeypatch, standard_sheets):
    def expired_env(**kwargs):
        raise OptimizationSolverError("Gurobi runtime/license error: License expired 2026-11-20.")
    monkeypatch.setattr(solver, "gurobi_env", expired_env)
    req = {"seed": 42, "tfn_delta": 1.0, "n_suppliers": 15, "n_buyers": 5, "market_industry": "Automotive", "year": 2023, "industry": "Automotive", "omega": 0.5, "q_b": 2, "q_s": 2}
    res = runner.run_matching(req, lambda: standard_sheets)
    assert res["status"] == "failed" and res["error"]["stage"] == "solver"
    assert "license expired" in res["error"]["message"].lower()


def test_b5_gurobi_size_limit_exceeded_message(monkeypatch, standard_sheets):
    def size_limited_env(**kwargs):
        err = gp.GurobiError(gp.GRB.Error.SIZE_LIMIT_EXCEEDED, "Model too large for size-limited license")
        raise OptimizationSolverError(f"Gurobi runtime/license error: {err}") from err
    monkeypatch.setattr(solver, "gurobi_env", size_limited_env)
    req = {"seed": 42, "tfn_delta": 1.0, "n_suppliers": 15, "n_buyers": 5, "market_industry": "Automotive", "year": 2023, "industry": "Automotive", "omega": 0.5, "q_b": 2, "q_s": 2}
    res = runner.run_matching(req, lambda: standard_sheets)
    assert res["status"] == "failed" and res["error"]["stage"] == "solver"
    assert "2,000 variables" in res["error"]["message"]


def test_b5_gurobi_time_limit_never_reported_as_optimal(monkeypatch, standard_sheets):
    orig_build = solver.build_model

    def fake_build(market, env):
        m, x = orig_build(market, env)
        # Force optimize() to report TIME_LIMIT without proving optimality
        def stop_at_limit():
            raise RuntimeError("Gurobi stopped without proving the optimum (status 9).")
        # Intercept via monkeypatching solver.solve call in runner to simulate GRB.TIME_LIMIT status cleanly
        return m, x

    # Test directly at solver.solve level by making Gurobi Model.Status return TIME_LIMIT
    class TimeLimitModel:
        def __init__(self, real):
            self._real = real
        def __enter__(self):
            self._real.__enter__()
            return self
        def __exit__(self, *a):
            return self._real.__exit__(*a)
        def __getattr__(self, name):
            if name == "Status":
                return gp.GRB.TIME_LIMIT
            return getattr(self._real, name)
        def optimize(self):
            self._real.optimize()

    monkeypatch.setattr(solver, "build_model", lambda market, env: (TimeLimitModel(orig_build(market, env)[0]), orig_build(market, env)[1]))
    req = {"seed": 42, "tfn_delta": 1.0, "n_suppliers": 15, "n_buyers": 5, "market_industry": "Automotive", "year": 2023, "industry": "Automotive", "omega": 0.5, "q_b": 2, "q_s": 2}
    res = runner.run_matching(req, lambda: standard_sheets)
    assert res["status"] == "failed"
    assert res["result"] is None
    assert "without proving the optimum" in res["error"]["message"]


# ---------------------------------------------------------------------------
# B6. End-to-end across all industries and years
# ---------------------------------------------------------------------------


def test_b6_end_to_end_default_and_all_industries(standard_sheets, platform_sheets):
    # Default 15/5 Automotive across all years 2018..2023
    for year in dg.YEARS:
        req = {"seed": 42, "tfn_delta": 1.0, "n_suppliers": 15, "n_buyers": 5, "market_industry": "Automotive", "year": year, "industry": "Automotive", "omega": 0.5, "q_b": 2, "q_s": 2}
        res = runner.run_matching(req, lambda: standard_sheets)
        assert res["status"] == "solved", f"Automotive {year} failed: {res['error']}"
        inp = res["inputs"]
        open_pairs = [p for p in inp["pairs"] if not p["terminated"]]
        buyers = sorted(c["entity_id"] for c in inp["buyers"] if c["qualified"])
        suppliers = sorted(c["entity_id"] for c in inp["suppliers"] if c["qualified"])
        mkt = Market(
            buyers, suppliers, dict.fromkeys(buyers, 2), dict.fromkeys(suppliers, 2),
            {(p["buyer_id"], p["supplier_id"]): p["u"] for p in open_pairs},
            {(p["buyer_id"], p["supplier_id"]): p["v"] for p in open_pairs},
            omega=0.5,
        )
        matched = [(p["buyer_id"], p["supplier_id"]) for p in res["result"]["pairs"]]
        assert independent_check(mkt, matched)["valid"], f"Automotive {year} failed independent check"

    # Larger multi-industry workbook (100/25 All industries) across every industry & year
    industries = sorted(set(platform_sheets["Buyers"].industry))
    solved_count = 0
    refused_count = 0
    for ind in industries:
        for year in dg.YEARS:
            req = {"seed": 42, "tfn_delta": 1.0, "n_suppliers": 100, "n_buyers": 25, "market_industry": dg.ALL_INDUSTRIES, "year": year, "industry": ind, "omega": 0.5, "q_b": 2, "q_s": 2}
            res = runner.run_matching(req, lambda: platform_sheets)
            if res["status"] == "solved":
                inp = res["inputs"]
                open_pairs = [p for p in inp["pairs"] if not p["terminated"]]
                buyers = sorted(c["entity_id"] for c in inp["buyers"] if c["qualified"])
                suppliers = sorted(c["entity_id"] for c in inp["suppliers"] if c["qualified"])
                mkt = Market(
                    buyers, suppliers, dict.fromkeys(buyers, 2), dict.fromkeys(suppliers, 2),
                    {(p["buyer_id"], p["supplier_id"]): p["u"] for p in open_pairs},
                    {(p["buyer_id"], p["supplier_id"]): p["v"] for p in open_pairs},
                    omega=0.5,
                )
                matched = [(p["buyer_id"], p["supplier_id"]) for p in res["result"]["pairs"]]
                assert independent_check(mkt, matched)["valid"], f"{ind} {year} failed independent check"
                solved_count += 1
            else:
                msg = res["error"]["message"]
                assert f"at least {MIN_COMPANIES}" in msg, f"Unexpected failure for {ind} {year}: {msg}"
                refused_count += 1

    assert solved_count > 0
    print(f"E2E multi-industry: {solved_count} solved, {refused_count} refused (too few qualified companies)")


def test_per_company_capacities_and_uniform_override(standard_sheets):
    base_req = {
        "seed": 42, "tfn_delta": 1.0, "n_suppliers": 15, "n_buyers": 5,
        "market_industry": "Automotive", "year": 2023, "industry": "Automotive", "omega": 0.5,
    }
    buyers = sorted(standard_sheets["Buyers"]["entity_id"])
    suppliers = sorted(standard_sheets["Suppliers"]["entity_id"])
    default_b_caps = dict.fromkeys(buyers, 2)
    default_s_caps = dict.fromkeys(suppliers, 2)

    # 1. Default (q_b=None, q_s=None) uses 2 for every buyer and supplier
    default_run = runner.run_matching({**base_req, "q_b": None, "q_s": None}, lambda: standard_sheets)
    assert default_run["status"] == "solved"
    assert default_run["inputs"]["effective_capacities"]["buyer"] == default_b_caps
    assert default_run["inputs"]["effective_capacities"]["supplier"] == default_s_caps
    assert default_run["metrics"]["matched_pairs"] == 10

    open_pairs = [p for p in default_run["inputs"]["pairs"] if not p["terminated"]]
    pair_u = {(p["buyer_id"], p["supplier_id"]): p["u"] for p in open_pairs}
    pair_v = {(p["buyer_id"], p["supplier_id"]): p["v"] for p in open_pairs}
    mkt = Market(buyers, suppliers, default_b_caps, default_s_caps, pair_u, pair_v, omega=0.5)
    assert independent_check(mkt, [(p["buyer_id"], p["supplier_id"]) for p in default_run["result"]["pairs"]])["valid"]

    # 2. Per-company dict override preserves untouched companies at 2 and keeps input_hash
    custom_run = runner.run_matching(
        {**base_req, "q_b": {"BUY-00001": 4, "BUY-00002": 1}, "q_s": {"SUP-00001": 1}},
        lambda: standard_sheets,
    )
    assert custom_run["status"] == "solved"
    assert custom_run["input_hash"] == default_run["input_hash"]
    exp_custom_b = {**default_b_caps, "BUY-00001": 4, "BUY-00002": 1}
    exp_custom_s = {**default_s_caps, "SUP-00001": 1}
    assert custom_run["inputs"]["effective_capacities"]["buyer"] == exp_custom_b
    assert custom_run["inputs"]["effective_capacities"]["supplier"] == exp_custom_s
    mkt_custom = Market(buyers, suppliers, exp_custom_b, exp_custom_s, pair_u, pair_v, omega=0.5)
    assert independent_check(mkt_custom, [(p["buyer_id"], p["supplier_id"]) for p in custom_run["result"]["pairs"]])["valid"]

    # 3. Uniform override overrides both sides and preserves input_hash
    uniform_run = runner.run_matching({**base_req, "q_b": 3, "q_s": 1}, lambda: standard_sheets)
    assert uniform_run["status"] == "solved"
    assert uniform_run["input_hash"] == default_run["input_hash"]
    assert uniform_run["inputs"]["effective_capacities"]["buyer"] == dict.fromkeys(buyers, 3)
    assert uniform_run["inputs"]["effective_capacities"]["supplier"] == dict.fromkeys(suppliers, 1)

    # 4. Invalid per-company value fails cleanly at stage "settings"
    bad_run = runner.run_matching({**base_req, "q_b": {"BUY-00001": 0}, "q_s": None}, lambda: standard_sheets)
    assert bad_run["status"] == "failed"
    assert bad_run["error"]["stage"] == "settings"
    assert "BUY-00001" in bad_run["error"]["message"]

    # 5. Fallback when Matching_Capacities sheet is absent defaults to 2
    sheets_without_mc = {k: v for k, v in standard_sheets.items() if k != "Matching_Capacities"}
    fallback_inputs = gm_inputs.build_inputs(sheets_without_mc, seed=42, year=2023, industry="Automotive")
    assert fallback_inputs["capacities"]["buyer"] == default_b_caps
    assert fallback_inputs["capacities"]["supplier"] == default_s_caps
