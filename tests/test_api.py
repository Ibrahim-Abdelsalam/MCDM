"""Test suite for FastAPI MCDM endpoints validating agreement with direct solver outputs."""

from __future__ import annotations

from urllib.parse import quote

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core.fuzzy_topsis import FuzzyTOPSISSolver, map_score_to_standard_linguistic
from backend.main import app
from backend.routers.generator import _get_cached_sheets

client = TestClient(app)


def test_api_health():
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert "TOPSIS" in data["methods"]
    assert "DEMATEL" in data["methods"]


def test_api_weights_ahp_reproduces_textbook():
    """Verify POST /api/weights for AHP gives the principal eigenvector of the Methods.tex matrix."""
    payload = {
        "method": "AHP",
        "criteria": ["Price", "Storage", "Camera", "Looks"],
        "matrix": [
            [1.0, 5.0, 4.0, 7.0],
            [0.2, 1.0, 0.5, 3.0],
            [0.25, 2.0, 1.0, 3.0],
            [0.1429, 0.3333, 0.3333, 1.0],
        ],
    }
    res = client.post("/api/weights", json=payload)
    assert res.status_code == 200
    data = res.json()
    w = data["weights"]
    assert w["Price"] == pytest.approx(0.608816, abs=1e-6)
    assert w["Storage"] == pytest.approx(0.132160, abs=1e-6)
    assert w["Camera"] == pytest.approx(0.195695, abs=1e-6)
    assert w["Looks"] == pytest.approx(0.063329, abs=1e-6)
    assert data["consistency"]["lambda_max"] == pytest.approx(4.099266, abs=1e-6)
    assert data["consistency"]["cr"] == pytest.approx(0.036765, abs=1e-6)
    assert data["consistency"]["is_consistent"] is True


def test_api_weights_fuzzy_ahp_from_crisp_matrix_runs_after_ahp():
    """POST /api/weights for FUZZY_AHP with a crisp matrix returns crisp and final weights side by side."""
    crits = ["Price", "Storage", "Camera", "Looks"]
    matrix = [
        [1.0, 5.0, 4.0, 7.0],
        [0.2, 1.0, 0.5, 3.0],
        [0.25, 2.0, 1.0, 3.0],
        [0.1429, 0.3333, 0.3333, 1.0],
    ]
    crisp = client.post("/api/weights", json={"method": "AHP", "criteria": crits, "matrix": matrix}).json()
    res = client.post("/api/weights", json={"method": "FUZZY_AHP", "criteria": crits, "matrix": matrix})
    assert res.status_code == 200
    data = res.json()
    assert data["crisp_weights"] == crisp["weights"]
    assert data["consistency"] == crisp["consistency"]
    assert sum(data["weights"].values()) == pytest.approx(1.0, abs=1e-9)
    assert data["weights"] != crisp["weights"]
    assert data["criteria_ranks"]["Price"] == 1
    assert sorted(data["criteria_ranks"].values()) == [1, 2, 3, 4]
    assert all(len(tfn) == 3 for tfn in data["fuzzy_weights"].values())


@pytest.mark.parametrize(
    "matrix, message",
    [
        ([[1, 3, 5], [3, 1, 3], [5, 3, 1]], "reciprocal"),
        ([[1, 50, 200], [1 / 50, 1, 4], [1 / 200, 1 / 4, 1]], "Saaty's scale"),
        ([[5, 3, 5], [1 / 3, 5, 3], [1 / 5, 1 / 3, 5]], "diagonal"),
    ],
)
@pytest.mark.parametrize("method", ["AHP", "FUZZY_AHP"])
def test_api_weights_rejects_invalid_judgments(method, matrix, message):
    res = client.post("/api/weights", json={"method": method, "criteria": ["A", "B", "C"], "matrix": matrix})
    assert res.status_code == 422
    assert message in res.json()["detail"]


def test_api_weights_honours_tfn_delta():
    body = {"method": "FUZZY_AHP", "criteria": ["A", "B", "C"], "matrix": [[1, 3, 5], [1 / 3, 1, 3], [1 / 5, 1 / 3, 1]]}
    default = client.post("/api/weights", json=body).json()
    assert default == client.post("/api/weights", json={**body, "tfn_delta": 1}).json()
    wider = client.post("/api/weights", json={**body, "tfn_delta": 2}).json()
    assert wider["weights"] != default["weights"]
    assert wider["crisp_weights"] == default["crisp_weights"]
    assert client.post("/api/weights", json={**body, "tfn_delta": -1}).status_code == 422


def test_api_expert_averages():
    url = "/api/weights/expert-averages"
    body = client.get(url, params={"entity_type": "buyer", "seed": 7}).json()
    assert body["seed"] == 7 and body["entity_type"] == "buyer"
    assert len({(s["company_id"], s["year"]) for s in body["scenarios"]}) == len(body["scenarios"]) == 15 * 6
    for scenario in body["scenarios"]:
        experts = [e["expert_id"] for e in scenario["experts"]]
        assert len(experts) == 5 and len(scenario["rows"]) == 9
        for row in scenario["rows"]:
            assert list(row["expert_weights"]) == experts
            assert row["avg_ahp_weight"] == pytest.approx(sum(row["expert_weights"].values()) / 5, abs=1e-12)
            assert row["expert_count"] == 5
        assert sum(row["avg_ahp_weight"] for row in scenario["rows"]) == pytest.approx(1, abs=1e-12)

    assert client.get(url, params={"entity_type": "buyer", "seed": 7}).json() == body
    assert client.get(url, params={"entity_type": "buyer", "seed": 8}).json()["scenarios"] != body["scenarios"]
    assert client.get(url, params={"seed": -1}).status_code == 422
    assert client.get(url, params={"entity_type": "other"}).status_code == 422


def test_api_fuzzy_matrix_reports_the_same_cr_as_the_crisp_matrix():
    """The fuzzy_matrix route used to inflate CR by defuzzifying both triangles separately."""
    crits = ["A", "B", "C"]
    crisp = client.post("/api/weights", json={"method": "AHP", "criteria": crits, "matrix": [[1, 3, 5], [1 / 3, 1, 3], [1 / 5, 1 / 3, 1]]}).json()
    fuzzy = [
        [[1, 1, 1], [2, 3, 4], [4, 5, 6]],
        [[1 / 4, 1 / 3, 1 / 2], [1, 1, 1], [2, 3, 4]],
        [[1 / 6, 1 / 5, 1 / 4], [1 / 4, 1 / 3, 1 / 2], [1, 1, 1]],
    ]
    res = client.post("/api/weights", json={"method": "FUZZY_AHP", "criteria": crits, "fuzzy_matrix": fuzzy}).json()
    assert res["consistency"]["cr"] == pytest.approx(crisp["consistency"]["cr"], abs=1e-9)


def test_api_demo_matrices_pass_the_judgment_rules():
    demo = client.get("/api/demo-data").json()
    for scenario in demo.values():
        if isinstance(scenario, dict) and scenario.get("pairwise_matrix"):
            crits = [c["name"] for c in scenario["criteria"]]
            res = client.post("/api/weights", json={"method": "FUZZY_AHP", "criteria": crits, "matrix": scenario["pairwise_matrix"]})
            assert res.status_code == 200, res.text


def test_api_vikor_applies_the_requested_criteria_types():
    """A cost criterion sent in the request must rank the cheapest alternative first."""
    body = {
        "criteria": [{"name": "Price", "type": "cost"}, {"name": "Looks", "type": "benefit"}],
        "weights": {"Price": 0.8, "Looks": 0.2},
        "alternatives": [
            {"id": "Cheap", "scores": {"Price": 100.0, "Looks": 5.0}},
            {"id": "Mid", "scores": {"Price": 200.0, "Looks": 4.0}},
            {"id": "Dear", "scores": {"Price": 300.0, "Looks": 3.0}},
        ],
    }
    solved = client.post("/api/solve", json={"method": "VIKOR", **body})
    assert solved.status_code == 200
    data = solved.json()
    assert [r["id"] for r in sorted(data["rankings"], key=lambda r: r["rank"])] == ["Cheap", "Mid", "Dear"]
    assert data["intermediates"]["compromise_solution"]
    assert data["intermediates"]["best_worst"]["Price"]["direction"] == "cost"

    compared = client.post("/api/compare", json={"methods": ["TOPSIS", "VIKOR"], **body})
    assert compared.status_code == 200
    vikor = compared.json()["method_results"]["VIKOR"]
    assert [r["id"] for r in sorted(vikor, key=lambda r: r["rank"])] == ["Cheap", "Mid", "Dear"]


