"""The matching routes, and the views of one company's own experts that the pages share with them."""

from __future__ import annotations

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core.ahp import AHPSolver
from app.core.data_generator import AHP_ORDER
from app.core.exceptions import OptimizationSolverError
from app.core.matching import METHODS, build_instance, gale_shapley, history as matching_history, solve_ip, yearly_scores
from app.core.workbook_inputs import with_judgments
from backend.main import app
from backend.routers import matching
from backend.routers.generator import _get_cached_sheets, scenario_industries

client = TestClient(app)


def post(route: str, status: int = 200, **body) -> dict:
    res = client.post(f"/api/matching/{route}", json=body)
    assert res.status_code == status, res.text
    return res.json()


def load(**body) -> dict:
    res = client.post("/api/generator/load-into-pipeline", json=body)
    assert res.status_code == 200, res.text
    return res.json()


@pytest.fixture(scope="module")
def market():
    return post("scores")


@pytest.fixture(scope="module")
def edit():
    """BUY-00001's first expert in 2023, with one judgment changed so that the matrix stays consistent."""
    expert = client.get("/api/matching/judgments", params={"company_id": "BUY-00001"}).json()["experts"][0]
    matrix = np.array(expert["matrix"])
    for value in (2.0, 3.0, 1.0, 4.0):
        changed = matrix.copy()
        changed[0, 2], changed[2, 0] = value, 1 / value
        if abs(matrix[0, 2] - value) > 0.5 and AHPSolver().analyze(changed, AHP_ORDER["supplier"]).is_consistent:
            return {"expert_id": expert["expert_id"], "year": 2023, "matrix": changed.tolist()}
    raise AssertionError("no consistent change found")


def test_scores_and_matching_are_those_of_the_matching_layer(market):
    sheets = _get_cached_sheets()
    scores = yearly_scores(sheets, 2023, "Automotive")
    assert market["years"] == [2021, 2022, 2023] and market["industry"] == "Automotive" and market["excluded"] == []
    assert [b["id"] for b in market["buyers"]] == list(scores.buyers) and [s["id"] for s in market["suppliers"]] == list(scores.suppliers)
    for method in METHODS:
        u, v = scores.satisfaction(method)
        assert np.array(market["scores"][method]["u"]) == pytest.approx(u, abs=1e-6)
        assert np.array(market["scores"][method]["v"]) == pytest.approx(v, abs=1e-6)

        instance = build_instance(scores, method, sheets["Terminated_Pairs"])
        body = post("solve", method=method)
        results = {r["key"]: r for r in body["results"]}
        assert list(results) == ["model", "gs_buyers", "gs_suppliers", "no_stability"] and body["model_error"] is None
        for key, expected in {
            "model": solve_ip(instance),
            "gs_buyers": gale_shapley(instance, "buyers"),
            "gs_suppliers": gale_shapley(instance, "suppliers"),
            "no_stability": solve_ip(instance, stable=False),
        }.items():
            assert tuple((p["buyer_id"], p["supplier_id"]) for p in results[key]["pairs"]) == expected.pairs
            assert results[key]["objective"] == pytest.approx(expected.objective, abs=1e-6)
            assert [(p["buyer_id"], p["supplier_id"]) for p in results[key]["blocking_pairs"]] == list(expected.blocking)
        assert results["no_stability"]["blocking_pairs"] and not results["model"]["blocking_pairs"]


def test_choice_numbers_count_the_partners_still_possible(market):
    body = post("solve", method="TOPSIS")
    refused = {(p["buyer_id"], p["supplier_id"]) for p in body["refused_pairs"]}
    assert len(refused) == 4 and body["total_pairs"] == 75 and body["acceptable_pairs"] == 71
    assert body["acceptable_pairs"] == body["total_pairs"] - len(refused) and body["industry"] == "Automotive"
    buyers, suppliers = [b["id"] for b in market["buyers"]], [s["id"] for s in market["suppliers"]]
    u, v = np.array(market["scores"]["TOPSIS"]["u"]), np.array(market["scores"]["TOPSIS"]["v"])
    for pair in body["results"][0]["pairs"]:
        b, s = buyers.index(pair["buyer_id"]), suppliers.index(pair["supplier_id"])
        assert (pair["buyer_id"], pair["supplier_id"]) not in refused
        assert (pair["u"], pair["v"]) == (u[b, s], v[b, s])
        assert pair["buyer_choice"] == 1 + sum(u[b, t] > u[b, s] for t in range(15) if (buyers[b], suppliers[t]) not in refused)
        assert pair["supplier_choice"] == 1 + sum(v[a, s] > v[b, s] for a in range(5) if (buyers[a], suppliers[s]) not in refused)


