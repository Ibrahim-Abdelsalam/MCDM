# Matching Model Notes

Source PDF: [[matching_implementation_plan]] (`03_Matching_Layer/matching_implementation_plan.pdf`).

## Implemented in `133ed2b` (analyzed and pulled 2026-12-31)
Remote `origin/MCDM-MATCH` advanced one commit (`133ed2b` "Add company experts and the buyer-supplier matching layer", authored by mohamedshamlyy); local `MCDM-MATCH` was pulled fast-forward to `133ed2b` and is clean. Audit findings: [[Matching_Layer_Audit_2026-12-31]].

- **Data:** default market changed to **15 suppliers / 5 buyers, all Automotive** (was 100/25 across industries); 18 sheets (new `Terminated_Pairs`, 5% of same-industry pairs on `STREAMS["matching"] = 11`); 5 experts per company replacing industry panels; AHP/DEMATEL/Fuzzy TOPSIS judgments regenerated per company/year with company-specific RNG; Fuzzy TOPSIS API now uses workbook ratings instead of hardcoded fake experts.
- **Matching resolution of the 4 open decisions:** (1) pair-specific `u_bs`/`v_bs` from each company's own expert weights + TOPSIS/VIKOR/Fuzzy TOPSIS over 3 years weighted 0.2/0.3/0.5 (no random noise or compatibility term); (2) Terminated pairs refused from `end_year` onward; (3) fixed defaults `q_b = 4`, `q_s = 2`, same-industry only, all qualified pairs acceptable otherwise; (4) only `Terminated_Pairs` persisted as sheet 18, all matching inputs computed in memory.
- **Solvers:** Gale-Shapley (both proposing sides) and 0–1 IP C1–C6 solved by **SciPy/HiGHS `milp`**, not Gurobi (`gurobi_runtime.py` unused by matching); separate `blocking_pairs` check. Tests include worked examples (Z=1.55, Z=5.10), brute-force comparison on 240 random markets, and 100+25 solver market.
- **API/UI:** `/api/matching/industries|scores|solve|judgments`, new `MatchingPage` with editable places, Terminated pairs, year weights and expert judgments (browser-local); `Judged by` selector added to Weights, DEMATEL, Ranking, Compare.
- **Guardrail/impact flags:** deviates from AGENTS plan by using HiGHS instead of Gurobi; changes default workbook (15/5 Automotive, 18 sheets, filename), updates old seed-42 tests (including Consumer Goods assumptions), and changes generated values for existing seeds because expert RNG is now per company.
- **Audit verdict (2026-12-31):** IP C1–C6, Gale–Shapley and the shared blocking-pair checker are mathematically consistent with the proposed model; matching tests **46 passed, 1 warning** after follow-up fixes (full suite **673 passed, 5 xfailed**). Non-blocking issues and interpretation notes (partial-failure result handling, loose market validation, `possible_pairs` label, failed-gate semantics, minimum 2 companies, default attrition 0, stale AGENTS) are recorded in [[Matching_Layer_Audit_2026-12-31]].
- **Follow-up fixes applied (2026-12-31):** independent 0–1 solves (`model_error` / `no_stability_error`), solve history in `app/data/matching_history.jsonl` + `GET /api/matching/history`, `total_pairs` / `acceptable_pairs`, canonical last-wins judgment edits. Deferred-must-solve #6: `workbookKey`/`tfn_delta` comment and `TerminatedPairsEditor` filter. #2/#5 await user decision.

## Planned Additions to `data_generator.py`
New isolated stream: **`STREAMS["matching"] = 11`**.
- `generate_capacities(seed, suppliers, buyers)` → buyer `q_b`, supplier `q_s` quotas scaled by company size (`BUYER_CAPACITY_BY_SIZE`, `SUPPLIER_CAPACITY_BY_SIZE`).
- `generate_acceptable_pairs(seed, suppliers, buyers, qualification, year, industry=None)` → `A ⊆ B × S` from qualified/active entities, excluding Terminated pairs; includes `is_acceptable`, exclusion reason.
- `build_satisfaction_matrices(buyer_scores, supplier_scores, acceptable_pairs, seed=None)` → `u_bs, v_bs ∈ (0,1]`, pairwise variation + deterministic lexicographic tie-breaking.
- `build_matching_instance(sheets, year, mcdm_method, omega=0.5, industry=None)` → frozen `MatchingInstance` containing `B, S, A, u_bs, v_bs, w_bs, q_b, q_s`, strict preference orders, `S_b+(s)`, `B_s+(b)`.
- Matching runs **per single year T**.

