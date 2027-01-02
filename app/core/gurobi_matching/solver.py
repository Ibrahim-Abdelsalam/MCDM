"""The 0-1 many-to-many stable matching model (C1-C6) solved with Gurobi, with both tie rules."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.core.gurobi_runtime import gp, gurobi_env   # gp is None when gurobipy is not installed

Z_TOL = 1e-7          # two totals closer than this count as equal
MAX_TIED = 50         # stop listing tied matchings after this many


@dataclass
class Market:
    buyers: list[str]
    suppliers: list[str]
    q_b: dict[str, int]
    q_s: dict[str, int]
    u: dict[tuple[str, str], float]      # its keys are the acceptable pairs A
    v: dict[tuple[str, str], float]
    omega: float = 0.5
    w: dict[tuple[str, str], float] = field(init=False)
    buyer_rank: dict[tuple[str, str], int] = field(init=False)     # 1 = buyer's first choice
    supplier_rank: dict[tuple[str, str], int] = field(init=False)  # 1 = supplier's first choice

    def __post_init__(self) -> None:
        if not 0 <= self.omega <= 1:
            raise ValueError(f"omega must be from 0 to 1 (got {self.omega}).")
        if not self.u:
            raise ValueError("There are no acceptable pairs to match.")
        if set(self.u) != set(self.v):
            raise ValueError("u and v must cover the same pairs.")
        for name, scores in (("u", self.u), ("v", self.v)):
            bad = [p for p, x in scores.items() if not 0 < x <= 1]
            if bad:
                raise ValueError(f"{name} must be above 0 and at most 1; check {bad[:3]}.")
        for name, members, places in (("q_b", self.buyers, self.q_b), ("q_s", self.suppliers, self.q_s)):
            bad = [m for m in members if places.get(m) is None or places[m] != int(places[m]) or places[m] < 1]
            if bad:
                raise ValueError(f"{name} must be a whole number of at least 1; check {bad[:3]}.")
        self.w = {p: self.omega * self.u[p] + (1 - self.omega) * self.v[p] for p in self.u}
        # Tie A: own score, then the partner's score for this company, then the partner's ID
        self.buyer_rank, self.supplier_rank = {}, {}
        for b in self.buyers:
            order = sorted((p for p in self.u if p[0] == b), key=lambda p: (-self.u[p], -self.v[p], p[1]))
            self.buyer_rank.update({p: i for i, p in enumerate(order, 1)})
        for s in self.suppliers:
            order = sorted((p for p in self.u if p[1] == s), key=lambda p: (-self.v[p], -self.u[p], p[0]))
            self.supplier_rank.update({p: i for i, p in enumerate(order, 1)})


@dataclass
class Result:
    pairs: list[tuple[str, str]]
    Z: float
    buyer_satisfaction: float
    supplier_satisfaction: float
    other_optimal: list[list[tuple[str, str]]]   # other matchings found with the same Z
    runtime: float
    n_variables: int
    n_constraints: int
    nodes: int
    iterations: int
    gap: float
    problems: list[str]                          # empty when the independent check passes


def check_matching(market: Market, pairs: list[tuple[str, str]]) -> list[str]:
    """Capacity breaches and blocking pairs, worked out without the solver."""
    chosen, problems = set(pairs), []
    held_b = {b: [p for p in chosen if p[0] == b] for b in market.buyers}
    held_s = {s: [p for p in chosen if p[1] == s] for s in market.suppliers}
    problems += [f"{p} is not an acceptable pair" for p in chosen if p not in market.u]
    problems += [f"{b} holds {len(h)} suppliers, more than {market.q_b[b]}" for b, h in held_b.items() if len(h) > market.q_b[b]]
    problems += [f"{s} holds {len(h)} buyers, more than {market.q_s[s]}" for s, h in held_s.items() if len(h) > market.q_s[s]]
    if problems:
        return problems
    for p in market.u:
        if p in chosen:
            continue
        b, s = p
        buyer_full = sum(market.buyer_rank[h] < market.buyer_rank[p] for h in held_b[b]) >= market.q_b[b]
        supplier_full = sum(market.supplier_rank[h] < market.supplier_rank[p] for h in held_s[s]) >= market.q_s[s]
        if not buyer_full and not supplier_full:
            problems.append(f"blocking pair {p}")
    return problems


def build_model(market: Market, env: gp.Env) -> tuple[gp.Model, gp.tupledict]:
    A = sorted(market.u)
    of_buyer: dict[str, list] = {b: [] for b in market.buyers}
    of_supplier: dict[str, list] = {s: [] for s in market.suppliers}
    for p in A:
        of_buyer[p[0]].append(p)
        of_supplier[p[1]].append(p)

    m = gp.Model("stable_matching", env=env)
    x = m.addVars(A, vtype=gp.GRB.BINARY, name="x")    # C6
    y = m.addVars(A, vtype=gp.GRB.BINARY, name="y")
    z = m.addVars(A, vtype=gp.GRB.BINARY, name="z")
    m.setObjective(gp.quicksum(market.w[p] * x[p] for p in A), gp.GRB.MAXIMIZE)
    for b in market.buyers:
        m.addConstr(gp.quicksum(x[p] for p in of_buyer[b]) <= market.q_b[b], name=f"C1[{b}]")
    for s in market.suppliers:
        m.addConstr(gp.quicksum(x[p] for p in of_supplier[s]) <= market.q_s[s], name=f"C2[{s}]")
    for p in A:
        b, s = p
        better_s = gp.quicksum(x[o] for o in of_buyer[b] if market.buyer_rank[o] < market.buyer_rank[p])
        better_b = gp.quicksum(x[o] for o in of_supplier[s] if market.supplier_rank[o] < market.supplier_rank[p])
        m.addConstr(better_s >= market.q_b[b] * y[p], name=f"C3[{b},{s}]")
        m.addConstr(better_b >= market.q_s[s] * z[p], name=f"C4[{b},{s}]")
        m.addConstr(x[p] + y[p] + z[p] >= 1, name=f"C5[{b},{s}]")
    m.update()
    return m, x


def solve(market: Market, *, time_limit: float | None = None, verbose: bool = False) -> Result:
    A = sorted(market.u)
    total = lambda scores, pairs: sum(scores[p] for p in pairs)
    runtime = 0.0
    with gurobi_env(output_flag=int(verbose), time_limit=time_limit) as env:
        m, x = build_model(market, env)
        with m:
            m.Params.MIPGap = m.Params.MIPGapAbs = 0
            m.Params.FeasibilityTol = m.Params.IntFeasTol = m.Params.OptimalityTol = 1e-9
            size = {"n_variables": m.NumVars, "n_constraints": m.NumConstrs}

            def run() -> list[tuple[str, str]] | None:
                nonlocal runtime
                m.optimize()
                runtime += m.Runtime
                if m.Status == gp.GRB.INFEASIBLE:
                    return None
                if m.Status != gp.GRB.OPTIMAL:
                    raise RuntimeError(f"Gurobi stopped without proving the optimum (status {m.Status}).")
                return [p for p in A if x[p].X > 0.5]

            # 1. Best Z
            first = run()
            if first is None:
                raise RuntimeError("Gurobi found no stable matching; one always exists, so check the input.")
            best_z = total(market.w, first)
            size |= {"nodes": int(m.NodeCount), "iterations": int(m.IterCount), "gap": float(m.MIPGap)}
            # 2. Tie B: keep Z, take the highest total buyer satisfaction
            m.addConstr(gp.quicksum(market.w[p] * x[p] for p in A) >= best_z - Z_TOL, name="keep_Z")
            m.setObjective(gp.quicksum(market.u[p] * x[p] for p in A), gp.GRB.MAXIMIZE)
            # 3. Exclude each matching found and solve again, to list the others with the same Z
            found = []
            while len(found) < MAX_TIED and (pairs := run()) is not None:
                found.append(pairs)
                chosen = set(pairs)
                m.addConstr(gp.quicksum(1 - x[p] if p in chosen else x[p] for p in A) >= 1, name=f"exclude_{len(found)}")
    # 4. Equal buyer satisfaction too: the pair list that comes first in ID order
    found = found or [first]
    best_u = max(total(market.u, f) for f in found)
    chosen = min(f for f in found if total(market.u, f) >= best_u - Z_TOL)
    return Result(
        pairs=chosen, Z=total(market.w, chosen), buyer_satisfaction=total(market.u, chosen),
        supplier_satisfaction=total(market.v, chosen), other_optimal=[f for f in found if f != chosen],
        runtime=runtime, **size, problems=check_matching(market, chosen),
    )
