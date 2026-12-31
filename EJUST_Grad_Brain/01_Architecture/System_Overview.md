# System Overview

Two-Sided Supplier–Buyer Decision Support System (DSS) for E-JUST graduation project.

- **Phase 1 — Evaluation & Ranking:** AHP, Fuzzy AHP, DEMATEL, TOPSIS, Fuzzy TOPSIS, VIKOR, with qualification gates (`raw < 4.0` fails).
- **Phase 2 — Many-to-Many Stable Matching:** 0–1 Integer Programming (Gurobi) vs. Gale–Shapley baselines.
- **Domain:** 7 industries, years 2018–2023, 9 supplier criteria (S1–S9), 9 buyer criteria (B1–B9).

## Layers
1. `app/core/` — data generator, MCDM solvers, Gurobi runtime, matching package (to be added).
2. `backend/` — FastAPI routers + Pydantic schemas.
3. `frontend/` — React + Vite + TypeScript UI (currently single-role; matching page planned).
4. `scripts/` — generation, validation, pipeline checks.
5. `tests/` — unit/integration tests + frozen Excel validation fixtures (do NOT mutate).

## Generation Rules
- Deterministic multi-stream RNG via `np.random.SeedSequence([seed, STREAMS[stream]])`.
- Current streams: `entities=1, events=2, raw=3, ahp=5, dematel=6, ratings=7, matrix=10`.
- Planned: `STREAMS["matching"] = 11` so matching draws never perturb Phase 1 MCDM outputs.
- Workbook config anchor: keep `tfn_delta` at `Config!$B$2`; put new matching settings below it (row 4+).

## Related
- [[Repo_Map]]
- [[matching_implementation_plan]]
- [[data_generator_cleanup_plan]]
