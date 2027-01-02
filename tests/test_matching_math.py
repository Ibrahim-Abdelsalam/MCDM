"""Part A: Mathematical verification tests for the 0-1 many-to-many stable matching model.

Tests Model.pdf worked example & Table 3, each constraint C1-C6 individually, an independent
brute-force oracle on 300+ random markets (with ties, unequal capacities, missing pairs,
and varied omega), checker equivalence, Gale-Shapley comparison, structural properties
(Rural Hospitals, input-order invariance, symmetry, omega monotonicity, unique stable set),
Tie A / Tie B / sub-tolerance behavior, edge cases, and input validation.

Does NOT modify any app/ or model code, and never writes to app/data/matching_runs.
"""

from __future__ import annotations

import itertools
import math

import gurobipy as gp
import numpy as np
import pytest

from app.core.gurobi_matching import history, runner
from app.core.gurobi_matching.solver import Market, Z_TOL, build_model, check_matching, solve
from app.core.gurobi_runtime import gurobi_env

# ---------------------------------------------------------------------------
# Independent reference implementations (no Gurobi, no solver.check_matching)
# ---------------------------------------------------------------------------


def independent_ranks(market: Market) -> tuple[dict[tuple[str, str], int], dict[tuple[str, str], int]]:
    """Compute strict Tie-A preference ranks independently of Market.__post_init__."""
    b_rank: dict[tuple[str, str], int] = {}
    s_rank: dict[tuple[str, str], int] = {}
    for b in market.buyers:
        pairs_b = [p for p in market.u if p[0] == b]
        pairs_b.sort(key=lambda p: (-market.u[p], -market.v[p], p[1]))
        for i, p in enumerate(pairs_b, 1):
            b_rank[p] = i
    for s in market.suppliers:
        pairs_s = [p for p in market.u if p[1] == s]
        pairs_s.sort(key=lambda p: (-market.v[p], -market.u[p], p[0]))
        for i, p in enumerate(pairs_s, 1):
            s_rank[p] = i
    return b_rank, s_rank


def independent_check(market: Market, pairs: list[tuple[str, str]]) -> dict:
    """Independent stability and feasibility checker (no Gurobi, no solver.check_matching)."""
    chosen_list = list(pairs)
    chosen = set(chosen_list)
    b_rank, s_rank = independent_ranks(market)

    duplicates = len(chosen_list) - len(chosen)
    unacceptable = sorted(p for p in chosen if p not in market.u)
    buyer_over = {
        b: sum(1 for p in chosen if p[0] == b)
        for b in market.buyers
        if sum(1 for p in chosen if p[0] == b) > market.q_b[b]
    }
    supplier_over = {
        s: sum(1 for p in chosen if p[1] == s)
        for s in market.suppliers
        if sum(1 for p in chosen if p[1] == s) > market.q_s[s]
    }
    blocking: list[tuple[str, str]] = []
    if not unacceptable and not buyer_over and not supplier_over:
        held_b = {b: [p for p in chosen if p[0] == b] for b in market.buyers}
        held_s = {s: [p for p in chosen if p[1] == s] for s in market.suppliers}
        for p in sorted(market.u):
            if p in chosen:
                continue
            b, s = p
            h_b = sum(1 for o in held_b[b] if b_rank[o] < b_rank[p])
            h_s = sum(1 for o in held_s[s] if s_rank[o] < s_rank[p])
            if h_b < market.q_b[b] and h_s < market.q_s[s]:
                blocking.append(p)

    return {
        "valid": (duplicates == 0 and not unacceptable and not buyer_over and not supplier_over and not blocking),
        "duplicates": duplicates,
        "unacceptable": unacceptable,
        "buyer_over": buyer_over,
        "supplier_over": supplier_over,
        "blocking": blocking,
    }


def brute_force_solve(market: Market, tol: float = Z_TOL) -> tuple[list[list[tuple[str, str]]], float, list[list[tuple[str, str]]], list[tuple[str, str]]]:
    """Exhaustive 2^|A| stable-matching oracle using neither Gurobi nor check_matching."""
    pairs_sorted = sorted(market.u)
    b_rank, s_rank = independent_ranks(market)
    stable: list[list[tuple[str, str]]] = []
    for r in range(len(pairs_sorted) + 1):
        for combo in itertools.combinations(pairs_sorted, r):
            chosen = set(combo)
            # Capacity checks (C1, C2)
            ok = True
            held_b: dict[str, list[tuple[str, str]]] = {b: [] for b in market.buyers}
            held_s: dict[str, list[tuple[str, str]]] = {s: [] for s in market.suppliers}
            for p in combo:
                held_b[p[0]].append(p)
                held_s[p[1]].append(p)
                if len(held_b[p[0]]) > market.q_b[p[0]] or len(held_s[p[1]]) > market.q_s[p[1]]:
                    ok = False
                    break
            if not ok:
                continue
            # Pairwise stability check (C3-C5)
            for p in pairs_sorted:
                if p in chosen:
                    continue
                b, s = p
                h_b = sum(1 for o in held_b[b] if b_rank[o] < b_rank[p])
                h_s = sum(1 for o in held_s[s] if s_rank[o] < s_rank[p])
                if h_b < market.q_b[b] and h_s < market.q_s[s]:
                    ok = False
                    break
            if ok:
                stable.append(list(combo))

    assert stable, "Every many-to-many responsive market must have at least one stable matching."
    z_of = lambda m: sum(market.w[p] for p in m)
    u_of = lambda m: sum(market.u[p] for p in m)
    best_z = max(z_of(m) for m in stable)
    optimal = [m for m in stable if z_of(m) >= best_z - tol]
    best_u = max(u_of(m) for m in optimal)
    chosen = min((m for m in optimal if u_of(m) >= best_u - tol), key=lambda m: m)
    return stable, best_z, optimal, chosen


