# Gurobi vs. Gale–Shapley

Both algorithms must consume the **same `MatchingInstance`** (`B, S, A, q_b, q_s, u_bs, v_bs`, strict prefs, `S_b+(s)`, `B_s+(b)`) so comparison is strictly apples-to-apples.

| Aspect | 0–1 IP (Gurobi) | Gale–Shapley baseline |
| :--- | :--- | :--- |
| Objective | Max `Z = Σ w_bs x_bs` (combined satisfaction) | Stable matching (no blocking pairs), not utility-maximizing |
| Capacities | `q_b`, `q_s` hard constraints | Deferred-acceptance slot limits |
| Preferences | Full `u_bs, v_bs` + dedicated variables | Strict preference lists sorted with same tie-breaker |
| Stability audit | `verify_stability(instance, matches)` → 0 blocking pairs | Same auditor |
| Solver | `gurobipy` via `gurobi_runtime.py` | Pure Python (supplier-proposing / buyer-proposing) |

## Shared Contract
- `MatchingSolver` interface: `solve(instance, config) -> MatchingResult`.
- `MatchingResult` fields: matches, objective `Z`, capacity fill, blocking-pair count (must be 0), runtime, solver status.
- Shared metrics: `Z`, avg satisfaction, avg rank, capacity fill, runtime.
- Planned endpoints: `GET /api/matching/status`, `POST /api/matching/solve`; UI algorithm dropdown with IP active, GS slots disabled/coming soon; side-by-side comparison later.

## Testing Targets
- Published/worked example: `Z = 1.55`, matched `{(B1,S1),(B1,S2)}`.
- Zero blocking pairs; capacity constraints hold; `ω ∈ {0, 0.5, 1}` sensitivity; deterministic reproducibility.
