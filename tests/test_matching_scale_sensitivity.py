"""Part C: Slow scale benchmarks and sensitivity analysis reports for the matching model.

Marked with @pytest.mark.slow so normal test runs stay fast:
  Fast suite:  pytest tests/ -m "not slow"
  Slow suite:  pytest -m slow tests/test_matching_scale_sensitivity.py -v -s
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pytest

from app.core.gurobi_matching import inputs as gm_inputs
from app.core.gurobi_matching.solver import Market, solve
from app.core.gurobi_runtime import check_gurobi_status
from app.core.matching import METHODS, yearly_scores
from tests.test_matching_math import independent_check

SCRATCH_DIR = Path("/Users/ibrahim/.gemini/antigravity/brain/c5996103-2ce3-4292-832f-af058b3ec3db/scratch")
SCALE_OUT = SCRATCH_DIR / "matching_scale_results.json"
SENS_OUT = SCRATCH_DIR / "matching_sensitivity_results.json"


def _summarize(market: Market, res) -> dict:
    matched_set = set(res.pairs)
    held = {c for p in res.pairs for c in p}
    n = max(1, len(res.pairs))
    return {
        "Z": round(res.Z, 6),
        "buyer_satisfaction": round(res.buyer_satisfaction, 6),
        "supplier_satisfaction": round(res.supplier_satisfaction, 6),
        "matched_pairs": len(res.pairs),
        "avg_buyer_rank": round(sum(market.buyer_rank[p] for p in res.pairs) / n, 3),
        "avg_supplier_rank": round(sum(market.supplier_rank[p] for p in res.pairs) / n, 3),
        "unmatched_buyers": sum(1 for b in market.buyers if b not in held),
        "unmatched_suppliers": sum(1 for s in market.suppliers if s not in held),
        "other_optimal_count": len(res.other_optimal),
        "_pairs": sorted(matched_set),
    }


@pytest.mark.slow
def test_c1_scale_benchmarks():
    status = check_gurobi_status(verify_large_model=True)
    sizes = [(20, 40), (40, 80), (60, 120)]
    results = []
    rng = np.random.default_rng(42)

    for nb, ns in sizes:
        est_vars = int(round(3 * nb * ns * 0.95))
        if not status.licensed_full and est_vars > 2000:
            results.append({"size": f"{nb}x{ns}", "skipped": True, "reason": f"est {est_vars} vars exceeds 2,000 trial cap"})
            continue

        buyers = [f"B{i + 1:03d}" for i in range(nb)]
        suppliers = [f"S{j + 1:03d}" for j in range(ns)]
        all_pairs = [(b, s) for b in buyers for s in suppliers]
        keep_n = int(round(0.95 * len(all_pairs)))
        keep_idx = rng.choice(len(all_pairs), size=keep_n, replace=False)
        pairs = [all_pairs[i] for i in sorted(keep_idx)]
        u = {p: round(float(rng.uniform(0.05, 1.0)), 6) for p in pairs}
        v = {p: round(float(rng.uniform(0.05, 1.0)), 6) for p in pairs}
        mkt = Market(buyers, suppliers, dict.fromkeys(buyers, 2), dict.fromkeys(suppliers, 2), u, v, omega=0.5)

        t0 = time.perf_counter()
        res = solve(mkt, time_limit=120)
        wall_s = time.perf_counter() - t0
        assert independent_check(mkt, res.pairs)["valid"], f"Scale {nb}x{ns} failed independent check"

        row = {
            "size": f"{nb}x{ns}",
            "skipped": False,
            "acceptable_pairs": len(pairs),
            "n_variables": res.n_variables,
            "n_constraints": res.n_constraints,
            "gurobi_seconds": round(res.runtime, 4),
            "wall_seconds": round(wall_s, 4),
            "nodes": res.nodes,
            "iterations": res.iterations,
            "mip_gap": res.gap,
            "Z": round(res.Z, 6),
            "matched_pairs": len(res.pairs),
        }
        results.append(row)
        print(f"SCALE {nb}x{ns}: vars={res.n_variables} constrs={res.n_constraints} gurobi={res.runtime:.4f}s wall={wall_s:.4f}s gap={res.gap} Z={res.Z:.4f} matched={len(res.pairs)}")

    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    SCALE_OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")


@pytest.mark.slow
def test_c2_sensitivity_report(standard_sheets):
    """Sensitivity report across omega, capacities, terminated share, and ranking methods."""
    year, industry = 2023, "Automotive"
    ys = yearly_scores(standard_sheets, year, industry, n_years=1, weight_source="crisp_ahp")
    buyers, suppliers = list(ys.buyers), list(ys.suppliers)

    def build_mkt(method: str, omega: float, q: int, term_rate: float) -> Market:
        u_arr, v_arr = ys.satisfaction(method, [1])
        all_p = [(b, s) for b in buyers for s in suppliers]
        rng = np.random.default_rng(np.random.SeedSequence([42, gm_inputs.STREAM]))
        n_bar = 0 if term_rate == 0 else max(1, round(term_rate * len(all_p)))
        barred = set(all_p[i] for i in rng.choice(len(all_p), size=n_bar, replace=False)) if n_bar else set()
        u = {(b, s): round(float(u_arr[i, j]), 6) for i, b in enumerate(buyers) for j, s in enumerate(suppliers) if (b, s) not in barred}
        v = {(b, s): round(float(v_arr[i, j]), 6) for i, b in enumerate(buyers) for j, s in enumerate(suppliers) if (b, s) not in barred}
        return Market(buyers, suppliers, dict.fromkeys(buyers, q), dict.fromkeys(suppliers, q), u, v, omega=omega)

    # Baseline: TOPSIS, omega=0.5, q=2, terminated_rate=0.05
    base_mkt = build_mkt("TOPSIS", 0.5, 2, 0.05)
    base_res = solve(base_mkt)
    assert independent_check(base_mkt, base_res.pairs)["valid"]
    base_pairs = set(base_res.pairs)

    def pct_same(pairs: list[tuple[str, str]]) -> float:
        return round(100.0 * len(set(pairs) & base_pairs) / max(1, len(base_pairs)), 1)

    report = {"baseline": {**_summarize(base_mkt, base_res), "pct_same_as_baseline": 100.0}, "omega": [], "capacity": [], "terminated_rate": [], "method": []}
    report["baseline"].pop("_pairs", None)

    for om in [round(0.1 * k, 1) for k in range(11)]:
        mkt = build_mkt("TOPSIS", om, 2, 0.05)
        res = solve(mkt)
        assert independent_check(mkt, res.pairs)["valid"]
        s = _summarize(mkt, res)
        s.pop("_pairs", None)
        report["omega"].append({"omega": om, **s, "pct_same_as_baseline": pct_same(res.pairs)})

    for q in (1, 2, 3, 4, 5):
        mkt = build_mkt("TOPSIS", 0.5, q, 0.05)
        res = solve(mkt)
        assert independent_check(mkt, res.pairs)["valid"]
        s = _summarize(mkt, res)
        s.pop("_pairs", None)
        report["capacity"].append({"q_b_q_s": q, **s, "pct_same_as_baseline": pct_same(res.pairs)})

    for tr in (0.0, 0.05, 0.10, 0.20):
        mkt = build_mkt("TOPSIS", 0.5, 2, tr)
        res = solve(mkt)
        assert independent_check(mkt, res.pairs)["valid"]
        s = _summarize(mkt, res)
        s.pop("_pairs", None)
        report["terminated_rate"].append({"terminated_rate": tr, "acceptable_pairs": len(mkt.u), **s, "pct_same_as_baseline": pct_same(res.pairs)})

    for method in METHODS:
        mkt = build_mkt(method, 0.5, 2, 0.05)
        res = solve(mkt)
        assert independent_check(mkt, res.pairs)["valid"]
        s = _summarize(mkt, res)
        s.pop("_pairs", None)
        report["method"].append({"method": method, **s, "pct_same_as_baseline": pct_same(res.pairs)})

    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    SENS_OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"SENSITIVITY saved to {SENS_OUT}")