def deferred_acceptance(market: Market, proposer: str = "buyer") -> list[tuple[str, str]]:
    """Many-to-many Gale-Shapley deferred acceptance with strict Tie-A ranks."""
    b_rank, s_rank = independent_ranks(market)
    if proposer == "buyer":
        proposers, receivers = market.buyers, market.suppliers
        q_p, q_r = market.q_b, market.q_s
        prefs_p = {b: sorted((p for p in market.u if p[0] == b), key=lambda p: b_rank[p]) for b in proposers}
        rank_r = s_rank
        recv_of = lambda p: p[1]
    elif proposer == "supplier":
        proposers, receivers = market.suppliers, market.buyers
        q_p, q_r = market.q_s, market.q_b
        prefs_p = {s: sorted((p for p in market.u if p[1] == s), key=lambda p: s_rank[p]) for s in proposers}
        rank_r = b_rank
        recv_of = lambda p: p[0]
    else:
        raise ValueError(f"Unknown proposer: {proposer}")

    next_idx = {p: 0 for p in proposers}
    held_by_r: dict[str, list[tuple[str, str]]] = {r: [] for r in receivers}
    held_count_p = {p: 0 for p in proposers}

    changed = True
    while changed:
        changed = False
        for p in proposers:
            while held_count_p[p] < q_p[p] and next_idx[p] < len(prefs_p[p]):
                pair = prefs_p[p][next_idx[p]]
                next_idx[p] += 1
                r = recv_of(pair)
                candidates = sorted(held_by_r[r] + [pair], key=lambda x: rank_r[x])
                kept = candidates[: q_r[r]]
                rejected = candidates[q_r[r] :]
                held_by_r[r] = kept
                for rej in rejected:
                    if rej == pair:
                        continue
                    rej_p = rej[0] if proposer == "buyer" else rej[1]
                    held_count_p[rej_p] -= 1
                    changed = True
                if pair in kept:
                    held_count_p[p] += 1
                    changed = True

    return sorted(p for pairs in held_by_r.values() for p in pairs)


def _make_market(rows, q_b: dict[str, int], q_s: dict[str, int], omega: float = 0.5) -> Market:
    return Market(
        buyers=sorted(q_b),
        suppliers=sorted(q_s),
        q_b=dict(q_b),
        q_s=dict(q_s),
        u={(b, s): u for b, s, u, _ in rows},
        v={(b, s): v for b, s, _, v in rows},
        omega=omega,
    )


def _pdf_market(omega: float = 0.5) -> Market:
    rows = [
        ("B1", "S1", 0.9, 0.7),
        ("B1", "S2", 0.6, 0.9),
        ("B1", "S3", 0.3, 0.6),
        ("B2", "S1", 0.8, 0.5),
        ("B2", "S2", 0.4, 0.2),
    ]
    return _make_market(rows, {"B1": 2, "B2": 1}, {"S1": 1, "S2": 1, "S3": 1}, omega=omega)


