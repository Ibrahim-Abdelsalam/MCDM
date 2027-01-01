# Matching Model Notes

Source PDF: [[matching_implementation_plan]] (`03_Matching_Layer/matching_implementation_plan.pdf`).

## Current repo after peer rollback (verified 2027-01-01, `86d0a2e` + `e342acc`)
- `app/core/matching/scores.py` remains for Partner Rankings: `yearly_scores` + `satisfaction` compute `u`/`v` with **1 expert per organization** and company-level AHP/Fuzzy AHP weights and ratings (20 experts for 15 suppliers + 5 buyers).
- No solver layer: `market.py`, `solvers.py`, `/api/matching/solve`, `Terminated_Pairs`, matching history, and Solver History UI are absent. `17` sheets / `7` RNG streams preserved. This corrects the earlier note that Phase 1 experts were industry-level: current `MCDM-MATCH` has company-level experts; the industry-level caveat applies only to pre-`133ed2b` code.

## Implemented in `133ed2b` (analyzed and pulled 2026-12-31)
Remote `origin/MCDM-MATCH` advanced one commit (`133ed2b` "Add company experts and the buyer-supplier matching layer", authored by mohamedshamlyy); local `MCDM-MATCH` was pulled fast-forward to `133ed2b` and is clean. Audit findings: [[Matching_Layer_Audit_2026-12-31]].

- **Data:** default market changed to **15 suppliers / 5 buyers, all Automotive** (was 100/25 across industries); 18 sheets (new `Terminated_Pairs`, 5% of same-industry pairs on `STREAMS["matching"] = 11`); 5 experts per company replacing industry panels; AHP/DEMATEL/Fuzzy TOPSIS judgments regenerated per company/year with company-specific RNG; Fuzzy TOPSIS API now uses workbook ratings instead of hardcoded fake experts.
- **Matching resolution of the 4 open decisions:** (1) pair-specific `u_bs`/`v_bs` from each company's own expert weights + TOPSIS/VIKOR/Fuzzy TOPSIS over 3 years weighted 0.2/0.3/0.5 (no random noise or compatibility term); (2) Terminated pairs refused from `end_year` onward; (3) fixed defaults `q_b = 4`, `q_s = 2`, same-industry only, all qualified pairs acceptable otherwise; (4) only `Terminated_Pairs` persisted as sheet 18, all matching inputs computed in memory.
- **Solvers:** Gale-Shapley (both proposing sides) and 0–1 IP C1–C6 solved by **SciPy/HiGHS `milp`**, not Gurobi (`gurobi_runtime.py` unused by matching); separate `blocking_pairs` check. Tests include worked examples (Z=1.55, Z=5.10), brute-force comparison on 240 random markets, and 100+25 solver market.
- **API/UI:** `/api/matching/industries|scores|solve|judgments`, new `MatchingPage` with editable places, Terminated pairs, year weights and expert judgments (browser-local); `Judged by` selector added to Weights, DEMATEL, Ranking, Compare.
- **Guardrail/impact flags:** deviates from AGENTS plan by using HiGHS instead of Gurobi; changes default workbook (15/5 Automotive, 18 sheets, filename), updates old seed-42 tests (including Consumer Goods assumptions), and changes generated values for existing seeds because expert RNG is now per company.
- **Audit verdict (2026-12-31):** IP C1–C6, Gale–Shapley and the shared blocking-pair checker are mathematically consistent with the proposed model; matching tests **46 passed, 1 warning** after follow-up fixes (full suite **673 passed, 5 xfailed**). Non-blocking issues and interpretation notes (partial-failure result handling, loose market validation, `possible_pairs` label, failed-gate semantics, minimum 2 companies, default attrition 0, stale AGENTS) are recorded in [[Matching_Layer_Audit_2026-12-31]].
- **Follow-up fixes applied (2026-12-31):** independent 0–1 solves (`model_error` / `no_stability_error`), solve history in `app/data/matching_history.jsonl` + `GET /api/matching/history`, `total_pairs` / `acceptable_pairs`, canonical last-wins judgment edits. Deferred-must-solve #6: `workbookKey`/`tfn_delta` comment and `TerminatedPairsEditor` filter. #2/#5 await user decision.