## Validation Rules
- Eligibility: `|B| ≥ 1`, `|S| ≥ 1`, `|A| ≥ 1`; every pair in `A` is qualified, active in year T, not Terminated.
- Scores: finite, `u_bs, v_bs ∈ (0,1]`; `ω ∈ [0,1]`; strict rankings guaranteed.
- Capacity sanity: integer `q_b, q_s ≥ 1`; effective quotas capped at degree (warn if over-provisioned; matching is `≤ q_b`).

## IP Formulation (Gurobi)
Binaries `x_bs, y_bs, z_bs ∈ {0,1}` for each `(b,s) ∈ A` (`3|A|` vars).

- **Objective:** `max Z = Σ_{(b,s)∈A} w_bs x_bs`, where `w_bs = ω u_bs + (1−ω) v_bs`.
- **C1–C2 Capacities:** `Σ_s x_bs ≤ q_b`; `Σ_b x_bs ≤ q_s`.
- **C3–C4 Fullness switches:** `Σ_{s′ ∈ S_b+(s)} x_{bs′} ≥ q_b y_bs`; `Σ_{b′ ∈ B_s+(b)} x_{b′s} ≥ q_s z_bs`.
- **C5 Stability (no blocking pairs):** `x_bs + y_bs + z_bs ≥ 1` for all `(b,s) ∈ A`.
- **C6:** integrality.

Solver uses `app/core/gurobi_runtime.py` (`gurobi_model`). Wrap behind `MatchingSolver.solve(instance, config) -> MatchingResult` in `app/core/matching/`, plus shared `verify_stability(instance, matches)` audit. Worked example test expects `Z = 1.55`, matched `{(B1,S1),(B1,S2)}`.

## Open Decisions (resolve before coding)
1. Pair-specific `(u_bs, v_bs)` formula vs. pure 1-D MCDM scores (1-D makes everyone share rankings → IP = GS trivially).
2. Exclusion rule for Terminated pairs now that `Relationships` sheet is gone (fixed random rate e.g. 5%, cross-industry exclusion, or editable list).
3. Default `q_b, q_s` ranges per company size and same- vs. cross-industry scope.
4. Store matching inputs as Excel sheets (17 → 19) or compute on the fly in memory.

## 4×4 Example Incremental Trace (verified 2026-12-30, Gurobi 14.0.0)

Source: `Matching_Model_with_4x4_Example.pdf` (all 16 pairs acceptable, `q_b = q_s = 2`, `ω = 0.5`). Solved via `app/core/gurobi_runtime.py`; constraint order C1 → C2 → C3 → C4 → C5 with C6 binary held throughout.

| Step | Active | Z | x-feasible / 65,536 | Full (x,y,z) feasible | Gurobi nodes / simplex iters |
| :--- | :--- | ---: | ---: | ---: | :--- |
| S0 | none | 9.15 | 65,536 | 2^48 = 2.81e14 | 0 / 0 |
| S1 | C1 | 5.65 | 14,641 | 6.29e13 | 1 / 0 |
| S2 | C1–C2 | 5.30 | 7,343 | 3.15e13 | 1 / 7 |
| S3 | +C3 | 5.30 | 7,343 | 1.56e9 | 1 / 7 |
| S4 | +C4 | 5.30 | 7,343 | 94,876 | 1 / 7 |
| S5 | +C5 | 5.10 | 2 stable (of 7,343) | 12 | 0 / 0 (presolve); 1 / 13 with Presolve=0 |

- Final stable matching: `B1→{S1,S2}`, `B2→{S3,S4}`, `B3→{S3,S4}`, `B4→{S1,S2}`, `Z = 5.10` (matches PDF). 2 stable x-matchings total (other Z=4.95).
- `y,z` certificates not unique: solver returned `y=1` for `(B1,S3),(B1,S4),(B3,S2),(B4,S4)` and `z=1` for `(B2,S1),(B2,S2),(B3,S1),(B4,S3)`; 12 feasible full assignments across 2 stable x patterns.
- Evidence against brute-force: Gurobi presolve reduced S2–S4 to 8 rows/16 cols and S5 to 0 rows/0 cols; root LP at S2 `Z=5.30` in 7 simplex iterations; even with presolve off S5 solved at 1 root node/13 simplex iterations. Brute force (65,536 x masks) independently confirmed 7,343 capacity-feasible and 2 stable matchings.

## Risks
- Degenerate/identical preferences.
- Scale: 500 suppliers × 200 buyers → `3|A|` up to ~300,000 binaries; need industry scoping or top-k pruning for interactive UI.
- Gurobi license limit (2,000 vars on trial) → keep tests small or add HiGHS fallback.
- See [[Gurobi_vs_GaleShapley]] and [[Quirks_Checklist]] item 13.