def _generate_random_markets(seed: int, n_markets: int, omegas: tuple[float, ...], max_pairs: int = 12) -> list[Market]:
    rng = np.random.default_rng(seed)
    score_grid = np.array([0.2, 0.4, 0.6, 0.8, 1.0])
    markets: list[Market] = []
    for idx in range(n_markets):
        omega = omegas[idx % len(omegas)]
        nb = int(rng.integers(2, 5))
        ns = int(rng.integers(2, 5))
        buyers = [f"B{i + 1}" for i in range(nb)]
        suppliers = [f"S{j + 1}" for j in range(ns)]
        all_pairs = [(b, s) for b in buyers for s in suppliers]
        density = float(rng.uniform(0.55, 1.0))
        target = min(max_pairs, max(1, round(density * len(all_pairs))))
        chosen_idx = rng.choice(len(all_pairs), size=target, replace=False)
        pairs = [all_pairs[i] for i in sorted(chosen_idx)]
        q_b = {b: int(rng.integers(1, 4)) for b in buyers}
        q_s = {s: int(rng.integers(1, 4)) for s in suppliers}
        # Mix: 40% coarse tie-heavy scores, 30% opposed/cyclic preferences (generates multi-stable & tied-Z markets), 30% continuous
        bucket = idx % 10
        if bucket < 4:
            u = {p: float(rng.choice(score_grid)) for p in pairs}
            v = {p: float(rng.choice(score_grid)) for p in pairs}
        elif bucket < 7:
            # Opposite preferences across buyers & suppliers create genuine stable-matching lattices & Tie B cases
            perm_b = {b: [float(x) for x in np.linspace(0.2, 1.0, max(1, ns))][::-1] for b in buyers}
            u_vals = rng.permutation(score_grid)
            v_vals = rng.permutation(score_grid)
            u = {}
            v = {}
            for p in pairs:
                bi = buyers.index(p[0])
                si = suppliers.index(p[1])
                u[p] = float(u_vals[(bi + si) % len(u_vals)])
                v[p] = float(v_vals[(bi - si) % len(v_vals)])
            if bucket == 6:
                # Mirror symmetric scores to force exact Z ties at omega=0.5
                v = {p: float(1.2 - u[p]) for p in pairs}
        else:
            u = {p: round(float(rng.uniform(0.1, 1.0)), 4) for p in pairs}
            v = {p: round(float(rng.uniform(0.1, 1.0)), 4) for p in pairs}
        markets.append(Market(buyers, suppliers, q_b, q_s, u, v, omega=omega))
    return markets


# ---------------------------------------------------------------------------
# A1. Model.pdf worked example & full Table 3 verification
# ---------------------------------------------------------------------------


def test_a1_pdf_table3_and_rejected_matching():
    m = _pdf_market(omega=0.5)
    r = solve(m)
    assert r.pairs == [("B1", "S1"), ("B1", "S2")]
    assert r.Z == pytest.approx(1.55, abs=1e-9)
    assert r.problems == []
    assert r.other_optimal == []

    # Verify all five rows of Table 3 explicitly
    expected_table3 = [
        # pair, x, h_b(s), q_b, y, h_s(b), q_s
        (("B1", "S1"), 1, 0, 2, 0, 0, 1),
        (("B1", "S2"), 1, 1, 2, 0, 0, 1),
        (("B1", "S3"), 0, 2, 2, 1, 0, 1),
        (("B2", "S1"), 0, 0, 1, 0, 1, 1),
        (("B2", "S2"), 0, 0, 1, 0, 1, 1),
    ]
    chosen = set(r.pairs)
    for pair, exp_x, exp_hb, exp_qb, exp_y, exp_hs, exp_qs in expected_table3:
        b, s = pair
        got_x = int(pair in chosen)
        got_hb = sum(1 for o in chosen if o[0] == b and m.buyer_rank[o] < m.buyer_rank[pair])
        got_hs = sum(1 for o in chosen if o[1] == s and m.supplier_rank[o] < m.supplier_rank[pair])
        got_y = int(got_hb >= m.q_b[b])
        got_z = int(got_hs >= m.q_s[s])
        assert (got_x, got_hb, m.q_b[b], got_y, got_hs, m.q_s[s]) == (
            exp_x, exp_hb, exp_qb, exp_y, exp_hs, exp_qs
        ), f"Table 3 mismatch on {pair}"
        assert got_x + got_y + got_z >= 1

    # Rejected matching {(B1,S1), (B1,S3)} has exact blocking pairs (B1,S2) and (B2,S2)
    rejected = [("B1", "S1"), ("B1", "S3")]
    ind = independent_check(m, rejected)
    assert ind["valid"] is False
    assert set(ind["blocking"]) == {("B1", "S2"), ("B2", "S2")}
    probs = check_matching(m, rejected)
    assert set(probs) == {"blocking pair ('B1', 'S2')", "blocking pair ('B2', 'S2')"}

    # Fixing x to the rejected matching makes the Gurobi model infeasible
    with gurobi_env() as env:
        gm, x = build_model(m, env)
        with gm:
            for p in m.u:
                gm.addConstr(x[p] == (1 if p in rejected else 0))
            gm.optimize()
            assert gm.Status == gp.GRB.INFEASIBLE


# ---------------------------------------------------------------------------
# A2. Each constraint C1-C6 tested individually
# ---------------------------------------------------------------------------


def _fix_and_check_infeasible(market: Market, *, fix_x: set[tuple[str, str]], fix_y: dict | None = None, fix_z: dict | None = None):
    with gurobi_env() as env:
        gm, x = build_model(market, env)
        with gm:
            y = {p: gm.getVarByName(f"y[{p[0]},{p[1]}]") for p in market.u}
            z = {p: gm.getVarByName(f"z[{p[0]},{p[1]}]") for p in market.u}
            for p in market.u:
                gm.addConstr(x[p] == (1 if p in fix_x else 0))
            for p, val in (fix_y or {}).items():
                gm.addConstr(y[p] == val)
            for p, val in (fix_z or {}).items():
                gm.addConstr(z[p] == val)
            gm.optimize()
            return gm.Status


