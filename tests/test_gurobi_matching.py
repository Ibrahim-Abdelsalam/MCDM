"""The Gurobi matching model, its API and the run history."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.core import gurobi_runtime
from app.core.gurobi_matching import history, runner
from app.core.gurobi_matching.solver import Market, check_matching, solve
from backend.main import app

client = TestClient(app)
URL = "/api/gurobi-matching"


@pytest.fixture(autouse=True)
def history_dir(tmp_path, monkeypatch):
    """Tests never write to the real history."""
    monkeypatch.setattr(history, "HISTORY_DIR", tmp_path / "runs")
    return tmp_path / "runs"


def market(rows, q_b, q_s):
    return Market(sorted(q_b), sorted(q_s), q_b, q_s, {(b, s): u for b, s, u, _ in rows}, {(b, s): v for b, s, _, v in rows})


def run(**settings):
    response = client.post(f"{URL}/solve", json={"industry": "Automotive", **settings})
    assert response.status_code == 200
    return response.json()


def test_model_pdf_example():
    rows = [("B1", "S1", .9, .7), ("B1", "S2", .6, .9), ("B1", "S3", .3, .6), ("B2", "S1", .8, .5), ("B2", "S2", .4, .2)]
    m = market(rows, {"B1": 2, "B2": 1}, {"S1": 1, "S2": 1, "S3": 1})
    r = solve(m)
    assert r.pairs == [("B1", "S1"), ("B1", "S2")] and r.Z == pytest.approx(1.55) and r.problems == []
    assert len(check_matching(m, [("B1", "S1"), ("B1", "S3")])) == 2


def test_equal_z_prefers_buyers_and_reports_the_other():
    rows = [("B1", "S1", .8, .6), ("B2", "S2", .8, .6), ("B1", "S2", .6, .8), ("B2", "S1", .6, .8)]
    r = solve(market(rows, {"B1": 1, "B2": 1}, {"S1": 1, "S2": 1}))
    assert r.pairs == [("B1", "S1"), ("B2", "S2")] and len(r.other_optimal) == 1


def test_solved_run_is_stored_in_full():
    done = run()
    assert done["status"] == "solved" and done["error"] is None
    assert done == client.get(f"{URL}/history/{done['id']}").json()
    assert done["metrics"]["matched_pairs"] == len(done["result"]["pairs"]) == 10   # default 2 per buyer
    assert sum(done["inputs"]["effective_capacities"]["buyer"].values()) == 10
    custom = run(q_b={"BUY-00001": 3, "BUY-00002": 1})
    b_caps = custom["inputs"]["effective_capacities"]["buyer"]
    assert b_caps["BUY-00001"] == 3 and b_caps["BUY-00002"] == 1
    assert all(b_caps[bid] == 2 for bid in ("BUY-00003", "BUY-00004", "BUY-00005"))
    assert done["inputs"]["pairs"] and done["inputs"]["terminated_pairs"] and len(done["inputs"]["company_weights"]) == 20
    assert done["environment"]["gurobi_version"] and done["solver"]["variables"] == 3 * done["metrics"]["acceptable_pairs"]
    barred = {(p["buyer_id"], p["supplier_id"]) for p in done["inputs"]["pairs"] if p["terminated"]}
    assert barred and not barred & {(p["buyer_id"], p["supplier_id"]) for p in done["result"]["pairs"]}


def test_scores_are_those_of_partner_rankings():
    """The same u and v as the Partner Rankings page shows with AHP weights and only the target year."""
    shown = client.post("/api/matching/scores", json={"year": 2023, "weight_source": "crisp_ahp", "year_weights": [0, 0, 1]}).json()
    u, v = shown["scores"]["TOPSIS"]["u"], shown["scores"]["TOPSIS"]["v"]
    expected = {(b["id"], s["id"]): (u[i][j], v[i][j]) for i, b in enumerate(shown["buyers"]) for j, s in enumerate(shown["suppliers"])}
    assert {(p["buyer_id"], p["supplier_id"]): (p["u"], p["v"]) for p in run()["inputs"]["pairs"]} == expected


def test_workbook_settings_are_used_and_refused_ones_are_stored():
    done = run(industry=None, n_suppliers=40, n_buyers=20, market_industry="All industries")
    assert done["status"] == "solved" and len(done["inputs"]["buyers"]) == 20 and len(done["inputs"]["industries"]) > 1
    failed = run(market_industry="Space")
    assert failed["error"]["stage"] == "input data" and "Space" in failed["error"]["message"]


def test_without_gurobipy_the_run_fails_with_a_clear_message(monkeypatch):
    monkeypatch.setattr(gurobi_runtime, "gp", None)
    monkeypatch.setattr(runner, "gp", None)
    failed = run()
    assert failed["error"]["stage"] == "solver" and "gurobipy is not installed" in failed["error"]["message"]


@pytest.mark.parametrize("settings, stage", [
    ({"year": 2030}, "input data"), ({"industry": "Space"}, "input data"), ({"omega": 1.5}, "settings"), ({"q_b": 0}, "settings"),
])
def test_failed_run_is_stored_with_its_error(settings, stage):
    failed = run(**settings)
    assert failed["status"] == "failed" and failed["error"]["stage"] == stage and failed["error"]["message"]
    listed = client.get(f"{URL}/history").json()["runs"]
    assert [(r["id"], r["status"], r["error_stage"]) for r in listed] == [(failed["id"], "failed", stage)]


def test_solver_error_is_stored(monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("license expired")
    monkeypatch.setattr(runner, "solve", broken)
    failed = run()
    assert failed["error"]["stage"] == "solver" and failed["error"]["message"] == "license expired" and failed["inputs"]["pairs"]


def test_note_export_and_damaged_file(history_dir):
    first, second = run(), run(q_b=3)
    assert client.put(f"{URL}/history/{first['id']}/note", json={"note": " good "}).json()["note"] == "good"
    exported = [json.loads(line) for line in client.get(f"{URL}/history/export").text.splitlines()]
    assert {r["id"]: r["note"] for r in exported} == {first["id"]: "good", second["id"]: ""}
    assert first["input_hash"] == second["input_hash"]
    (history_dir / "broken.json").write_text("{")
    listing = client.get(f"{URL}/history").json()
    assert len(listing["runs"]) == 2 and listing["unreadable_files"] == ["broken.json"]


def test_unknown_run_is_404():
    assert client.get(f"{URL}/history/nope").status_code == 404
    assert client.get(f"{URL}/history/20270101T000000Z-abcdef").status_code == 404


def test_result_survives_a_history_that_cannot_be_written(monkeypatch):
    def full(run):
        raise OSError("disk full")
    monkeypatch.setattr(history, "save_run", full)
    done = run()
    assert done["status"] == "solved" and "disk full" in done["history_error"]
