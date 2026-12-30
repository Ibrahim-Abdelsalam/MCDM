"""Two ways to a stable many-to-many matching: Gale-Shapley, and the 0-1 model solved with HiGHS (through SciPy)."""

from __future__ import annotations

from typing import Literal

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from app.core.exceptions import OptimizationSolverError

from .market import MatchingInstance, MatchingResult, check_matching


def gale_shapley(instance: MatchingInstance, proposing: Literal["buyers", "suppliers"] = "buyers") -> MatchingResult:
    """Deferred acceptance with places on both sides. The result is stable and is the best stable one for the proposing side."""
    if proposing == "buyers":
        order_rank, answer_rank, acceptable = instance.buyer_rank, instance.supplier_rank.T, instance.acceptable
        places, answer_places = instance.buyer_places, instance.supplier_places
    elif proposing == "suppliers":
        order_rank, answer_rank, acceptable = instance.supplier_rank.T, instance.buyer_rank, instance.acceptable.T
        places, answer_places = instance.supplier_places, instance.buyer_places
    else:
        raise ValueError(f"proposing must be 'buyers' or 'suppliers' (got {proposing!r}).")

    # each proposer's acceptable partners from last to first choice, so pop() gives the next one to ask
    still_to_ask = [[r for r in np.argsort(-ranks, kind="stable") if ok[r]] for ranks, ok in zip(order_rank, acceptable)]
    held: list[list[int]] = [[] for _ in answer_places]
    partners = [0] * len(places)
    waiting = [p for p in range(len(places)) if places[p] > 0]
    while waiting:
        p = waiting.pop()
        while partners[p] < places[p] and still_to_ask[p]:
            r = still_to_ask[p].pop()
            held[r].append(p)
            partners[p] += 1
            if len(held[r]) > answer_places[r]:   # keep the best and turn the least liked one away
                rejected = max(held[r], key=lambda q: answer_rank[r, q])
                held[r].remove(rejected)
                partners[rejected] -= 1
                if rejected != p:
                    waiting.append(rejected)

    matched = np.zeros(acceptable.shape, dtype=bool)
    for r, proposers in enumerate(held):
        matched[proposers, r] = True
    return check_matching(instance, matched if proposing == "buyers" else matched.T, f"Gale-Shapley, {proposing} propose")


def solve_ip(instance: MatchingInstance, *, stable: bool = True, time_limit: float = 60.0) -> MatchingResult:
    """The stable matching with the highest total satisfaction, proven optimal.

    max  sum w x                                   over the acceptable pairs (b, s)
    C1   sum_s x_bs <= q_b                         a buyer's places
    C2   sum_b x_bs <= q_s                         a supplier's places
    C3   sum of x_bt over t that b prefers to s >= q_b y_bs     y = 1 only if b is full with suppliers it prefers
    C4   sum of x_as over a that s prefers to b >= q_s z_bs     z = 1 only if s is full with buyers it prefers
    C5   x_bs + y_bs + z_bs >= 1                   no blocking pair
    C6   x, y, z are 0 or 1

    stable=False leaves out C3-C5, to show what the stability rule costs.
    """
    b, s = np.nonzero(instance.acceptable)
    n = len(b)
    if n == 0:
        return check_matching(instance, np.zeros_like(instance.acceptable), "0-1 model")
    q_b, q_s = np.array(instance.buyer_places), np.array(instance.supplier_places)
    x, y, z = np.arange(n), np.arange(n) + n, np.arange(n) + 2 * n
    n_vars = 3 * n if stable else n
    blocks: list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = []   # row, column, value, lower, upper

    def add(row, column, value, lower, upper) -> None:
        blocks.append((np.asarray(row), np.asarray(column), np.asarray(value, dtype=float), np.asarray(lower, dtype=float), np.asarray(upper, dtype=float)))

    ones, no_lower = np.ones(n), np.full(max(len(q_b), len(q_s), n), -np.inf)
    add(b, x, ones, no_lower[: len(q_b)], q_b)   # C1
    add(s, x, ones, no_lower[: len(q_s)], q_s)   # C2
    if stable:
        no_upper = np.full(n, np.inf)
        for side, rank, places, helper in ((b, instance.buyer_rank[b, s], q_b[b], y), (s, instance.supplier_rank[b, s], q_s[s], z)):   # C3, C4
            pair, preferred = np.nonzero((side[:, None] == side[None, :]) & (rank[None, :] < rank[:, None]))
            add(np.concatenate([pair, x]), np.concatenate([preferred, helper]), np.concatenate([np.ones(len(pair)), -places]), np.zeros(n), no_upper)
        add(np.concatenate([x, x, x]), np.concatenate([x, y, z]), np.ones(3 * n), ones, no_upper)   # C5

    offsets = np.cumsum([0, *(len(block[3]) for block in blocks)])
    matrix = coo_matrix(
        (
            np.concatenate([block[2] for block in blocks]),
            (np.concatenate([block[0] + start for block, start in zip(blocks, offsets)]), np.concatenate([block[1] for block in blocks])),
        ),
        shape=(offsets[-1], n_vars),
    ).tocsr()
    cost = np.zeros(n_vars)
    cost[:n] = -instance.weight[b, s]
    found = milp(
        cost,
        constraints=LinearConstraint(matrix, np.concatenate([block[3] for block in blocks]), np.concatenate([block[4] for block in blocks])),
        integrality=np.ones(n_vars),   # C6
        bounds=Bounds(0, 1),
        options={"mip_rel_gap": 0.0, "time_limit": time_limit},
    )
    if not found.success:   # a stable matching always exists, so this is a time limit or a solver failure
        raise OptimizationSolverError(f"HiGHS did not prove an optimal matching: {found.message}")

    matched = np.zeros_like(instance.acceptable)
    matched[b, s] = found.x[:n] > 0.5
    result = check_matching(instance, matched, "0-1 model" if stable else "0-1 model without the stability rule")
    if stable and not result.is_stable:
        raise OptimizationSolverError(f"HiGHS returned a matching with blocking pairs: {result.blocking}")
    return result