def test_a2_each_constraint_individually():
    # C1 only: buyer B1 exceeds q_b=1 (takes S1, S2), while S1, S2 have q_s=1 (C2-C5 satisfied)
    m_c1 = _make_market(
        [("B1", "S1", 0.9, 0.9), ("B1", "S2", 0.8, 0.8)],
        {"B1": 1},
        {"S1": 1, "S2": 1},
    )
    assert _fix_and_check_infeasible(m_c1, fix_x={("B1", "S1"), ("B1", "S2")}) == gp.GRB.INFEASIBLE

    # C2 only: supplier S1 exceeds q_s=1 (serves B1, B2), while B1, B2 have q_b=1 (C1, C3-C5 satisfied)
    m_c2 = _make_market(
        [("B1", "S1", 0.9, 0.9), ("B2", "S1", 0.8, 0.8)],
        {"B1": 1, "B2": 1},
        {"S1": 1},
    )
    assert _fix_and_check_infeasible(m_c2, fix_x={("B1", "S1"), ("B2", "S1")}) == gp.GRB.INFEASIBLE

    # C3 only: on optimal stable matching of PDF example, B1 is NOT full with partners better than S1 (h_b(S1)=0 < 2)
    m_pdf = _pdf_market()
    opt = {("B1", "S1"), ("B1", "S2")}
    assert _fix_and_check_infeasible(m_pdf, fix_x=opt) == gp.GRB.OPTIMAL
    assert _fix_and_check_infeasible(m_pdf, fix_x=opt, fix_y={("B1", "S1"): 1}) == gp.GRB.INFEASIBLE
    # Also on unmatched pair (B2, S1): B2 holds 0 < 1 better partners, so y[B2,S1]=1 is forbidden
    assert _fix_and_check_infeasible(m_pdf, fix_x=opt, fix_y={("B2", "S1"): 1}) == gp.GRB.INFEASIBLE

    # C4 only: supplier S1 holds 0 < 1 buyers better than B1, so z[B1,S1]=1 is forbidden
    assert _fix_and_check_infeasible(m_pdf, fix_x=opt, fix_z={("B1", "S1"): 1}) == gp.GRB.INFEASIBLE
    # Supplier S3 is empty (h_s(B1)=0 < 1), so z[B1,S3]=1 is forbidden
    assert _fix_and_check_infeasible(m_pdf, fix_x=opt, fix_z={("B1", "S3"): 1}) == gp.GRB.INFEASIBLE

    # C5 only: empty matching on 1x1 market obeys C1-C4 (y=z=0), fails only C5
    m_c5 = _make_market([("B1", "S1", 0.5, 0.5)], {"B1": 1}, {"S1": 1})
    assert _fix_and_check_infeasible(m_c5, fix_x=set(), fix_y={("B1", "S1"): 0}, fix_z={("B1", "S1"): 0}) == gp.GRB.INFEASIBLE

    # C6: all 3|A| variables are strictly binary
    with gurobi_env() as env:
        gm, _x = build_model(m_pdf, env)
        with gm:
            assert gm.NumVars == 3 * len(m_pdf.u)
            assert all(v.VType == gp.GRB.BINARY for v in gm.getVars())


# ---------------------------------------------------------------------------
# A3. Independent brute-force oracle across 300 random markets
# ---------------------------------------------------------------------------