## Replan input contract — treat matching layer as absent (2026-12-31)

Decision: while the peer cleans commit `133ed2b`, replan the matching layer from scratch and do not rely on existing matching modules, router, UI, `MatchingInstance`, `Terminated_Pairs` staying in place, or the earlier 15/5/18-sheet decisions. Only Phase 1 data/MCDM pieces that survive cleaning are assumed available.

Editable open-decisions note: [[Matching_Replan_Open_Decisions]]. LaTeX summary: repo-root `matching_input_parameters.tex`. Phase 1 caveat: pre-`133ed2b` `Experts`/AHP/Fuzzy TOPSIS data are **industry-level panels**, not company-specific weight panels; company-level experts were added in `133ed2b` and are not assumed to survive cleanup. See decisions 5–6 in the open-decisions note.

### Core model parameters and sources

| Parameter | Meaning | Source / where it will exist | New or existing? |
| :--- | :--- | :--- | :--- |
| `year` `T` | Matching year | User selector / API request; data years from existing `Config`/generator | New matching setting; existing data |
| `industry` / market scope | Same-industry market filter | Existing `Buyers.industry` + `Suppliers.industry`; UI selector/API | Existing data; new selector |
| `B` | Eligible buyers | Filter `Buyers` to industry and active in `T`, joined to `Qualification` with `is_qualified=True` in `T` | Derived from existing sheets |
| `S` | Eligible suppliers | Filter `Suppliers` same way | Derived from existing sheets |
| `A` | Acceptable pairs `A ⊆ B×S` | Rule: same industry, both eligible, not refused/terminated; if kept, `Terminated_Pairs(buyer_id, supplier_id, end_year)` with `end_year <= T` excluded. Optional explicit `Matching_Acceptable_Pairs` if pair-level control is needed | Existing eligibility data + new terminated/acceptability input/rule |
| `q_b` | Buyer places (integer ≥ 0) | New `Matching_Capacities(entity_id, entity_type, places)` sheet, or generated from existing `Buyers.company_size` + new capacity mapping + `seed` via `STREAMS["matching"]=11`; UI/API overrides | New matching input |
| `q_s` | Supplier places (integer ≥ 0) | Same for `Suppliers` | New matching input |
| `u_bs` | Buyer satisfaction with supplier, `(0,1]` | Derived by selected MCDM method from existing `Supplier_Ratings`, `Criteria` (supplier criteria), buyer-side weights in `AHP_Weights`/`AHP_Weights_Avg` (rows with `entity_type=supplier`; industry-level in Phase 1, not buyer-company-specific), and `Fuzzy_TOPSIS_Ratings` for Fuzzy TOPSIS; aggregated over scored years with year weights and clipped above 0 | Derived from existing Phase 1 data + new matching settings |
| `v_bs` | Supplier satisfaction with buyer, `(0,1]` | Derived symmetrically from existing `Buyer_Ratings`, buyer criteria, supplier-side weights (`entity_type=buyer`; industry-level in Phase 1), and fuzzy ratings | Derived from existing Phase 1 data + new matching settings; company-specific weights would be new |
| `omega` `ω` | Weight of buyers' side in `Z`, `[0,1]` | New matching setting (UI/API/config), default 0.5 | New matching setting |
| `w_bs` | `ω u_bs + (1−ω) v_bs` | Derived in builder | Derived, never stored as source |
| Strict preferences / ranks | Order of acceptable partners by `u` and `v`, plus tie-break rule | Derived from `u`/`v`; new config string for deterministic tie-break (e.g. entity ID ascending) | Derived + new policy setting |
| `S_b+(s)`, `B_s+(b)` | Strictly preferred acceptable partners | Derived from ranks and `A` | Derived |
| `x_bs, y_bs, z_bs` | Match and fullness binary variables | Solver variables, not data inputs | Internal model variables |
| Solver choice / limits | Engine (e.g. HiGHS or Gurobi through `gurobi_runtime.py`), time limit, MIP gap | New matching run setting/API, not mathematical input | New execution setting |