@pytest.mark.parametrize("method", ["AHP", "FUZZY_AHP"])
def test_api_ahp_is_not_a_ranking_method(method):
    """AHP and Fuzzy AHP only weight criteria: /api/solve and /api/compare must refuse them."""
    body = {
        "criteria": [{"name": "Price", "type": "cost"}, {"name": "Looks", "type": "benefit"}],
        "weights": {"Price": 0.5, "Looks": 0.5},
        "alternatives": [
            {"id": "A", "scores": {"Price": 250.0, "Looks": 5.0}},
            {"id": "B", "scores": {"Price": 200.0, "Looks": 3.0}},
        ],
    }
    assert client.post("/api/solve", json={"method": method, **body}).status_code == 422
    assert client.post("/api/compare", json={"methods": [method, "TOPSIS"], **body}).status_code == 422


def test_api_weights_fuzzy_ahp_reproduces_buckley():
    """Verify POST /api/weights for FUZZY_AHP matches Buckley's method."""
    payload = {
        "method": "FUZZY_AHP",
        "criteria": ["Price", "Storage", "Camera", "Looks"],
        "fuzzy_matrix": [
            [[1.0, 1.0, 1.0], [4.0, 5.0, 6.0], [3.0, 4.0, 5.0], [6.0, 7.0, 8.0]],
            [[0.1667, 0.2, 0.25], [1.0, 1.0, 1.0], [0.3333, 0.5, 1.0], [2.0, 3.0, 4.0]],
            [[0.2, 0.25, 0.3333], [1.0, 2.0, 3.0], [1.0, 1.0, 1.0], [2.0, 3.0, 4.0]],
            [[0.125, 0.1429, 0.1667], [0.25, 0.3333, 0.5], [0.25, 0.3333, 0.5], [1.0, 1.0, 1.0]],
        ],
    }
    res = client.post("/api/weights", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["weights"]["Price"] == pytest.approx(0.600646, abs=1e-6)
    assert data["weights"]["Storage"] == pytest.approx(0.137516, abs=1e-6)
    assert data["weights"]["Camera"] == pytest.approx(0.196855, abs=1e-6)
    assert data["weights"]["Looks"] == pytest.approx(0.064984, abs=1e-6)
    assert "Price" in data["fuzzy_weights"]


def test_api_solve_topsis_matches_textbook():
    """Verify POST /api/solve for TOPSIS matches 3-alternative phone example."""
    payload = {
        "method": "TOPSIS",
        "criteria": [
            {"name": "Price", "type": "cost"},
            {"name": "Storage", "type": "benefit"},
            {"name": "Camera", "type": "benefit"},
            {"name": "Looks", "type": "benefit"},
        ],
        "weights": {"Price": 0.25, "Storage": 0.25, "Camera": 0.25, "Looks": 0.25},
        "alternatives": [
            {"id": "Mobile 1", "scores": {"Price": 250.0, "Storage": 16.0, "Camera": 12.0, "Looks": 5.0}},
            {"id": "Mobile 2", "scores": {"Price": 200.0, "Storage": 16.0, "Camera": 8.0, "Looks": 3.0}},
            {"id": "Mobile 3", "scores": {"Price": 300.0, "Storage": 32.0, "Camera": 16.0, "Looks": 4.0}},
        ],
    }
    res = client.post("/api/solve", json=payload)
    assert res.status_code == 200
    data = res.json()
    rankings = {r["id"]: (r["score"], r["rank"]) for r in data["rankings"]}
    assert rankings["Mobile 3"][1] == 1
    assert rankings["Mobile 1"][1] == 2
    assert rankings["Mobile 2"][1] == 3
    assert rankings["Mobile 3"][0] == pytest.approx(0.6799, abs=5e-5)
    assert rankings["Mobile 1"][0] == pytest.approx(0.4355, abs=5e-5)
    assert rankings["Mobile 2"][0] == pytest.approx(0.2687, abs=5e-5)


def test_api_dematel_reproduces_textbook():
    """Verify POST /api/dematel matches Methods.tex Section 1 Table 4."""
    payload = {
        "criteria": ["C1", "C2", "C3", "C4"],
        "direct_matrix": [
            [0.0, 1.0, 1.0, 2.0],
            [3.0, 0.0, 2.0, 1.0],
            [2.0, 1.0, 0.0, 1.0],
            [4.0, 3.0, 2.0, 0.0],
        ],
    }
    res = client.post("/api/dematel", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert len(data["summary"]) == 4
    # Check C1 prominence & relation from Table 4
    c1 = next(item for item in data["summary"] if item["criterion"] == "C1")
    assert c1["d"] == pytest.approx(1.2807, abs=5e-5)
    assert c1["r"] == pytest.approx(2.3486, abs=5e-5)
    assert c1["prominence"] == pytest.approx(3.6293, abs=5e-5)
    assert c1["causal_type"] == "Effect (Receiver)"
    assert len(data["edges"]) > 0


def test_api_compare_spearman():
    """Verify POST /api/compare runs multiple methods and calculates Spearman rank correlation."""
    payload = {
        "methods": ["FUZZY_TOPSIS", "TOPSIS", "VIKOR"],
        "criteria": [
            {"name": "Price", "type": "cost"},
            {"name": "Storage", "type": "benefit"},
            {"name": "Camera", "type": "benefit"},
            {"name": "Looks", "type": "benefit"},
        ],
        "weights": {"Price": 0.25, "Storage": 0.25, "Camera": 0.25, "Looks": 0.25},
        "alternatives": [
            {"id": "Mobile 1", "scores": {"Price": 250.0, "Storage": 16.0, "Camera": 12.0, "Looks": 5.0}},
            {"id": "Mobile 2", "scores": {"Price": 200.0, "Storage": 16.0, "Camera": 8.0, "Looks": 3.0}},
            {"id": "Mobile 3", "scores": {"Price": 300.0, "Storage": 32.0, "Camera": 16.0, "Looks": 4.0}},
        ],
        "vikor_v": 0.5,
    }
    res = client.post("/api/compare", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert "FUZZY_TOPSIS" in data["method_results"]
    assert "TOPSIS" in data["method_results"]
    assert "VIKOR" in data["method_results"]
    assert len(data["comparison_table"]) == 3
    assert "TOPSIS_vs_VIKOR" in data["spearman_correlations"]


def test_api_validation_errors():
    """Verify 422 is returned for invalid inputs."""
    # Non-square DEMATEL matrix
    res = client.post("/api/dematel", json={"criteria": ["A", "B"], "direct_matrix": [[0, 1]]})
    assert res.status_code == 422

    # Non-zero diagonal in DEMATEL
    res = client.post("/api/dematel", json={"criteria": ["A", "B"], "direct_matrix": [[1, 2], [2, 0]]})
    assert res.status_code == 422

    # Fractional or out-of-range influence values in DEMATEL
    res = client.post("/api/dematel", json={"criteria": ["A", "B"], "direct_matrix": [[0, 1.5], [2, 0]]})
    assert res.status_code == 422
    res = client.post("/api/dematel", json={"criteria": ["A", "B"], "direct_matrix": [[0, 5], [2, 0]]})
    assert res.status_code == 422


def test_api_criteria_and_demo():
    """Verify criteria retrieval and updated demo endpoint."""
    res_sup = client.get("/api/criteria?entity_type=supplier")
    assert res_sup.status_code == 200
    assert len(res_sup.json()["criteria"]) == 9

    res_buy = client.get("/api/criteria?entity_type=buyer")
    assert res_buy.status_code == 200
    assert len(res_buy.json()["criteria"]) == 9

    res_demo = client.get("/api/demo-data")
    assert res_demo.status_code == 200
    data = res_demo.json()
    assert "supplier_scenario" in data
    assert "buyer_scenario" in data
    assert len(data["buyer_scenario"]["alternatives"]) == 5

    # Every demo judgment is a crisp Saaty value, with exact reciprocals and a consistent matrix
    saaty = [1 / k for k in range(9, 1, -1)] + list(range(1, 10))
    for key in ("supplier_scenario", "buyer_scenario", "textbook_scenario"):
        matrix = data[key]["pairwise_matrix"]
        n = len(matrix)
        for i in range(n):
            assert matrix[i][i] == 1
            for j in range(n):
                assert any(abs(matrix[i][j] - s) < 1e-3 for s in saaty), (key, i, j, matrix[i][j])
                assert matrix[i][j] * matrix[j][i] == pytest.approx(1, abs=1e-3)
        names = [c["name"] for c in data[key]["criteria"]]
        res = client.post("/api/weights", json={"method": "AHP", "criteria": names, "matrix": matrix}).json()
        assert res["consistency"]["is_consistent"], key


def test_api_companies_generate():
    """Verify synthetic companies generation."""
    res_gen = client.post(
        "/api/companies/generate",
        json={"entity_type": "supplier", "count": 5, "seed": 42, "persist": False},
    )
    assert res_gen.status_code == 200
    gen_data = res_gen.json()
    assert len(gen_data["companies"]) == 5
    assert gen_data["seed_used"] == 42
    assert "Quality Performance" in gen_data["companies"][0]["scores"]


@pytest.fixture
def temporary_repository(tmp_path, monkeypatch):
    """Company routes write to a temporary folder, never to app/data."""
    from app.core.company_manager import CompanyManager
    from backend.routers import companies

    monkeypatch.setattr(companies, "CompanyManager", lambda: CompanyManager(data_dir=tmp_path))
    return tmp_path


def _supplier_scores(value=5.0):
    from app.core.criteria import CriteriaConfig

    return {name: value for name in CriteriaConfig.get_criteria_names("supplier")}


@pytest.mark.parametrize("name", ["Acme Ltd", "A/B Trading", "شركة النيل"])
def test_api_company_repository_round_trip(temporary_repository, name):
    url = "/api/companies"
    body = {"company_name": name, "entity_type": "supplier", "scores": _supplier_scores(7.5)}
    assert client.post(url, json=body).status_code == 201

    listed = client.get(url, params={"entity_type": "supplier"}).json()["companies"]
    assert [c["company_name"] for c in listed] == [name]
    assert listed[0]["scores"] == _supplier_scores(7.5)
    assert len(list((temporary_repository / "supplier" / "companies").glob("*.json"))) == 1

    deleted = client.delete(f"{url}/{quote(name, safe='')}", params={"entity_type": "supplier"})
    assert deleted.status_code == 200
    assert client.get(url, params={"entity_type": "supplier"}).json()["companies"] == []
    assert client.delete(f"{url}/{quote(name, safe='')}", params={"entity_type": "supplier"}).status_code == 404


@pytest.mark.parametrize(
    "scores",
    [{"Price": 5.0, "Storage": 5.0}, {**_supplier_scores(), "Quality Performance": 250.0}],
    ids=["other criteria", "outside 1-10"],
)
def test_api_company_repository_rejects_what_it_cannot_store(temporary_repository, scores):
    res = client.post("/api/companies", json={"company_name": "Acme", "entity_type": "supplier", "scores": scores})
    assert res.status_code == 400
    assert client.get("/api/companies", params={"entity_type": "supplier"}).json()["companies"] == []


@pytest.mark.parametrize("url, extra", [("/api/compare", {"methods": ["TOPSIS", "VIKOR"]}), ("/api/solve", {"method": "TOPSIS"})])
def test_api_rejects_a_company_missing_a_criterion(url, extra):
    """A company without a score for a criterion used to crash /api/compare with a KeyError."""
    body = {
        **extra,
        "criteria": [{"name": "Price", "type": "cost"}, {"name": "Storage", "type": "benefit"}],
        "weights": {"Price": 0.5, "Storage": 0.5},
        "alternatives": [{"id": "A", "scores": {"Price": 1, "Storage": 2}}, {"id": "B", "scores": {"Storage": 3}}],
    }
    res = client.post(url, json=body)
    assert res.status_code == 422
    assert "missing score" in str(res.json()["detail"])


def test_api_companies_seed_reproducibility():
    """Verify that identical seeds produce 100% reproducible data while different seeds diverge."""
    res1 = client.post(
        "/api/companies/generate",
        json={"entity_type": "supplier", "count": 5, "seed": 42, "persist": False},
    )
    res2 = client.post(
        "/api/companies/generate",
        json={"entity_type": "supplier", "count": 5, "seed": 42, "persist": False},
    )
    res3 = client.post(
        "/api/companies/generate",
        json={"entity_type": "supplier", "count": 5, "seed": 99, "persist": False},
    )
    assert res1.status_code == 200
    assert res2.status_code == 200
    assert res3.status_code == 200

    data1 = res1.json()
    data2 = res2.json()
    data3 = res3.json()

    assert data1["seed_used"] == 42
    assert data2["seed_used"] == 42
    assert data3["seed_used"] == 99

    # Identical seed -> identical company IDs and scores
    assert data1["companies"] == data2["companies"]
    # Different seed -> distinct scores
    assert data1["companies"] != data3["companies"]


def test_api_generator_workbook_and_sheets_preview():
    """Verify /api/generator/workbook and /api/generator/sheet/{name} return all 18 sheets."""
    res = client.get("/api/generator/workbook?seed=42&tfn_delta=1&initial_sheet=Criteria")
    assert res.status_code == 200
    data = res.json()
    assert data["overview"]["total_sheets"] == 18
    assert data["overview"]["supplier_count"] == 15
    assert data["overview"]["buyer_count"] == 5
    assert data["overview"]["market_industry"] == "Automotive" and data["overview"]["expert_industries"] == ["Automotive"]
    assert data["overview"]["expert_count"] == 100
    assert len(data["sheets"]) == 18
    assert data["initial_preview"]["sheet_name"] == "Criteria"
    assert len(data["initial_preview"]["rows"]) == 18

    # Preview another sheet with filters
    res_sheet = client.get("/api/generator/sheet/Supplier_Ratings?seed=42&year=2023&page=1&page_size=25")
    assert res_sheet.status_code == 200
    sheet_data = res_sheet.json()
    assert sheet_data["sheet_name"] == "Supplier_Ratings"
    assert len(sheet_data["rows"]) == 25
    assert all(r["year"] == 2023 for r in sheet_data["rows"])

    # Load generated scenario into pipeline
    res_load = client.post(
        "/api/generator/load-into-pipeline",
        json={
            "seed": 42,
            "tfn_delta": 1.0,
            "entity_type": "supplier",
            "year": 2023,
            "count": 10,
            "qualified_only": True,
            "persist_companies": False,
        },
    )
    assert res_load.status_code == 200
    loaded = res_load.json()
    assert loaded["entity_type"] == "supplier"
    assert len(loaded["criteria"]) == 9
    assert len(loaded["alternatives"]) == min(10, loaded["summary"]["total_qualified_in_year"])
    assert len(loaded["alternatives"]) >= 2
    assert len(loaded["pairwise_matrix"]) == 9
    # The suppliers are judged by the 5 experts of each of the 5 buyers
    assert len(loaded["expert_panel"]) == 25
    assert {e["company_id"] for e in loaded["expert_panel"]} == {f"BUY-{i:05d}" for i in range(1, 6)}
    dem = loaded["dematel_direct_matrix"]
    assert len(dem) == 9
    assert all(
        isinstance(val, int) and 0 <= val <= 4 and (i != j or val == 0)
        for i, row in enumerate(dem)
        for j, val in enumerate(row)
    )
    assert sum(loaded["weights"].values()) == pytest.approx(1.0, abs=1e-4)


# A market with every industry, so that some companies fail a gate or stop operating
LARGE_MARKET = {"n_suppliers": 100, "n_buyers": 25, "market_industry": "All industries"}


@pytest.mark.parametrize("entity", ["supplier", "buyer"])
def test_api_generator_load_takes_only_the_industrys_qualified_companies(entity):
    """A scenario's experts judge their own industry, so only its companies that passed every gate are loaded."""
    workbook = client.get("/api/generator/workbook", params={"seed": 42, "tfn_delta": 1, **LARGE_MARKET}).json()
    assert workbook["overview"]["total_sheets"] == len(workbook["sheets"]) == 18

    qualification = client.get(
        "/api/generator/sheet/Qualification", params={"seed": 42, "year": 2023, "page_size": 1000, **LARGE_MARKET}
    ).json()["rows"]
    own_sheet, other_sheet = ("Suppliers", "Buyers") if entity == "supplier" else ("Buyers", "Suppliers")
    companies, judges = (
        client.get(f"/api/generator/sheet/{sheet}", params={"seed": 42, "page_size": 1000, **LARGE_MARKET}).json()["rows"]
        for sheet in (own_sheet, other_sheet)
    )
    industry_of = {r["entity_id"]: r["industry"] for r in companies}

    tried, some_failed = 0, False
    for industry in workbook["overview"]["expert_industries"]:
        rows = [r for r in qualification if industry_of.get(r["entity_id"]) == industry]
        failed = {r["entity_id"] for r in rows if not r["is_qualified"]}
        passed = {r["entity_id"] for r in rows if r["is_qualified"]}
        scenario = {"seed": 42, "tfn_delta": 1, "entity_type": entity, "year": 2023, "industry": industry, **LARGE_MARKET}
        res = client.post("/api/generator/load-into-pipeline", json=scenario)
        if len(passed) < 2:
            assert res.status_code == 422 and f"Only {len(passed)} {industry}" in res.json()["detail"]
            continue
        loaded = res.json()
        assert {a["id"] for a in loaded["alternatives"]} == passed
        assert set(loaded["summary"]["excluded_unqualified_ids"]) == failed
        assert loaded["summary"]["total_qualified_in_year"] == len(passed)
        # 5 experts of every company on the other side that still operates
        operating = {r["entity_id"] for r in judges if r["industry"] == industry and r["active_status"] == "Active"}
        assert loaded["summary"]["experts_in_panel"] == 5 * len(operating)
        assert {e["company_id"] for e in loaded["expert_panel"]} == operating
        tried += 1
        some_failed |= bool(failed)

        limited = client.post("/api/generator/load-into-pipeline", json={**scenario, "count": 2}).json()
        assert [a["id"] for a in limited["alternatives"]] == sorted(passed)[:2]
        assert limited["summary"]["total_qualified_in_year"] == len(passed)
        assert limited["weights"] == loaded["weights"]
    assert tried >= 5 and some_failed
    for count in (1, 501):
        scenario = {"seed": 42, "tfn_delta": 1, "entity_type": entity, "year": 2023, "count": count}
        assert client.post("/api/generator/load-into-pipeline", json=scenario).status_code == 422


def test_api_generator_load_refuses_an_industry_with_too_few_qualified_companies():
    # With 8 buyers over all industries, Consumer Goods has 1 buyer
    scenario = {"seed": 42, "tfn_delta": 1, **LARGE_MARKET, "n_buyers": 8, "entity_type": "buyer", "year": 2023, "industry": "Consumer Goods"}
    res = client.post("/api/generator/load-into-pipeline", json=scenario)
    assert res.status_code == 422
    assert "Consumer Goods buyer(s) passed every qualification gate in 2023" in res.json()["detail"]


def test_api_generator_takes_the_number_of_suppliers_and_buyers():
    sizes = {"seed": 42, "tfn_delta": 1, "n_suppliers": 30, "n_buyers": 8, "market_industry": "All industries"}
    workbook = client.get("/api/generator/workbook", params=sizes).json()
    overview = workbook["overview"]
    assert (overview["supplier_count"], overview["buyer_count"]) == (30, 8)
    assert overview["size_limits"] == {"min": 5, "max_suppliers": 500, "max_buyers": 200, "default_suppliers": 15, "default_buyers": 5, "default_industry": "Automotive"}
    sheets = {s["name"]: s for s in workbook["sheets"]}
    assert (sheets["Suppliers"]["row_count"], sheets["Buyers"]["row_count"], sheets["Config"]["row_count"]) == (30, 8, 5)
    assert "30 industrial supplier" in sheets["Suppliers"]["description"]
    assert "8 enterprise buyer" in sheets["Buyers"]["description"]

    buyers = client.get("/api/generator/sheet/Buyers", params={**sizes, "page_size": 100}).json()
    assert [r["entity_id"] for r in buyers["rows"]] == [f"BUY-{i:05d}" for i in range(1, 9)]

    suppliers = client.get("/api/generator/sheet/Suppliers", params={**sizes, "page_size": 100}).json()["rows"]
    industry = max(overview["expert_industries"], key=lambda name: sum(r["industry"] == name for r in suppliers))
    scenario = {**sizes, "entity_type": "supplier", "year": 2023, "industry": industry}
    loaded = client.post("/api/generator/load-into-pipeline", json=scenario).json()
    assert (loaded["n_suppliers"], loaded["n_buyers"]) == (30, 8)
    loaded_ids = {a["id"] for a in loaded["alternatives"]}
    excluded = set(loaded["summary"]["excluded_unqualified_ids"])
    in_industry = {r["entity_id"] for r in suppliers if r["industry"] == industry and r["active_status"] == "Active"}
    assert loaded_ids and loaded_ids | excluded == in_industry and not loaded_ids & excluded

    sheet_file = client.get("/api/generator/export-csv/Suppliers", params=sizes)
    assert 'filename="Suppliers_seed42_30sup_8buy_all_industries.csv"' in sheet_file.headers["content-disposition"]
    assert len(sheet_file.text.strip().splitlines()) == 31
    workbook_file = client.get("/api/generator/export-xlsx", params=sizes)
    assert 'filename="syn_data_seed42_30sup_8buy_all_industries.xlsx"' in workbook_file.headers["content-disposition"]

    # Leaving the numbers out gives the standard workbook
    standard = client.get("/api/generator/workbook", params={"seed": 42}).json()["overview"]
    assert (standard["supplier_count"], standard["buyer_count"]) == (15, 5)
    standard_file = client.get("/api/generator/export-csv/Suppliers", params={"seed": 42})
    assert 'filename="Suppliers_seed42_15sup_5buy_automotive.csv"' in standard_file.headers["content-disposition"]


@pytest.mark.parametrize("sizes", [{"n_suppliers": 4}, {"n_suppliers": 501}, {"n_buyers": 4}, {"n_buyers": 201}, {"n_suppliers": 12.5}])
def test_api_generator_refuses_company_numbers_outside_the_limits(sizes):
    assert client.get("/api/generator/workbook", params=sizes).status_code == 422
    assert client.get("/api/generator/sheet/Suppliers", params=sizes).status_code == 422
    assert client.get("/api/generator/export-xlsx", params=sizes).status_code == 422
    scenario = {"seed": 42, "tfn_delta": 1, "entity_type": "supplier", "year": 2023, **sizes}
    assert client.post("/api/generator/load-into-pipeline", json=scenario).status_code == 422


def test_api_generator_refuses_an_unknown_market_or_one_too_large_for_excel():
    for params, message in (
        ({"market_industry": "Mining"}, "Unknown industry 'Mining'"),
        ({"n_suppliers": 100, "n_buyers": 25}, "Excel holds 1,048,575"),
    ):
        res = client.get("/api/generator/workbook", params=params)
        assert res.status_code == 422 and message in res.json()["detail"]
        res = client.post("/api/solve/dataset", json={"method": "TOPSIS", **params})
        assert res.status_code == 422 and message in res.json()["detail"]


SAATY_JUDGMENTS = [1 / k for k in range(9, 1, -1)] + list(range(1, 10))


@pytest.mark.parametrize("entity", ["supplier", "buyer"])
@pytest.mark.parametrize("tfn_delta", [1, 2])
@pytest.mark.parametrize("industry", ["FMCG", "Pharmaceutical"])
def test_api_loaded_scenario_is_its_experts_judgments_and_the_average_of_their_weights(entity, tfn_delta, industry):
    settings = {"seed": 42, "tfn_delta": tfn_delta, "market_industry": industry}
    loaded = client.post(
        "/api/generator/load-into-pipeline",
        json={**settings, "entity_type": entity, "year": 2023, "industry": industry, "count": 5},
    ).json()
    names = [c["name"] for c in loaded["criteria"]]
    panel = loaded["expert_panel"]
    assert loaded["industry"] == industry and loaded["scenario_id"] == f"SCN-2023-{industry[:3].upper()}"
    assert loaded["pairwise_matrix"] == panel[0]["pairwise_matrix"]

    # Each expert's matrix is exactly their rows of AHP_Pairwise: crisp Saaty judgments
    pairwise = client.get(
        "/api/generator/sheet/AHP_Pairwise",
        params={**settings, "year": 2023, "page_size": 5000},
    ).json()["rows"]
    stored_weights = client.get(
        "/api/generator/sheet/AHP_Weights",
        params={**settings, "year": 2023, "page_size": 5000},
    ).json()["rows"]
    for expert in panel:
        rows = [r for r in pairwise if r["expert_id"] == expert["expert_id"]]
        assert len(rows) == 36
        for r in rows:
            i, j = names.index(r["criterion_i"]), names.index(r["criterion_j"])
            assert expert["pairwise_matrix"][i][j] == pytest.approx(r["comparison_value"], abs=1e-6)
            assert expert["pairwise_matrix"][j][i] == pytest.approx(1 / r["comparison_value"], abs=1e-6)
        assert all(any(abs(v - s) < 1e-6 for s in SAATY_JUDGMENTS) for row in expert["pairwise_matrix"] for v in row)
        assert expert["ahp_weights"] == {r["criterion"]: r["ahp_weight"] for r in stored_weights if r["expert_id"] == expert["expert_id"]}

        # The Weights page recalculates each expert from the matrix alone and gets the same weights
        page = client.post(
            "/api/weights",
            json={"method": "FUZZY_AHP", "criteria": names, "matrix": expert["pairwise_matrix"], "tfn_delta": tfn_delta},
        ).json()
        assert page["consistency"]["cr"] == pytest.approx(expert["cr"], abs=1e-4) and page["consistency"]["is_consistent"]
        for name in names:
            assert page["weights"][name] == pytest.approx(expert["fuzzy_weights"][name], abs=1e-6)
            assert page["crisp_weights"][name] == pytest.approx(expert["ahp_weights"][name], abs=1e-4)

    # The final weights average the experts' Fuzzy AHP weights. Their AHP weights average to the mean of the companies'
    # AHP_Weights_Avg rows, because every company has 5 experts
    average_rows = client.get(
        "/api/generator/sheet/AHP_Weights_Avg",
        params={**settings, "year": 2023, "entity_type": entity, "page_size": 1000},
    ).json()["rows"]
    stored = {name: [r["avg_ahp_weight"] for r in average_rows if r["criterion"] == name] for name in names}
    assert {len(values) for values in stored.values()} == {5 if entity == "supplier" else 15}
    assert loaded["crisp_weights"] == pytest.approx({name: sum(v) / len(v) for name, v in stored.items()}, abs=1e-6)
    for name in names:
        assert loaded["weights"][name] == pytest.approx(sum(e["fuzzy_weights"][name] for e in panel) / len(panel), abs=1e-6)


# Load Scenario's crisp average comes from the workbook's 4-decimal AHP weights, the ranking route recalculates them
@pytest.mark.parametrize("weight_source, key, tolerance", [("fuzzy_ahp", "weights", 2e-6), ("crisp_ahp", "crisp_weights", 1e-4)])
def test_api_ranking_route_uses_the_same_panel_average_as_load_scenario(weight_source, key, tolerance):
    """For one industry, /api/solve/dataset weights the criteria exactly as Load Scenario does for that panel."""
    loaded = client.post(
        "/api/generator/load-into-pipeline",
        json={"seed": 42, "tfn_delta": 1, "market_industry": "Packaging", "entity_type": "supplier", "year": 2023, "industry": "Packaging"},
    ).json()
    body = client.post(
        "/api/solve/dataset",
        json={"method": "TOPSIS", "entity_type": "supplier", "seed": 42, "tfn_delta": 1.0, "market_industry": "Packaging", "year": 2023, "industry": "Packaging", "weight_source": weight_source},
    ).json()
    ranked = body["weights_by_context"]["2023 | Packaging"]
    for name, value in loaded[key].items():
        assert ranked[name] == pytest.approx(value, abs=tolerance)


def test_api_loaded_scenario_refuses_an_unknown_industry():
    scenario = {"seed": 42, "tfn_delta": 1, "entity_type": "supplier", "year": 2023, "industry": "Mining"}
    res = client.post("/api/generator/load-into-pipeline", json=scenario)
    assert res.status_code == 422 and "Mining" in res.json()["detail"]
    industries = client.get("/api/generator/workbook", params={"seed": 42}).json()["overview"]["expert_industries"]
    assert industries[0] == client.post("/api/generator/load-into-pipeline", json={**scenario, "industry": None}).json()["industry"]


@pytest.mark.parametrize("method", ["TOPSIS", "FUZZY_TOPSIS", "VIKOR"])
def test_api_solve_returns_rankings_best_first(method):
    """The Ranking page's top 3 cards and top 15 chart take the first rows as the best ranked."""
    loaded = client.post(
        "/api/generator/load-into-pipeline",
        json={"seed": 42, "tfn_delta": 1, "entity_type": "supplier", "year": 2023},
    ).json()
    res = client.post(
        "/api/solve",
        json={"method": method, "criteria": loaded["criteria"], "weights": loaded["weights"], "alternatives": loaded["alternatives"]},
    )
    assert res.status_code == 200
    ranks = [r["rank"] for r in res.json()["rankings"]]
    assert len(ranks) == len(loaded["alternatives"])
    assert ranks == sorted(ranks) and ranks[0] == 1


def test_api_fuzzy_matrix_alone_reports_no_crisp_weights():
    fuzzy = [[[1, 1, 1], [2, 3, 4]], [[1 / 4, 1 / 3, 1 / 2], [1, 1, 1]]]
    res = client.post("/api/weights", json={"method": "FUZZY_AHP", "criteria": ["A", "B"], "fuzzy_matrix": fuzzy}).json()
    assert res["crisp_weights"] is None


@pytest.mark.parametrize("method", ["TOPSIS", "FUZZY_TOPSIS", "VIKOR"])
@pytest.mark.parametrize("entity_type", ["supplier", "buyer"])
def test_api_solve_dataset_matches_single_year_pipeline_solve(method, entity_type):
    """For one industry and year, the dataset endpoint ranks exactly like Load Scenario followed by /api/solve."""
    loaded = client.post(
        "/api/generator/load-into-pipeline",
        json={"seed": 42, "tfn_delta": 1.0, **LARGE_MARKET, "entity_type": entity_type, "year": 2023, "industry": "Automotive"},
    ).json()
    ds_res = client.post(
        "/api/solve/dataset",
        json={
            "method": method,
            "entity_type": entity_type,
            "seed": 42,
            "tfn_delta": 1.0,
            **LARGE_MARKET,
            "year": 2023,
            "industry": "Automotive",
            "weight_source": "fuzzy_ahp",
        },
    )
    assert ds_res.status_code == 200
    body = ds_res.json()
    direct = client.post(
        "/api/solve",
        json={
            "method": method,
            "criteria": loaded["criteria"],
            "weights": loaded["weights"],
            "alternatives": loaded["alternatives"],
            "scenario": loaded["scenario"],
        },
    ).json()

    assert body["entity_type"] == entity_type
    assert body["total_qualified_rows"] == len(loaded["alternatives"])
    assert body["excluded_unqualified_count"] == len(loaded["summary"]["excluded_unqualified_ids"])
    assert [r["id"] for r in body["rankings"]] == [r["id"] for r in direct["rankings"]]
    for got, exp in zip(body["rankings"], direct["rankings"]):
        assert got["rank"] == exp["rank"]
        assert got["score"] == pytest.approx(exp["score"], abs=1e-4)
        assert got["year"] == 2023
        assert got["raw_scores"] is not None
        assert len(got["raw_scores"]) == len(loaded["criteria"])


@pytest.mark.parametrize("entity_type, experts", [("supplier", 25), ("buyer", 75)])
def test_api_fuzzy_topsis_uses_the_workbooks_expert_ratings(entity_type, experts):
    """An unchanged generated scenario is ranked with the ratings in Fuzzy_TOPSIS_Ratings; no rating is made up."""
    loaded = client.post("/api/generator/load-into-pipeline", json={"entity_type": entity_type, "year": 2022}).json()
    request = {key: loaded[key] for key in ("criteria", "weights", "alternatives", "scenario")}
    body = client.post("/api/solve", json={"method": "FUZZY_TOPSIS", **request}).json()

    sheets = _get_cached_sheets()
    stored = sheets["Fuzzy_TOPSIS_Ratings"]
    ids, names = [a["id"] for a in loaded["alternatives"]], [c["name"] for c in loaded["criteria"]]
    stored = stored[(stored["year"] == 2022) & stored["entity_id"].isin(ids)].set_index(["expert_id", "entity_id", "criterion"])
    evaluations = body["intermediates"]["expert_evaluations"]
    assert [e["id"] for e in evaluations] == sorted(stored.index.unique("expert_id")) and len(evaluations) == experts
    for evaluation in evaluations:
        assert set(evaluation["ratings"]) == set(ids)
        for company, ratings in evaluation["ratings"].items():
            for criterion, given in ratings.items():
                row = stored.loc[(evaluation["id"], company, criterion)]
                assert given == {"label": row["linguistic_rating"], "tfn": [row["l"], row["m"], row["u"]]}

    # The ranking is the solver's on those ratings
    tensor = np.array([[[e["ratings"][i][c]["tfn"] for c in names] for i in ids] for e in evaluations], dtype=float)
    types = {c["name"]: c["type"] for c in loaded["criteria"]}
    expected = FuzzyTOPSISSolver().analyze(tensor, loaded["weights"], types, alternative_ids=ids, criteria_names=names).result_df
    assert {r["id"]: r["rank"] for r in body["rankings"]} == dict(zip(expected["ID"], expected["Fuzzy_TOPSIS_Rank"]))
    assert {r["id"]: r["score"] for r in body["rankings"]} == pytest.approx(dict(zip(expected["ID"], expected["Fuzzy_TOPSIS_Score"])), abs=1e-6)

    # The Compare page and the weight comparison rank in the same way
    compared = client.post("/api/compare", json={"methods": ["TOPSIS", "FUZZY_TOPSIS"], **request}).json()
    assert compared["method_results"]["FUZZY_TOPSIS"] == [{**r, "raw_scores": None, "intermediates": None} for r in body["rankings"]]
    both = client.post(
        "/api/solve/fuzzy-topsis-compare",
        json={**{k: v for k, v in request.items() if k != "weights"}, "weights_ahp": loaded["crisp_weights"], "weights_fahp": loaded["weights"]},
    ).json()
    assert [(r["id"], r["rank"]) for r in both["fahp_rankings"]] == [(r["id"], r["rank"]) for r in body["rankings"]]


def test_api_fuzzy_topsis_without_expert_ratings_uses_the_linguistic_term_of_each_score():
    loaded = client.post("/api/generator/load-into-pipeline", json={"entity_type": "supplier"}).json()
    request = {key: loaded[key] for key in ("criteria", "weights", "alternatives")}
    body = client.post("/api/solve", json={"method": "FUZZY_TOPSIS", **request}).json()
    assert body["intermediates"]["expert_evaluations"] is None
    for company in loaded["alternatives"]:
        for criterion, score in company["scores"].items():
            assert body["intermediates"]["fuzzy_decision_matrix"][company["id"]][criterion] == list(map_score_to_standard_linguistic(score))

    # Ratings belong to the scores they were given for, so a changed matrix cannot name a scenario
    loaded["alternatives"][0]["scores"]["Flexibility"] = 1.0
    for route in ("solve", "compare"):
        body = {**request, "scenario": loaded["scenario"], **({"method": "FUZZY_TOPSIS"} if route == "solve" else {"methods": ["FUZZY_TOPSIS"]})}
        res = client.post(f"/api/{route}", json=body)
        assert res.status_code == 422 and "differs from the generated scenario" in res.json()["detail"]


def test_api_solve_dataset_all_years_maintains_temporal_isolation_and_industry_filters():
    """All-years mode keeps each year in an isolated matrix; industry and scope filtering behave cleanly."""
    all_years = client.post(
        "/api/solve/dataset",
        json={
            "method": "VIKOR",
            "entity_type": "supplier",
            "seed": 42,
            "year": None,
            "industry": None,
            "scope": "pool_wide",
            "weight_source": "crisp_ahp",
        },
    )
    assert all_years.status_code == 200
    all_body = all_years.json()
    years_present = {r["year"] for r in all_body["rankings"]}
    assert years_present == {2018, 2019, 2020, 2021, 2022, 2023}

    # Check single-year isolation matches 2021 slice identically
    yr_2021 = client.post(
        "/api/solve/dataset",
        json={
            "method": "VIKOR",
            "entity_type": "supplier",
            "seed": 42,
            "year": 2021,
            "industry": None,
            "scope": "pool_wide",
            "weight_source": "crisp_ahp",
        },
    ).json()
    slice_2021 = [r for r in all_body["rankings"] if r["year"] == 2021]
    assert [(r["id"], r["rank"], r["score"]) for r in slice_2021] == [
        (r["id"], r["rank"], r["score"]) for r in yr_2021["rankings"]
    ]

    # Single industry filter returns only entities from that industry
    auto_res = client.post(
        "/api/solve/dataset",
        json={
            "method": "TOPSIS",
            "entity_type": "supplier",
            "seed": 42,
            "year": 2023,
            "industry": "Automotive",
            "weight_source": "fuzzy_ahp",
        },
    ).json()
    assert auto_res["total_qualified_rows"] > 0
    assert {r["industry"] for r in auto_res["rankings"]} == {"Automotive"}

    # Buyer per_industry skips contexts with <2 qualified alternatives cleanly instead of failing
    buy_ind = client.post(
        "/api/solve/dataset",
        json={
            "method": "TOPSIS",
            "entity_type": "buyer",
            "seed": 42,
            **LARGE_MARKET,
            "n_buyers": 8,
            "year": 2023,
            "industry": None,
            "scope": "per_industry",
            "weight_source": "fuzzy_ahp",
        },
    )
    assert buy_ind.status_code == 200
    buy_body = buy_ind.json()
    assert buy_body["total_qualified_rows"] > 0
    assert len(buy_body["skipped_contexts"]) >= 1

    # Validation errors return 422 cleanly
    assert client.post("/api/solve/dataset", json={"method": "TOPSIS", "year": 1999}).status_code == 422
    assert client.post("/api/solve/dataset", json={"method": "TOPSIS", "industry": "NonExistent"}).status_code == 422
    assert (
        client.post(
            "/api/solve/dataset",
            json={"method": "TOPSIS", "weight_source": "custom"},
        ).status_code
        == 422
    )


def test_api_compare_weights():
    criteria = [
        {"name": "Cost", "type": "cost", "weight": 0.5},
        {"name": "Quality", "type": "benefit", "weight": 0.5},
    ]
    alternatives = [
        {"id": "A1", "scores": {"Cost": 10.0, "Quality": 80.0}},
        {"id": "A2", "scores": {"Cost": 20.0, "Quality": 90.0}},
    ]
    weights_ahp = {"Cost": 0.4, "Quality": 0.6}
    weights_fuzzy = {"Cost": 0.3, "Quality": 0.7}

    res = client.post(
        "/api/compare/weights",
        json={
            "criteria": criteria,
            "alternatives": alternatives,
            "weights_ahp": weights_ahp,
            "weights_fuzzy": weights_fuzzy,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert len(data["comparisons"]) == 2
    assert len(data["weights_comparison"]) == 2
    assert "spearman_rho" in data
    assert "kendall_tau" in data
    assert "same_top1" in data


def test_api_solve_workspace_topsis_compare_matches_single_solves():
    """POST /api/solve/topsis-compare ranks with both weight sets exactly as two single TOPSIS solves do."""
    loaded = client.post(
        "/api/generator/load-into-pipeline",
        json={"seed": 42, "tfn_delta": 1, "entity_type": "supplier", "year": 2023, "industry": "Automotive"},
    ).json()
    criteria, alternatives = loaded["criteria"], loaded["alternatives"]
    weights_ahp, weights_fahp = loaded["crisp_weights"], loaded["weights"]
    res = client.post(
        "/api/solve/topsis-compare",
        json={"criteria": criteria, "alternatives": alternatives, "weights_ahp": weights_ahp, "weights_fahp": weights_fahp},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["weight_origin"] == "applied_weights"

    singles = {}
    for key, weights in (("ahp", weights_ahp), ("fahp", weights_fahp)):
        single = client.post("/api/solve", json={"method": "TOPSIS", "criteria": criteria, "alternatives": alternatives, "weights": weights}).json()
        singles[key] = {r["id"]: r for r in single["rankings"]}
        for got, exp in zip(body[f"{key}_rankings"], single["rankings"]):
            assert got["id"] == exp["id"] and got["rank"] == exp["rank"]
            assert got["score"] == pytest.approx(exp["score"], abs=1e-6)

    for row in body["comparison_rows"]:
        for key in ("ahp", "fahp"):
            single = singles[key][row["id"]]
            assert row[f"rank_{key}"] == single["rank"]
            assert row[f"d_plus_{key}"] == pytest.approx(single["intermediates"]["d_plus"], abs=1e-6)
            assert row[f"d_minus_{key}"] == pytest.approx(single["intermediates"]["d_minus"], abs=1e-6)
        assert row["rank_diff"] == row["rank_ahp"] - row["rank_fahp"]
        assert row["score_diff"] == pytest.approx(row["score_fahp"] - row["score_ahp"], abs=1e-5)

    metric = body["context_metrics"][0]
    shifted = sum(r["rank_diff"] != 0 for r in body["comparison_rows"])
    assert metric["rank_changes_count"] == body["summary"]["rank_changes_count"] == shifted
    assert body["summary"]["total_rows"] == len(alternatives) and body["summary"]["num_contexts"] == 1
    assert metric["same_top1"] == (body["ahp_rankings"][0]["id"] == body["fahp_rankings"][0]["id"])
    assert metric["compromise_ahp"] == {} and metric["compromise_fahp"] == {}
    assert -1.0 <= metric["spearman_rho"] <= 1.0 and 0.0 <= metric["top3_overlap"] <= 1.0
    for w_row in body["weight_comparison"]:
        assert w_row["diff"] == pytest.approx(w_row["w_fahp"] - w_row["w_ahp"], abs=1e-5)


def test_api_solve_workspace_fuzzy_topsis_compare_matches_single_solves():
    """POST /api/solve/fuzzy-topsis-compare ranks with both weight sets exactly as two single Fuzzy TOPSIS solves do."""
    loaded = client.post(
        "/api/generator/load-into-pipeline",
        json={"seed": 42, "tfn_delta": 1, "entity_type": "supplier", "year": 2023, "industry": "Automotive"},
    ).json()
    criteria, alternatives = loaded["criteria"], loaded["alternatives"]
    weights_ahp, weights_fahp = loaded["crisp_weights"], loaded["weights"]
    res = client.post(
        "/api/solve/fuzzy-topsis-compare",
        json={"criteria": criteria, "alternatives": alternatives, "weights_ahp": weights_ahp, "weights_fahp": weights_fahp},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["weight_origin"] == "applied_weights"

    singles = {}
    for key, weights in (("ahp", weights_ahp), ("fahp", weights_fahp)):
        single = client.post("/api/solve", json={"method": "FUZZY_TOPSIS", "criteria": criteria, "alternatives": alternatives, "weights": weights}).json()
        singles[key] = {r["id"]: r for r in single["rankings"]}
        for got, exp in zip(body[f"{key}_rankings"], single["rankings"]):
            assert got["id"] == exp["id"] and got["rank"] == exp["rank"]
            assert got["score"] == pytest.approx(exp["score"], abs=1e-6)

    for row in body["comparison_rows"]:
        for key in ("ahp", "fahp"):
            single = singles[key][row["id"]]
            assert row[f"rank_{key}"] == single["rank"]
            assert row[f"d_plus_{key}"] == pytest.approx(single["intermediates"]["d_plus"], abs=1e-6)
            assert row[f"d_minus_{key}"] == pytest.approx(single["intermediates"]["d_minus"], abs=1e-6)
        assert row["rank_diff"] == row["rank_ahp"] - row["rank_fahp"]
        assert row["score_diff"] == pytest.approx(row["score_fahp"] - row["score_ahp"], abs=1e-5)

    metric = body["context_metrics"][0]
    shifted = sum(r["rank_diff"] != 0 for r in body["comparison_rows"])
    assert metric["rank_changes_count"] == body["summary"]["rank_changes_count"] == shifted
    assert body["summary"]["total_rows"] == len(alternatives) and body["summary"]["num_contexts"] == 1
    assert metric["same_top1"] == (body["ahp_rankings"][0]["id"] == body["fahp_rankings"][0]["id"])
    assert -1.0 <= metric["spearman_rho"] <= 1.0 and 0.0 <= metric["top3_overlap"] <= 1.0
    for w_row in body["weight_comparison"]:
        assert w_row["diff"] == pytest.approx(w_row["w_fahp"] - w_row["w_ahp"], abs=1e-5)

    # Verify intermediate matrices are present
    assert "fuzzy_decision_matrix" in body["ahp_intermediates"]
    assert "normalized_matrix" in body["ahp_intermediates"]
    assert "weighted_matrix" in body["ahp_intermediates"]
    assert "fpis" in body["ahp_intermediates"]
    assert "fnis" in body["ahp_intermediates"]


def test_api_solve_workspace_vikor_compare_matches_single_solves():
    """POST /api/solve/vikor-compare derives or uses AHP/FAHP weights and matches single VIKOR solves."""
    demo = client.get("/api/demo-data").json()["supplier_scenario"]
    criteria = demo["criteria"]
    alternatives = demo["alternatives"]
    pairwise = demo["pairwise_matrix"]

    # 1. Derive Crisp AHP & Fuzzy AHP from pairwise_matrix
    cmp_res = client.post(
        "/api/solve/vikor-compare",
        json={
            "criteria": criteria,
            "alternatives": alternatives,
            "vikor_v": 0.5,
            "pairwise_matrix": pairwise,
            "tfn_delta": 1.0,
        },
    )
    assert cmp_res.status_code == 200
    body = cmp_res.json()
    assert body["weight_origin"] == "pairwise_matrix"
    assert len(body["weight_comparison"]) == len(criteria)
    for w_row in body["weight_comparison"]:
        assert w_row["w_ahp"] == pytest.approx(body["weights_ahp"][w_row["criterion"]], abs=1e-6)
        assert w_row["w_fahp"] == pytest.approx(body["weights_fahp"][w_row["criterion"]], abs=1e-6)
        assert w_row["diff"] == pytest.approx(w_row["w_fahp"] - w_row["w_ahp"], abs=1e-5)

    # Confirm AHP & FAHP rankings match individual POST /api/solve calls
    single_ahp = client.post(
        "/api/solve",
        json={
            "method": "VIKOR",
            "criteria": criteria,
            "alternatives": alternatives,
            "weights": body["weights_ahp"],
            "vikor_v": 0.5,
        },
    )
    single_fahp = client.post(
        "/api/solve",
        json={
            "method": "VIKOR",
            "criteria": criteria,
            "alternatives": alternatives,
            "weights": body["weights_fahp"],
            "vikor_v": 0.5,
        },
    )
    assert single_ahp.status_code == 200
    assert single_fahp.status_code == 200

    for got, exp in zip(body["ahp_rankings"], single_ahp.json()["rankings"]):
        assert got["id"] == exp["id"]
        assert got["rank"] == exp["rank"]
        assert got["score"] == pytest.approx(exp["score"], abs=1e-5)

    for got, exp in zip(body["fahp_rankings"], single_fahp.json()["rankings"]):
        assert got["id"] == exp["id"]
        assert got["rank"] == exp["rank"]
        assert got["score"] == pytest.approx(exp["score"], abs=1e-5)

    for row in body["comparison_rows"]:
        assert row["rank_diff"] == row["rank_ahp"] - row["rank_fahp"]
        assert row["score_diff"] == pytest.approx(row["score_fahp"] - row["score_ahp"], abs=1e-5)

    assert body["summary"]["total_rows"] == len(alternatives)
    assert body["summary"]["num_contexts"] == 1
    assert 0.0 <= body["summary"]["same_top1_rate"] <= 1.0
    assert -1.0 <= body["summary"]["mean_spearman_rho"] <= 1.0
    assert -1.0 <= body["summary"]["mean_kendall_tau"] <= 1.0
    ctx_metric = body["context_metrics"][0]
    assert set(ctx_metric["compromise_ahp"].keys()) >= {"dq", "condition_1", "condition_2", "group", "status"}
    assert set(ctx_metric["compromise_fahp"].keys()) >= {"dq", "condition_1", "condition_2", "group", "status"}

    # 2. Explicit weights_ahp and weights_fahp take applied_weights precedence
    explicit_res = client.post(
        "/api/solve/vikor-compare",
        json={
            "criteria": criteria,
            "alternatives": alternatives,
            "vikor_v": 0.6,
            "weights_ahp": body["weights_ahp"],
            "weights_fahp": body["weights_fahp"],
            "pairwise_matrix": pairwise,
        },
    )
    assert explicit_res.status_code == 200
    assert explicit_res.json()["weight_origin"] == "applied_weights"

    # 3. Validation errors return 422
    bad_shape = client.post(
        "/api/solve/vikor-compare",
        json={
            "criteria": criteria,
            "alternatives": alternatives,
            "pairwise_matrix": [[1.0, 1.0], [1.0, 1.0]],
        },
    )
    assert bad_shape.status_code == 422

    bad_weight_key = client.post(
        "/api/solve/vikor-compare",
        json={
            "criteria": criteria,
            "alternatives": alternatives,
            "weights_ahp": {"NonExistentCriterion": 1.0},
        },
    )
    assert bad_weight_key.status_code == 422


def test_api_solve_dataset_vikor_compare_matches_single_and_preserves_isolation():
    """POST /api/solve/dataset/vikor-compare matches single dataset VIKOR runs using average_expert_weights."""
    all_years_cmp = client.post(
        "/api/solve/dataset/vikor-compare",
        json={
            "entity_type": "supplier",
            "seed": 42,
            "year": None,
            "industry": None,
            "scope": "pool_wide",
            "vikor_v": 0.5,
        },
    )
    assert all_years_cmp.status_code == 200
    all_body = all_years_cmp.json()
    assert {r["year"] for r in all_body["ahp_rankings"]} == {2018, 2019, 2020, 2021, 2022, 2023}
    assert all_body["summary"]["num_contexts"] == 6
    assert len(all_body["context_metrics"]) == 6
    assert len(all_body["weight_comparison"]) == len(all_body["criteria"])

    # Compare 2021 isolated call against all-years 2021 slice and individual /api/solve/dataset runs
    yr_cmp = client.post(
        "/api/solve/dataset/vikor-compare",
        json={
            "entity_type": "supplier",
            "seed": 42,
            "year": 2021,
            "industry": None,
            "scope": "pool_wide",
            "vikor_v": 0.5,
        },
    )
    assert yr_cmp.status_code == 200
    yr_body = yr_cmp.json()

    slice_ahp = [r for r in all_body["ahp_rankings"] if r["year"] == 2021]
    slice_fahp = [r for r in all_body["fahp_rankings"] if r["year"] == 2021]
    assert [(r["id"], r["rank"], r["score"]) for r in slice_ahp] == [
        (r["id"], r["rank"], r["score"]) for r in yr_body["ahp_rankings"]
    ]
    assert [(r["id"], r["rank"], r["score"]) for r in slice_fahp] == [
        (r["id"], r["rank"], r["score"]) for r in yr_body["fahp_rankings"]
    ]

    ds_ahp = client.post(
        "/api/solve/dataset",
        json={
            "method": "VIKOR",
            "entity_type": "supplier",
            "seed": 42,
            "year": 2021,
            "industry": None,
            "scope": "pool_wide",
            "weight_source": "crisp_ahp",
            "vikor_v": 0.5,
        },
    ).json()
    ds_fahp = client.post(
        "/api/solve/dataset",
        json={
            "method": "VIKOR",
            "entity_type": "supplier",
            "seed": 42,
            "year": 2021,
            "industry": None,
            "scope": "pool_wide",
            "weight_source": "fuzzy_ahp",
            "vikor_v": 0.5,
        },
    ).json()

    assert [(r["id"], r["rank"], pytest.approx(r["score"], abs=1e-6)) for r in yr_body["ahp_rankings"]] == [
        (r["id"], r["rank"], r["score"]) for r in ds_ahp["rankings"]
    ]
    assert [(r["id"], r["rank"], pytest.approx(r["score"], abs=1e-6)) for r in yr_body["fahp_rankings"]] == [
        (r["id"], r["rank"], r["score"]) for r in ds_fahp["rankings"]
    ]

    for row in yr_body["comparison_rows"]:
        assert row["rank_diff"] == row["rank_ahp"] - row["rank_fahp"]
        assert row["score_diff"] == pytest.approx(row["score_fahp"] - row["score_ahp"], abs=1e-5)

    for w_row in yr_body["weight_comparison"]:
        assert w_row["diff"] == pytest.approx(w_row["w_fahp"] - w_row["w_ahp"], abs=1e-5)

    # Validation errors return 422 cleanly
    assert client.post("/api/solve/dataset/vikor-compare", json={"year": 1999}).status_code == 422
    assert (
        client.post("/api/solve/dataset/vikor-compare", json={"industry": "NonExistent"}).status_code == 422
    )


def test_api_solve_fuzzy_topsis_pipeline():
    """Verify POST /api/solve executes Fuzzy TOPSIS strictly with fuzzy weights and returns step matrices."""
    body = {
        "method": "FUZZY_TOPSIS",
        "criteria": [
            {"name": "Communication", "type": "benefit"},
            {"name": "Knowledge", "type": "benefit"},
            {"name": "Time", "type": "cost"},
        ],
        "weights": {
            "Communication": [5.0, 7.0, 9.0],
            "Knowledge": [7.0, 9.0, 9.0],
            "Time": [3.0, 5.0, 7.0],
        },
        "alternatives": [
            {"id": "Cand1", "scores": {"Communication": 5.0, "Knowledge": 7.0, "Time": 7.0}},
            {"id": "Cand2", "scores": {"Communication": 7.0, "Knowledge": 7.0, "Time": 5.0}},
            {"id": "Cand3", "scores": {"Communication": 8.0, "Knowledge": 5.0, "Time": 3.0}},
            {"id": "Cand4", "scores": {"Communication": 2.0, "Knowledge": 4.0, "Time": 1.0}},
        ],
    }
    res = client.post("/api/solve", json=body)
    assert res.status_code == 200
    data = res.json()
    assert data["method"] == "FUZZY_TOPSIS"
    assert len(data["rankings"]) == 4

    r1 = data["rankings"][0]
    assert "id" in r1
    assert "score" in r1
    assert "rank" in r1
    assert "intermediates" in r1
    assert "d_plus" in r1["intermediates"]
    assert "d_minus" in r1["intermediates"]

    # Step-by-step intermediate matrices are returned in intermediates
    inter = data["intermediates"]
    assert "fuzzy_decision_matrix" in inter
    assert "normalized_matrix" in inter
    assert "weighted_matrix" in inter
    assert "fpis" in inter
    assert "fnis" in inter
    assert "distance_to_fpis" in inter
    assert "distance_to_fnis" in inter

    # Check that FPIS and FNIS cover all 3 criteria with 3-element TFNs
    for c in ["Communication", "Knowledge", "Time"]:
        assert len(inter["fpis"][c]) == 3
        assert len(inter["fnis"][c]) == 3