def test_a3_brute_force_oracle_300_markets():
    omegas = (0.0, 0.3, 0.5, 0.7, 1.0)
    markets = _generate_random_markets(seed=20270102, n_markets=260, omegas=omegas)
    # Add 40 structured symmetric markets (equal-Z optimal ties at omega=0.5, genuine Tie B stress test)
    rng = np.random.default_rng(20270103)
    for k in range(40):
        a = round(float(rng.uniform(0.55, 0.95)), 3)
        b = round(float(rng.uniform(0.15, a - 0.05)), 3)
        if k % 2 == 0:
            rows = [
                ("B1", "S1", a, b), ("B2", "S2", a, b),
                ("B1", "S2", b, a), ("B2", "S1", b, a),
            ]
            markets.append(_make_market(rows, {"B1": 1, "B2": 1}, {"S1": 1, "S2": 1}, omega=0.5))
        else:
            # 3x3 Latin-square symmetric tie market
            c = round(float(rng.uniform(0.3, 0.7)), 3)
            rows = [
                ("B1", "S1", a, b), ("B1", "S2", c, c), ("B1", "S3", b, a),
                ("B2", "S1", b, a), ("B2", "S2", a, b), ("B2", "S3", c, c),
                ("B3", "S1", c, c), ("B3", "S2", b, a), ("B3", "S3", a, b),
            ]
            markets.append(_make_market(rows, {"B1": 1, "B2": 1, "B3": 1}, {"S1": 1, "S2": 1, "S3": 1}, omega=0.5))
    assert len(markets) == 300
    multi_tie_seen = 0
    for idx, m in enumerate(markets):
        _stable, bf_z, bf_opt, bf_chosen = brute_force_solve(m, tol=Z_TOL)
        r = solve(m)

        assert r.problems == [], f"Market #{idx}: checker flagged {r.problems}"
        assert independent_check(m, r.pairs)["valid"], f"Market #{idx}: independent check failed"
        assert r.Z == pytest.approx(bf_z, abs=1e-7), f"Market #{idx}: Z mismatch {r.Z} vs {bf_z}"

        got_all = {tuple(sorted(f)) for f in [r.pairs] + r.other_optimal}
        exp_all = {tuple(sorted(f)) for f in bf_opt}
        # Only assert exact full set when oracle has <= MAX_TIED (50) optimal matchings
        if len(exp_all) <= 50:
            assert got_all == exp_all, f"Market #{idx} (omega={m.omega}): tied set mismatch got={len(got_all)} exp={len(exp_all)}"
            assert tuple(sorted(r.pairs)) == tuple(sorted(bf_chosen)), (
                f"Market #{idx} (omega={m.omega}): chosen mismatch got={r.pairs} exp={bf_chosen}"
            )
        if len(exp_all) >= 2:
            multi_tie_seen += 1

    assert multi_tie_seen >= 20, f"Expected substantial tie coverage, only saw {multi_tie_seen} multi-optimal markets"


# ---------------------------------------------------------------------------
# A4. Checker equivalence (solver.check_matching vs independent_check)
# ---------------------------------------------------------------------------


def test_a4_checker_matches_independent_checker():
    m = _pdf_market()
    rng = np.random.default_rng(77)
    all_pairs = sorted(m.u)
    cases: list[list[tuple[str, str]]] = [
        [],
        [("B1", "S1"), ("B1", "S2")],                  # stable
        [("B1", "S1"), ("B1", "S3")],                  # blocking pairs
        [("B1", "S1"), ("B1", "S2"), ("B1", "S3")],    # buyer over-capacity
        [("B1", "S1"), ("B2", "S1")],                  # supplier over-capacity
        [("B2", "S3")],                                # unacceptable pair
    ]
    # Add all 32 subsets of A
    for r in range(len(all_pairs) + 1):
        for combo in itertools.combinations(all_pairs, r):
            cases.append(list(combo))
    # Add random subsets on a second market
    m2 = _generate_random_markets(seed=99, n_markets=1, omegas=(0.5,), max_pairs=8)[0]
    p2 = sorted(m2.u)
    for _ in range(15):
        mask = rng.integers(0, 2, size=len(p2))
        subset = [p2[i] for i in range(len(p2)) if mask[i]]
        got = check_matching(m2, subset)
        exp = independent_check(m2, subset)
        assert (len(got) == 0) == exp["valid"], f"Mismatch on {subset}: got={got}, exp={exp}"
        if not got and not exp["valid"]:
            raise AssertionError("unreachable")
        if exp["blocking"] and not exp["buyer_over"] and not exp["supplier_over"] and not exp["unacceptable"]:
            assert {p for p in got} == {f"blocking pair {b}" for b in exp["blocking"]}

    for subset in cases:
        got = check_matching(m, subset)
        exp = independent_check(m, subset)
        assert (len(got) == 0) == exp["valid"], f"Mismatch on {subset}: got={got}, exp={exp}"
        if exp["blocking"]:
            assert {p for p in got} == {f"blocking pair {b}" for b in exp["blocking"]}


# ---------------------------------------------------------------------------
# A5. Gale-Shapley comparison
# ---------------------------------------------------------------------------


def test_a5_gale_shapley_bounds_and_extremes():
    markets = _generate_random_markets(seed=54321, n_markets=60, omegas=(0.0, 0.25, 0.5, 0.75, 1.0), max_pairs=16)
    for idx, m in enumerate(markets):
        da_b = deferred_acceptance(m, "buyer")
        da_s = deferred_acceptance(m, "supplier")
        assert independent_check(m, da_b)["valid"], f"Market #{idx}: buyer DA unstable"
        assert independent_check(m, da_s)["valid"], f"Market #{idx}: supplier DA unstable"

        r = solve(m)
        z_b = sum(m.w[p] for p in da_b)
        z_s = sum(m.w[p] for p in da_s)
        assert r.Z >= z_b - 1e-9, f"Market #{idx}: IP Z < buyer DA Z"
        assert r.Z >= z_s - 1e-9, f"Market #{idx}: IP Z < supplier DA Z"

        # omega = 1.0 -> optimal total u equals buyer-proposing DA total u
        m_b = Market(m.buyers, m.suppliers, m.q_b, m.q_s, m.u, m.v, omega=1.0)
        r_b = solve(m_b)
        u_da_b = sum(m_b.u[p] for p in da_b)
        assert r_b.buyer_satisfaction == pytest.approx(u_da_b, abs=1e-7), f"Market #{idx}: omega=1 u != buyer DA u"

        # omega = 0.0 -> optimal total v equals supplier-proposing DA total v
        m_s = Market(m.buyers, m.suppliers, m.q_b, m.q_s, m.u, m.v, omega=0.0)
        r_s = solve(m_s)
        v_da_s = sum(m_s.v[p] for p in da_s)
        assert r_s.supplier_satisfaction == pytest.approx(v_da_s, abs=1e-7), f"Market #{idx}: omega=0 v != supplier DA v"


