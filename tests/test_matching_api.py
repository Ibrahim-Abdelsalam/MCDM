"""The partner rankings routes, and the views of one company's own expert that the pages share with them."""

from __future__ import annotations

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core.data_generator import AHP_ORDER
from app.core.matching import METHODS, yearly_scores
from backend.main import app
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


def test_scores_match_the_scoring_layer_without_removed_fields(market):
    sheets = _get_cached_sheets()
    scores = yearly_scores(sheets, 2023, "Automotive")
    assert market["years"] == [2021, 2022, 2023] and market["industry"] == "Automotive" and market["excluded"] == []
    assert [b["id"] for b in market["buyers"]] == list(scores.buyers) and [s["id"] for s in market["suppliers"]] == list(scores.suppliers)
    assert "agreement" not in market
    assert "terminated_pairs" not in market
    for method in METHODS:
        u, v = scores.satisfaction(method)
        assert np.array(market["scores"][method]["u"]) == pytest.approx(u, abs=1e-6)
        assert np.array(market["scores"][method]["v"]) == pytest.approx(v, abs=1e-6)
    assert "/api/matching/solve" not in app.openapi()["paths"]


@pytest.mark.parametrize("entity_type, judge", [("supplier", "BUY-00002"), ("buyer", "SUP-00009")])
def test_ranking_page_and_matching_page_agree_on_one_company(entity_type, judge):
    """The Ranking page's view of one company gives the scores the Partner Rankings page has for it in that year alone."""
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
        # 6-decimal weights are sent to the solver; VIKOR's last company has 0, which scoring raises to 0.0001
        assert [by_id[i] for i in ids] == pytest.approx(expected, abs=2e-4)
        if method == "FUZZY_TOPSIS":
            assert {e["company_id"] for e in ranked["intermediates"]["expert_evaluations"]} == {judge}
            assert len(ranked["intermediates"]["expert_evaluations"]) == 1


def test_one_companys_own_expert_is_loaded():
    sheets = _get_cached_sheets()
    loaded = load(entity_type="supplier", year=2022, judge_company_id="BUY-00004")
    panel = [e["expert_id"] for e in loaded["expert_panel"]]
    experts = sheets["Experts"]
    assert panel == list(experts.loc[experts["company_id"] == "BUY-00004", "expert_id"]) and len(panel) == 1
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


def test_the_years_can_be_weighted_differently(market):
    assert post("scores", year_weights=[2, 3, 5]) == market
    assert post("scores", year_weights=[1, 0, 0])["scores"] != market["scores"]
    assert "at least 0" in post("scores", 422, year_weights=[0, 0, 0])["detail"]
    post("scores", 422, year=2019)
    post("scores", 422, year_weights=[0.5, 0.5])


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
    # without a choice, the first one that can be scored is used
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
