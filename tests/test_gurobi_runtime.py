"""Verification tests for the managed Gurobi optimization runtime."""

from __future__ import annotations

import os
from pathlib import Path

import gurobipy as gp

from app.core.gurobi_runtime import check_gurobi_status, gurobi_model


def test_gurobi_license_supports_beyond_trial_limit() -> None:
    """Active license should solve >= 2,500 binary variables without hitting trial caps."""
    status = check_gurobi_status(verify_large_model=True)
    assert status.available is True
    assert status.licensed_full is True
    assert status.version is not None and status.version[0] >= 13
    assert status.error is None


def test_gurobi_bipartite_matching_scale_and_no_log_clutter(tmp_path: Path, monkeypatch) -> None:
    """Simulate a 25x100 buyer-supplier MILP and confirm no gurobi.log is written."""
    monkeypatch.chdir(tmp_path)
    n_buyers, n_suppliers = 25, 100

    with gurobi_model("buyer_supplier_smoke") as (model, _env):
        x = model.addVars(n_buyers, n_suppliers, vtype=gp.GRB.BINARY, name="x")
        for i in range(n_buyers):
            model.addConstr(gp.quicksum(x[i, j] for j in range(n_suppliers)) <= 3, name=f"b_{i}")
        for j in range(n_suppliers):
            model.addConstr(gp.quicksum(x[i, j] for i in range(n_buyers)) <= 2, name=f"s_{j}")

        model.setObjective(
            gp.quicksum(((i + 1) * (j + 1)) * x[i, j] for i in range(n_buyers) for j in range(n_suppliers)),
            gp.GRB.MAXIMIZE,
        )
        model.optimize()

        assert model.Status == gp.GRB.OPTIMAL
        assert model.NumVars == 2500
        assert model.NumConstrs == 125
        assert round(model.ObjVal) > 0

    assert not (tmp_path / "gurobi.log").exists()
    assert not Path(os.getcwd(), "gurobi.log").exists()