# ---------------------------------------------------------------------------
# A6. Structural properties
# ---------------------------------------------------------------------------


def test_a6_structural_properties():
    rng = np.random.default_rng(314159)
    candidates = _generate_random_markets(seed=2027, n_markets=80, omegas=(0.5,), max_pairs=12)
    # Also inject explicit Latin-square multi-stable markets so Rural Hospitals and omega monotonicity
    # are guaranteed to run on genuine multi-stable lattices (not only unique-stable markets).
    for k in range(8):
        n = 3
        buyers = [f"B{i + 1}" for i in range(n)]
        suppliers = [f"S{j + 1}" for j in range(n)]
        u_grid = np.array([[0.9, 0.6, 0.3], [0.3, 0.9, 0.6], [0.6, 0.3, 0.9]])
        v_grid = np.array([[0.3, 0.9, 0.6], [0.6, 0.3, 0.9], [0.9, 0.6, 0.3]])
        scale = 1.0 - 0.05 * k
        u = {(buyers[i], suppliers[j]): round(float(u_grid[i, j] * scale), 4) for i in range(n) for j in range(n)}
        v = {(buyers[i], suppliers[j]): round(float(v_grid[i, j] * scale), 4) for i in range(n) for j in range(n)}
        candidates.append(Market(buyers, suppliers, {b: 1 for b in buyers}, {s: 1 for s in suppliers}, u, v, omega=0.5))

    multi_stable_checked = 0
    unique_stable_checked = 0
    for m in candidates:
        stable, _bf_z, _bf_opt, _bf_chosen = brute_force_solve(m)

        # 1. Rural Hospitals Theorem: partner counts identical across all stable matchings
        ref_b = {b: sum(1 for p in stable[0] if p[0] == b) for b in m.buyers}
        ref_s = {s: sum(1 for p in stable[0] if p[1] == s) for s in m.suppliers}
        for sm in stable[1:]:
            assert {b: sum(1 for p in sm if p[0] == b) for b in m.buyers} == ref_b
            assert {s: sum(1 for p in sm if p[1] == s) for s in m.suppliers} == ref_s

        # 2. Input-order invariance
        shuf_b = list(m.buyers)
        shuf_s = list(m.suppliers)
        shuf_p = list(m.u.keys())
        rng.shuffle(shuf_b)
        rng.shuffle(shuf_s)
        rng.shuffle(shuf_p)
        m_shuf = Market(
            shuf_b,
            shuf_s,
            {b: m.q_b[b] for b in shuf_b},
            {s: m.q_s[s] for s in shuf_s},
            {p: m.u[p] for p in shuf_p},
            {p: m.v[p] for p in shuf_p},
            omega=m.omega,
        )
        r_orig = solve(m)
        r_shuf = solve(m_shuf)
        assert r_shuf.Z == pytest.approx(r_orig.Z, abs=1e-7)
        assert r_shuf.pairs == r_orig.pairs

        # 3. Buyer-supplier swap symmetry: (b,s)->(s,b), u<->v, q_b<->q_s, omega->1-omega
        m_swap = Market(
            buyers=list(m.suppliers),
            suppliers=list(m.buyers),
            q_b=dict(m.q_s),
            q_s=dict(m.q_b),
            u={(s, b): m.v[(b, s)] for (b, s) in m.u},
            v={(s, b): m.u[(b, s)] for (b, s) in m.v},
            omega=1.0 - m.omega,
        )
        r_swap = solve(m_swap)
        assert r_swap.Z == pytest.approx(r_orig.Z, abs=1e-7)

        # 4. Monotonicity in omega (for markets with >= 2 stable matchings)
        if len(stable) >= 2 and multi_stable_checked < 15:
            prev_u, prev_v = -1.0, math.inf
            for om in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
                rm = solve(Market(m.buyers, m.suppliers, m.q_b, m.q_s, m.u, m.v, omega=om))
                assert rm.buyer_satisfaction >= prev_u - 1e-7
                assert rm.supplier_satisfaction <= prev_v + 1e-7
                prev_u, prev_v = rm.buyer_satisfaction, rm.supplier_satisfaction
            multi_stable_checked += 1

        # 5. Unique stable matching: omega changes Z linearly, pairs stay constant
        if len(stable) == 1 and unique_stable_checked < 10:
            base_pairs = r_orig.pairs
            for om in (0.0, 0.25, 0.5, 0.75, 1.0):
                rm = solve(Market(m.buyers, m.suppliers, m.q_b, m.q_s, m.u, m.v, omega=om))
                assert rm.pairs == base_pairs
                exp_z = om * rm.buyer_satisfaction + (1 - om) * rm.supplier_satisfaction
                assert rm.Z == pytest.approx(exp_z, abs=1e-9)
            unique_stable_checked += 1

    assert multi_stable_checked >= 5
    assert unique_stable_checked >= 5