@pytest.mark.parametrize("entity_type, judge", [("supplier", "BUY-00002"), ("buyer", "SUP-00009")])
def test_ranking_page_and_matching_page_agree_on_one_company(entity_type, judge):
    """The Ranking page's view of one company gives the scores the Matching page has for it in that year alone."""
    loaded = load(entity_type=entity_type, year=2023, judge_company_id=judge)
    assert loaded["scenario"]["judge_company_id"] == judge and judge in loaded["judges"]
    only_2023 = post("scores", year_weights=[0, 0, 1])
    side, rows = ("u", "buyers") if entity_type == "supplier" else ("v", "suppliers")
    index = [c["id"] for c in only_2023[rows]].index(judge)
    ids = [c["id"] for c in only_2023["suppliers" if entity_type == "supplier" else "buyers"]]
    for method in METHODS:
        body = {key: loaded[key] for key in ("criteria", "weights", "alternatives", "scenario")}
        ranked = client.post("/api/solve", json={"method": method, **body}).json()
        by_id = {r["id"]: r["score"] for r in ranked["rankings"]}
        matrix = np.array(only_2023["scores"][method][side])
        expected = matrix[index] if side == "u" else matrix[:, index]
        # 6-decimal weights are sent to the solver; VIKOR's last company has 0, which matching raises to 0.0001
        assert [by_id[i] for i in ids] == pytest.approx(expected, abs=2e-4)
        if method == "FUZZY_TOPSIS":
            assert {e["company_id"] for e in ranked["intermediates"]["expert_evaluations"]} == {judge}
            assert len(ranked["intermediates"]["expert_evaluations"]) == 5


def test_one_companys_own_experts_are_loaded():
    sheets = _get_cached_sheets()
    loaded = load(entity_type="supplier", year=2022, judge_company_id="BUY-00004")
    panel = [e["expert_id"] for e in loaded["expert_panel"]]
    experts = sheets["Experts"]
    assert panel == list(experts.loc[experts["company_id"] == "BUY-00004", "expert_id"]) and len(panel) == 5
    average = sheets["AHP_Weights_Avg"]
    average = average[(average["company_id"] == "BUY-00004") & (average["year"] == 2022)].set_index("criterion")["avg_ahp_weight"]
    assert loaded["crisp_weights"] == pytest.approx(average.to_dict(), abs=1e-5)

    direct = sheets["DEMATEL_Direct"]
    direct = direct[(direct["year"] == 2022) & direct["expert_id"].isin(panel)]
    mean = direct.groupby(["criterion_i", "criterion_j"])["influence_value"].mean()
    order = AHP_ORDER["supplier"]
    for i, a in enumerate(order):
        for j, b in enumerate(order):
            assert loaded["dematel_direct_matrix"][i][j] == (0 if i == j else int(np.rint(mean[(a, b)])))

    for wrong in ("SUP-00001", "BUY-99999"):
        res = client.post("/api/generator/load-into-pipeline", json={"entity_type": "supplier", "judge_company_id": wrong})
        assert res.status_code == 422 and "does not judge" in res.json()["detail"]


def test_an_edited_judgment_changes_only_that_company(market, edit):
    changed = post("scores", judgment_edits=[edit])
    for method in METHODS:
        before, after = np.array(market["scores"][method]["u"]), np.array(changed["scores"][method]["u"])
        assert (before[1:] == after[1:]).all() and np.abs(before[0] - after[0]).max() > 1e-4
        assert changed["scores"][method]["v"] == market["scores"][method]["v"]
    assert post("scores") == market   # the workbook itself did not change

    # an edit of an earlier year weighs less, and one outside the three years has no effect
    old = {**edit, "year": 2019}
    assert post("scores", judgment_edits=[old])["scores"] == market["scores"]

    # the other pages see the same edit
    own = load(entity_type="supplier", judge_company_id="BUY-00001", judgment_edits=[edit])
    assert own["expert_panel"][0]["pairwise_matrix"] == pytest.approx(np.array(edit["matrix"]), abs=1e-6)
    expected = AHPSolver().analyze(np.array(edit["matrix"]), AHP_ORDER["supplier"]).weights
    assert own["expert_panel"][0]["ahp_weights"] == pytest.approx(expected, abs=1e-4)
    assert own["weights"] != load(entity_type="supplier", judge_company_id="BUY-00001")["weights"]


