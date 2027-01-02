"""Run one matching from the request to the stored history entry. Failures are stored too, never raised."""

from __future__ import annotations

import hashlib
import json
import platform
import threading
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import pandas as pd

from app.core.gurobi_runtime import gp   # None when gurobipy is not installed: runs then fail with a clear message

from . import history
from .inputs import build_inputs
from .solver import Market, Result, solve

_LOCK = threading.Lock()   # one run at a time: so that runs do not compete for the Gurobi license


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _environment() -> dict:
    code = "".join((Path(__file__).parent / f"{name}.py").read_text(encoding="utf-8") for name in ("inputs", "solver", "runner"))
    return {"gurobi_version": ".".join(map(str, gp.gurobi.version())) if gp else "not installed", "python_version": platform.python_version(),
            "system": platform.system(), "matching_code_hash": _hash(code)}


def _message(exc: Exception) -> str:
    cause = exc.__cause__ or exc
    if gp and isinstance(cause, gp.GurobiError) and cause.errno == gp.GRB.Error.SIZE_LIMIT_EXCEEDED:
        return "This market is too large for the free Gurobi license (2,000 variables). Choose one industry, or use a full or academic license."
    # an HTTPException from the workbook cache keeps its text in detail
    return str(getattr(exc, "detail", None) or exc) or type(exc).__name__


def _describe(market: Market, result: Result) -> tuple[dict, dict, dict]:
    """The stored result, its quality measures and the solver details."""
    def row(p):
        return {"buyer_id": p[0], "supplier_id": p[1], "u": market.u[p], "v": market.v[p], "w": round(market.w[p], 7),
                "supplier_is_buyers_choice": market.buyer_rank[p], "buyer_is_suppliers_choice": market.supplier_rank[p]}

    pairs, n = [row(p) for p in result.pairs], max(1, len(result.pairs))
    held = {c for p in result.pairs for c in p}
    unmatched_b, unmatched_s = ([c for c in side if c not in held] for side in (market.buyers, market.suppliers))
    stored = {
        "Z": round(result.Z, 6), "buyer_satisfaction": round(result.buyer_satisfaction, 6),
        "supplier_satisfaction": round(result.supplier_satisfaction, 6), "pairs": pairs,
        "unmatched_buyers": unmatched_b, "unmatched_suppliers": unmatched_s,
        "other_optimal_matchings": [[row(p) for p in f] for f in result.other_optimal], "check_problems": result.problems,
    }
    metrics = {
        "acceptable_pairs": len(market.u), "matched_pairs": len(pairs),
        "average_w": round(result.Z / n, 6), "average_u": round(result.buyer_satisfaction / n, 6), "average_v": round(result.supplier_satisfaction / n, 6),
        "average_buyer_choice": round(sum(p["supplier_is_buyers_choice"] for p in pairs) / n, 3),
        "average_supplier_choice": round(sum(p["buyer_is_suppliers_choice"] for p in pairs) / n, 3),
        "buyer_places_filled": round(len(pairs) / sum(market.q_b.values()), 4), "supplier_places_filled": round(len(pairs) / sum(market.q_s.values()), 4),
        "unmatched_buyers": len(unmatched_b), "unmatched_suppliers": len(unmatched_s),
    }
    details = {"solver": "Gurobi", "status": "OPTIMAL", "variables": result.n_variables, "constraints": result.n_constraints,
               "nodes": result.nodes, "simplex_iterations": result.iterations, "mip_gap": result.gap, "gurobi_seconds": round(result.runtime, 4)}
    return stored, metrics, details


def run_matching(request: dict, load_sheets: Callable[[], dict[str, pd.DataFrame]]) -> dict:
    """`request` has the workbook settings, year, industry (or None), omega, and optional uniform q_b/q_s overrides (None uses per-company capacities)."""
    now = datetime.now(timezone.utc)
    run = {
        "schema_version": history.SCHEMA_VERSION, "id": history.new_run_id(now), "created_at": now.isoformat(timespec="seconds"),
        "status": "failed", "request": request, "inputs": None, "input_hash": None, "result": None, "metrics": None,
        "solver": None, "error": None, "environment": _environment(), "timing": {}, "note": "",
    }
    stage, started = "input data", time.perf_counter()
    with _LOCK:
        try:
            inputs = build_inputs(load_sheets(), request["seed"], request["year"], request["industry"])
            run["inputs"], run["input_hash"] = inputs, _hash(json.dumps(inputs, sort_keys=True))
            run["timing"]["input_seconds"] = round(time.perf_counter() - started, 3)
            stage = "settings"
            buyers, suppliers = ([c["entity_id"] for c in inputs[side] if c["qualified"] and c["industry"] in inputs["industries"]] for side in ("buyers", "suppliers"))
            cap_maps: dict[str, dict[str, int]] = {}
            for name, side, members, label in (
                ("q_b", "buyers", buyers, "Most suppliers per buyer"),
                ("q_s", "suppliers", suppliers, "Most buyers per supplier"),
            ):
                override = request.get(name)
                lookup = {c["entity_id"]: int(c["capacity"]) for c in inputs[side]}
                if override is None:
                    cap_maps[name] = {m: lookup[m] for m in sorted(members)}
                elif isinstance(override, dict):
                    for eid, val in override.items():
                        if isinstance(val, bool) or val < 1:
                            raise ValueError(f"{label} for {eid} must be at least 1 (got {val}).")
                    cap_maps[name] = {m: int(override.get(m, lookup[m])) for m in sorted(members)}
                else:
                    if isinstance(override, bool) or override < 1:
                        raise ValueError(f"{label} must be at least 1 (got {override}).")
                    cap_maps[name] = dict.fromkeys(sorted(members), int(override))
            # Stored after computing input_hash so uniform overrides share the same underlying workbook input fingerprint.
            inputs["effective_capacities"] = {"buyer": cap_maps["q_b"], "supplier": cap_maps["q_s"]}
            open_pairs = [p for p in inputs["pairs"] if not p["terminated"]]
            market = Market(
                sorted(buyers), sorted(suppliers), cap_maps["q_b"], cap_maps["q_s"],
                {(p["buyer_id"], p["supplier_id"]): p["u"] for p in open_pairs}, {(p["buyer_id"], p["supplier_id"]): p["v"] for p in open_pairs},
                request["omega"],
            )
            stage, solving = "solver", time.perf_counter()
            result = solve(market, time_limit=60)
            run["timing"]["solve_seconds"] = round(time.perf_counter() - solving, 3)
            run["result"], run["metrics"], run["solver"] = _describe(market, result)
            stage = "stability check"
            if result.problems:
                raise RuntimeError("The answer did not pass the independent check: " + "; ".join(result.problems[:5]))
            run["status"] = "solved"
        except Exception as exc:   # every failure belongs in the history
            run["error"] = {"stage": stage, "type": type(exc).__name__, "message": _message(exc), "traceback": traceback.format_exc()}
    run["timing"]["total_seconds"] = round(time.perf_counter() - started, 3)
    try:
        history.save_run(run)
    except OSError as exc:
        return run | {"history_error": f"The run finished but could not be stored: {exc}"}
    return run