# ---------------------------------------------------------------------------
# A7. Ties: Tie A, Tie B, combined, and sub-tolerance scores
# ---------------------------------------------------------------------------


def test_a7_tie_a_secondary_partner_score_and_id():
    # Buyer B1 scores S1 and S2 identically (u=0.8), S2 scores B1 higher (v=0.9 vs 0.3).
    # Tie A must put S2 ahead of S1 for B1 -> B1 matches S2 (not S1).
    m = _make_market(
        [("B1", "S1", 0.8, 0.3), ("B1", "S2", 0.8, 0.9)],
        {"B1": 1},
        {"S1": 1, "S2": 1},
    )
    assert m.buyer_rank[("B1", "S2")] == 1
    assert m.buyer_rank[("B1", "S1")] == 2
    r = solve(m)
    assert r.pairs == [("B1", "S2")]

    # Equal u AND equal v -> partner ID ascending (S1 beats S2)
    m_id = _make_market(
        [("B1", "S2", 0.7, 0.7), ("B1", "S1", 0.7, 0.7)],
        {"B1": 1},
        {"S1": 1, "S2": 1},
    )
    assert m_id.buyer_rank[("B1", "S1")] == 1
    assert solve(m_id).pairs == [("B1", "S1")]

    # Symmetric supplier-side Tie A: S1 scores B1 and B2 identically (v=0.8), B2 scores S1 higher (u=0.9 vs 0.4)
    m_sup = _make_market(
        [("B1", "S1", 0.4, 0.8), ("B2", "S1", 0.9, 0.8)],
        {"B1": 1, "B2": 1},
        {"S1": 1},
    )
    assert m_sup.supplier_rank[("B2", "S1")] == 1
    assert solve(m_sup).pairs == [("B2", "S1")]


def test_a7_tie_b_and_combined_ties():
    # Two stable matchings with identical Z=1.40, different total u:
    # M1 = {(B1,S1),(B2,S2)}: u=1.6, v=1.2, Z=1.4
    # M2 = {(B1,S2),(B2,S1)}: u=1.2, v=1.6, Z=1.4
    m = _make_market(
        [("B1", "S1", 0.8, 0.6), ("B2", "S2", 0.8, 0.6), ("B1", "S2", 0.6, 0.8), ("B2", "S1", 0.6, 0.8)],
        {"B1": 1, "B2": 1},
        {"S1": 1, "S2": 1},
    )
    r = solve(m)
    assert r.pairs == [("B1", "S1"), ("B2", "S2")]
    assert r.other_optimal == [[("B1", "S2"), ("B2", "S1")]]

    # Equal Z AND equal total u -> lexicographically first pair list wins
    m_lex = _make_market(
        [("B1", "S1", 0.5, 0.5), ("B2", "S2", 0.5, 0.5), ("B1", "S2", 0.5, 0.5), ("B2", "S1", 0.5, 0.5)],
        {"B1": 1, "B2": 1},
        {"S1": 1, "S2": 1},
    )
    r_lex = solve(m_lex)
    assert r_lex.pairs == [("B1", "S1"), ("B2", "S2")]
    assert r_lex.Z == pytest.approx(1.0)


def test_a7_sub_tolerance_score_difference():
    # Two stable matchings whose Z differs by 5e-8 (strictly positive, but < Z_TOL = 1e-7).
    # True optimum under exact arithmetic is M2 = {(B1,S2),(B2,S1)} (Z = 1.0 + 5e-8, u = 0.8),
    # while M1 = {(B1,S1),(B2,S2)} has slightly LOWER Z = 1.0 but HIGHER u = 1.2.
    # Because solver uses keep_Z >= best_z - Z_TOL (1e-7) and maximizes u, this tests whether
    # sub-Z_TOL differences cause Tie B to override a strictly higher Z.
    m = _make_market(
        [
            ("B1", "S1", 0.6, 0.4),
            ("B2", "S2", 0.6, 0.4),
            ("B1", "S2", 0.4, 0.6 + 5e-8),
            ("B2", "S1", 0.4, 0.6 + 5e-8),
        ],
        {"B1": 1, "B2": 1},
        {"S1": 1, "S2": 1},
        omega=0.5,
    )
    r = solve(m)
    z_m1 = 1.0
    z_m2 = 1.0 + 5e-8
    assert z_m2 > z_m1
    assert r.Z == pytest.approx(z_m2, abs=1e-12), (
        f"Tie B overrode strictly higher Z by using Z_TOL={Z_TOL}: got {r.pairs} (Z={r.Z:.10f}) "
        f"instead of [('B1','S2'),('B2','S1')] (Z={z_m2:.10f})"
    )