def test_invalid_edits_are_refused(edit):
    def refused(message, **change):
        for route, body in (("matching/scores", {}), ("generator/load-into-pipeline", {})):
            res = client.post(f"/api/{route}", json={**body, "judgment_edits": [{**edit, **change}]})
            assert res.status_code == 422 and message in res.text

    inconsistent, broken, between = (np.array(edit["matrix"]) for _ in range(3))
    for i, j, value in ((0, 1, 9.0), (1, 2, 9.0), (0, 2, 1 / 9)):
        inconsistent[i, j], inconsistent[j, i] = value, 1 / value
    broken[0, 1] = broken[1, 0] = 3.0
    between[0, 1], between[1, 0] = 2.5, 0.4
    refused("inconsistent: CR", matrix=inconsistent.tolist())
    refused("reciprocal", matrix=broken.tolist())
    refused("1 to 9 or 1/2 to 1/9", matrix=between.tolist())
    refused("9 rows and columns", matrix=[[1.0, 2.0], [0.5, 1.0]])
    refused("Unknown expert", expert_id="EXP-99999")


def test_edits_leave_the_given_sheets_alone(standard_sheets, edit):
    before = standard_sheets["AHP_Pairwise"].copy()
    changed = with_judgments(standard_sheets, {(edit["expert_id"], 2023): np.array(edit["matrix"])})
    assert standard_sheets["AHP_Pairwise"].equals(before)
    different = changed["AHP_Pairwise"][changed["AHP_Pairwise"]["comparison_value"] != before["comparison_value"]]
    assert len(different) == 1 and set(different["expert_id"]) == {edit["expert_id"]}
    assert with_judgments(standard_sheets, {}) is standard_sheets


def test_terminated_pairs_can_be_replaced():
    assert post("solve", method="TOPSIS", terminated_pairs=[])["refused_pairs"] == []
    pairs = [
        {"buyer_id": "BUY-00001", "supplier_id": "SUP-00001", "end_year": 2023},
        {"buyer_id": "BUY-00002", "supplier_id": "SUP-00001", "end_year": 2023},
    ]
    body = post("solve", method="TOPSIS", terminated_pairs=pairs)
    assert body["refused_pairs"] == [{"buyer_id": p["buyer_id"], "supplier_id": p["supplier_id"]} for p in pairs]
    assert not {"BUY-00001", "BUY-00002"} & {p["buyer_id"] for r in body["results"] for p in r["pairs"] if p["supplier_id"] == "SUP-00001"}
    assert post("solve", method="TOPSIS", year=2022, terminated_pairs=pairs)["refused_pairs"] == []   # they end later

    assert "listed twice" in post("solve", 422, method="TOPSIS", terminated_pairs=[pairs[0], {**pairs[0], "end_year": 2020}])["detail"]
    assert "no such" in post("solve", 422, method="TOPSIS", terminated_pairs=[{**pairs[0], "supplier_id": "SUP-00099"}])["detail"]


def test_places_can_be_changed_for_everyone_or_one_company():
    body = post("solve", method="VIKOR", buyer_places=3, supplier_places=1, company_places={"BUY-00005": 0, "SUP-00001": 5})
    assert [b["places"] for b in body["buyers"]] == [3, 3, 3, 3, 0] and [s["places"] for s in body["suppliers"]] == [5] + [1] * 14
    model = body["results"][0]["pairs"]
    assert "BUY-00005" not in {p["buyer_id"] for p in model} and len(model) == 12
    assert "unknown companies: SUP-00099" in post("solve", 422, method="VIKOR", company_places={"SUP-00099": 1})["detail"]
    assert "negative" in post("solve", 422, method="VIKOR", company_places={"SUP-00001": -1})["detail"]


def test_the_years_can_be_weighted_differently(market):
    assert post("scores", year_weights=[2, 3, 5]) == market
    assert post("scores", year_weights=[1, 0, 0])["scores"] != market["scores"]
    assert "at least 0" in post("scores", 422, year_weights=[0, 0, 0])["detail"]
    post("scores", 422, year=2019)
    post("scores", 422, year_weights=[0.5, 0.5])
    post("solve", 422, method="DEMATEL")


def test_judgments_are_returned_as_generated():
    body = client.get("/api/matching/judgments", params={"company_id": "SUP-00003", "year": 2020}).json()
    assert body["judges"] == "buyer" and body["criteria"] == AHP_ORDER["buyer"] and len(body["experts"]) == 5
    sheets = _get_cached_sheets()
    consistency = sheets["AHP_Consistency"].set_index(["expert_id", "year"])["CR"]
    for expert in body["experts"]:
        assert expert["cr"] == pytest.approx(consistency[(expert["expert_id"], 2020)], abs=1e-3)
    assert client.get("/api/matching/judgments", params={"company_id": "SUP-00099"}).status_code == 404


def test_gale_shapley_is_still_returned_when_the_solver_gives_up(monkeypatch):
    def give_up(*args, **kwargs):
        raise OptimizationSolverError("time limit")

    monkeypatch.setattr(matching, "solve_ip", give_up)
    body = post("solve", method="TOPSIS")
    assert body["model_error"] == "time limit" and body["no_stability_error"] == "time limit"
    assert [r["key"] for r in body["results"]] == ["gs_buyers", "gs_suppliers"]
    assert matching_history.read_history()[0]["status"] == "unsolved"