### Existing Phase 1 data to reuse (no duplication)
- Company universe/attributes: `Buyers`, `Suppliers` (`entity_id`, `industry`, `country`, `company_size`, `active_status`, `deactivation_year`).
- Eligibility: `Qualification` (`is_qualified` by entity/year), generated from `Supplier_Ratings`/`Buyer_Ratings` gated criteria in `Criteria`.
- Criteria directions/gates: `Criteria`; `Config` (`seed`, `tfn_delta`).
- Ratings and expert data: `Supplier_Ratings`, `Buyer_Ratings`, `Experts`, `AHP_Weights`, `AHP_Weights_Avg`, `AHP_Pairwise`, `Fuzzy_TOPSIS_Scale`, `Fuzzy_TOPSIS_Ratings`; existing `app/core/` TOPSIS/VIKOR/Fuzzy TOPSIS/AHP/Fuzzy AHP solvers.
- If `Terminated_Pairs` survives cleanup use it; otherwise add it (or an equivalent refusal rule/table) as a new matching input.

### New matching preprocessing settings needed to turn Phase 1 data into `u_bs`, `v_bs`
- `method`: `TOPSIS` / `VIKOR` / `FUZZY_TOPSIS`.
- `weight_source`: `fuzzy_ahp` / `crisp_ahp`.
- `scored_years` / `year_weights`: if single-year, only `T` with weight 1; if multi-year, explicit list (current implementation used `T-2, T-1, T` with `0.2/0.3/0.5`, but that is not assumed after cleanup).
- Method parameter: VIKOR strategy weight `v` (existing Phase 1 parameter; expose in matching settings if VIKOR is used).
- `score_floor` / normalization rule: new small positive epsilon or clipping rule to guarantee `u_bs, v_bs ∈ (0,1]`.
- `acceptability_rule`: default all eligible same-industry pairs except refused/terminated; thresholds would add new `min_u`/`min_v` parameters only if chosen.
- `tie_break`: deterministic ordering for equal scores; required for C3/C4 and Gale–Shapley comparison.

### Recommended persistence vs derivation
- Persist only source-like matching inputs: `Matching_Capacities` (or placed on company sheets), optional `Terminated_Pairs`/acceptable pairs, and a `Matching_Settings`/`Config` block for defaults (`method`, `weight_source`, `year_weights`, `omega`, default places, tie-break, score floor).
- Derive `B, S, A, u_bs, v_bs, w_bs`, strict ranks, `S_b+(s)`, `B_s+(b)` in a single `build_matching_instance(...)` builder; save a request snapshot/hash with each solve for reproducibility, not a duplicate source table.
- If MCDM-derived satisfaction is not used, then add explicit new `Buyer_Satisfaction(buyer_id, supplier_id, year?)` and `Supplier_Satisfaction(...)` tables; otherwise no new `u/v` table is needed.
- New generation, if capacities/terminated pairs are synthetic, must use isolated `STREAMS["matching"] = 11` and existing `Config.seed`.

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

### Three-stage lexicographic tie handling (R8-2 CONFIRMED 2027-01-01)

- **Stage 1:** `max Z = Σ_{(b,s)∈A} w_bs x_bs` subject to C1–C6 → `Z*`.
- **Stage 2:** add `Z = Z*` (numerical tolerance documented); `max M = Σ x_bs` → `M*`.
- **Stage 3:** keep `Z = Z*, M = M*`; add `m_b, m_s ∈ {0,1}` for every company with `m_b ≥ x_bs`, `m_b ≤ Σ_{s:(b,s)∈A} x_bs`, `m_s ≥ x_bs`, `m_s ≤ Σ_{b:(b,s)∈A} x_bs`; `max D = Σ_b m_b + Σ_s m_s` → `D*`.
- New `m_b, m_s` indicators count each matched company once and must not reuse the pair-level fullness switches `y_bs, z_bs`. All original constraints remain enforced. If still tied after Stage 3, report tie diagnostics and use a documented canonical last-resort rule only for reproducible output.
- Detailed system-generated worked example requirement: [[Matching_Worked_Example_Plan]] (user requested 2027-01-01).

## Open Decisions (resolve before coding)

> Superseded for the replan by [[Matching_Replan_Open_Decisions]] (2026-12-31). The list below is the original pre-implementation plan.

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