# ---------------------------------------------------------------------------
# A8. Edge cases & invalid input rejection
# ---------------------------------------------------------------------------


def test_a8_edge_cases(tmp_path, monkeypatch):
    # 1. No acceptable pairs
    with pytest.raises(ValueError, match="no acceptable pairs"):
        Market(["B1"], ["S1"], {"B1": 1}, {"S1": 1}, {}, {})

    # 2. One buyer, one supplier
    m_1x1 = _make_market([("B1", "S1", 0.4, 0.9)], {"B1": 1}, {"S1": 1})
    r_1x1 = solve(m_1x1)
    assert r_1x1.pairs == [("B1", "S1")] and r_1x1.problems == []

    # 3. Capacity larger than number of partners -> match every acceptable pair
    m_big_q = _make_market(
        [(f"B{i}", f"S{j}", 0.5, 0.5) for i in (1, 2) for j in (1, 2, 3)],
        {"B1": 10, "B2": 10},
        {"S1": 10, "S2": 10, "S3": 10},
    )
    r_big_q = solve(m_big_q)
    assert len(r_big_q.pairs) == 6 and r_big_q.problems == []

    # 4. All scores equal on 3x3 market
    m_eq = _make_market(
        [(f"B{i}", f"S{j}", 0.5, 0.5) for i in (1, 2, 3) for j in (1, 2, 3)],
        {"B1": 1, "B2": 1, "B3": 1},
        {"S1": 1, "S2": 1, "S3": 1},
    )
    r_eq = solve(m_eq)
    assert r_eq.pairs == [("B1", "S1"), ("B2", "S2"), ("B3", "S3")] and r_eq.problems == []

    # 5. Every pair terminated via runner -> status="failed" with clear message
    monkeypatch.setattr(history, "HISTORY_DIR", tmp_path / "runs")
    from app.core.data_generator import generate_sheets
    from app.core.gurobi_matching import inputs as gm_inputs

    sheets = generate_sheets(seed=42)
    def all_terminated(seed, buyers, suppliers):
        return [
            {"industry": "Automotive", "buyer_id": b, "supplier_id": s, "end_year": 2020}
            for b in buyers[buyers.industry == "Automotive"].entity_id
            for s in suppliers[suppliers.industry == "Automotive"].entity_id
        ]
    monkeypatch.setattr(gm_inputs, "_terminated_pairs", all_terminated)
    req = {"seed": 42, "tfn_delta": 1.0, "n_suppliers": 15, "n_buyers": 5, "market_industry": "Automotive", "year": 2023, "industry": "Automotive", "omega": 0.5, "q_b": 2, "q_s": 2}
    res = runner.run_matching(req, lambda: sheets)
    assert res["status"] == "failed"
    assert "no acceptable pairs" in res["error"]["message"].lower()


@pytest.mark.parametrize("bad_omega", [-0.1, 1.1, float("nan"), float("inf"), float("-inf")])
def test_a8_invalid_omega_rejected(bad_omega):
    with pytest.raises(ValueError, match="omega"):
        _make_market([("B1", "S1", 0.5, 0.5)], {"B1": 1}, {"S1": 1}, omega=bad_omega)


@pytest.mark.parametrize("bad_q", [0, -1, 1.5, float("nan")])
def test_a8_invalid_capacity_rejected(bad_q):
    with pytest.raises(ValueError, match="q_b|q_s|whole number"):
        Market(["B1"], ["S1"], {"B1": bad_q}, {"S1": 1}, {("B1", "S1"): 0.5}, {("B1", "S1"): 0.5})


@pytest.mark.parametrize("bad_score", [0.0, -0.5, 1.0001, float("nan"), float("inf")])
def test_a8_invalid_score_rejected(bad_score):
    with pytest.raises(ValueError, match="above 0 and at most 1"):
        Market(["B1"], ["S1"], {"B1": 1}, {"S1": 1}, {("B1", "S1"): bad_score}, {("B1", "S1"): 0.5})
    with pytest.raises(ValueError, match="above 0 and at most 1"):
        Market(["B1"], ["S1"], {"B1": 1}, {"S1": 1}, {("B1", "S1"): 0.5}, {("B1", "S1"): bad_score})


def test_a8_mismatched_u_v_keys_rejected():
    with pytest.raises(ValueError, match="same pairs"):
        Market(["B1"], ["S1", "S2"], {"B1": 1}, {"S1": 1, "S2": 1}, {("B1", "S1"): 0.5}, {("B1", "S2"): 0.5})
