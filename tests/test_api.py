"""Test suite for FastAPI MCDM endpoints validating agreement with direct solver outputs."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_api_health():
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert "TOPSIS" in data["methods"]
    assert "DEMATEL" in data["methods"]


def test_api_weights_ahp_reproduces_textbook():
    """Verify POST /api/weights for AHP matches Methods.tex Section 4.4."""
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
    assert w["Price"] == pytest.approx(0.6038, abs=0.01)
    assert w["Storage"] == pytest.approx(0.1365, abs=0.01)
    assert data["consistency"]["cr"] < 0.10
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
    assert data["weights"]["Price"] == pytest.approx(0.598, abs=0.01)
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
    assert rankings["Mobile 3"][0] == pytest.approx(0.6799, abs=0.01)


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
    assert c1["d"] == pytest.approx(1.2807, abs=0.01)
    assert c1["r"] == pytest.approx(2.3486, abs=0.01)
    assert c1["prominence"] == pytest.approx(3.6293, abs=0.01)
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


def test_api_weight_schemes_and_companies_generate():
    """Verify weight scheme management and synthetic companies generation."""
    # Weight schemes for supplier
    res_schemes = client.get("/api/weight-schemes?entity_type=supplier")
    assert res_schemes.status_code == 200
    schemes = res_schemes.json()["schemes"]
    assert any(s["scheme_name"] == "Equal Weights" for s in schemes)

    # Generate synthetic companies
    res_gen = client.post(
        "/api/companies/generate",
        json={"entity_type": "supplier", "count": 5, "seed": 42, "persist": False},
    )
    assert res_gen.status_code == 200
    gen_data = res_gen.json()
    assert len(gen_data["companies"]) == 5
    assert gen_data["seed_used"] == 42
    assert "Quality Performance" in gen_data["companies"][0]["scores"]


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