def test_each_model_solve_is_independent_and_recorded(monkeypatch):
    real = matching.solve_ip

    def stable_gives_up(market, *, stable=True, **kwargs):
        if stable:
            raise OptimizationSolverError("stable time limit")
        return real(market, stable=stable, **kwargs)

    monkeypatch.setattr(matching, "solve_ip", stable_gives_up)
    body = post("solve", method="TOPSIS")
    assert body["model_error"] == "stable time limit" and body["no_stability_error"] is None
    assert [r["key"] for r in body["results"]] == ["gs_buyers", "gs_suppliers", "no_stability"]

    def free_gives_up(market, *, stable=True, **kwargs):
        if not stable:
            raise OptimizationSolverError("free time limit")
        return real(market, stable=stable, **kwargs)

    monkeypatch.setattr(matching, "solve_ip", free_gives_up)
    body = post("solve", method="VIKOR")
    assert body["model_error"] is None and body["no_stability_error"] == "free time limit"
    assert [r["key"] for r in body["results"]] == ["model", "gs_buyers", "gs_suppliers"]
    entries = matching_history.read_history()
    assert [entry["status"] for entry in entries] == ["partial", "partial"]


def test_each_solve_is_stored_in_the_history(matching_history_path):
    body = post("solve", method="TOPSIS", omega=0.4, buyer_places=3)
    entries = matching_history.read_history()
    assert len(entries) == 1
    entry = entries[0]
    assert entry["status"] == "solved" and entry["duration_ms"] >= 0 and entry["id"]
    assert entry["request"]["method"] == "TOPSIS" and entry["request"]["omega"] == 0.4 and entry["request"]["buyer_places"] == 3
    assert entry["request"]["solver"] == "highs" and body["solver"] == "highs"
    assert entry["response"] == body
    assert entry["errors"] == {"model": None, "no_stability": None}
    assert entry["metadata"]["solver"] == "HiGHS via scipy.optimize.milp" and entry["metadata"]["model_solved"]
    assert matching_history_path.exists() and len(matching_history_path.read_text().splitlines()) == 1
    assert [item["id"] for item in client.get("/api/matching/history").json()] == [entry["id"]]


def test_unknown_solver_is_rejected():
    res = client.post("/api/matching/solve", json={"method": "TOPSIS", "solver": "other"})
    assert res.status_code == 422


def test_duplicate_judgment_edits_apply_last_and_cache_consistently(market, edit):
    original_expert = client.get("/api/matching/judgments", params={"company_id": "BUY-00001"}).json()["experts"][0]
    original = {"expert_id": original_expert["expert_id"], "year": 2023, "matrix": original_expert["matrix"]}
    edited_last = post("scores", judgment_edits=[original, edit])
    original_last = post("scores", judgment_edits=[edit, original])
    assert edited_last["scores"] == post("scores", judgment_edits=[edit])["scores"]
    assert original_last == market


def test_companies_outside_the_market_are_explained():
    settings = {"seed": 7, "n_suppliers": 60, "n_buyers": 20, "market_industry": "All industries"}
    sheets = _get_cached_sheets(**settings)
    qualification = sheets["Qualification"]
    industry_of = dict(zip(sheets["Suppliers"]["entity_id"], sheets["Suppliers"]["industry"]))
    failed = qualification[(qualification["year"] == 2023) & ~qualification["is_qualified"] & qualification["entity_id"].isin(industry_of)]
    industries = client.get("/api/matching/industries", params=settings).json()
    assert [row["industry"] for row in industries] == scenario_industries(sheets)
    for row in industries:   # an industry is offered exactly when it can be scored
        status = client.post("/api/matching/scores", json={**settings, "industry": row["industry"]}).status_code
        assert status == (200 if row["can_match"] else 422)
    # without a choice, the first one that can be matched is used
    assert post("scores", **settings)["industry"] == next(row["industry"] for row in industries if row["can_match"])

    known = post("scores", 422, **settings, industry="Mining")
    assert "Unknown industry" in known["detail"]
    checked = 0
    for company in failed["entity_id"]:
        res = client.post("/api/matching/scores", json={**settings, "industry": industry_of[company]})
        if res.status_code == 422:   # too few companies left to rank
            assert "ranking needs at least 2" in res.json()["detail"]
            continue
        body = res.json()
        assert {"id": company, "entity_type": "supplier", "reason": "failed a qualification gate"} in body["excluded"]
        assert company not in [s["id"] for s in body["suppliers"]]
        checked += 1
        break
    assert checked
