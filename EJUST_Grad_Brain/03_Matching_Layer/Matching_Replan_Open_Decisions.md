---
title: Matching Replan Open Decisions (2026-12-31)
tags: [matching, replan, open-decisions, todo]
updated: 2027-01-02
---

# Matching Replan Open Decisions (2026-12-31)

> [!warning] Editable note — revisit before coding
> These decisions assume the matching layer from `133ed2b` is absent and we rebuild from Phase 1 only. Fill in each answer/date below before implementing. Companion LaTeX document: repo-root `matching_input_parameters.tex`; parameter tables: [[Matching_Model_Notes#Replan input contract — treat matching layer as absent (2026-12-31)]].
>
> **Current repo check (2027-01-01, `MCDM-MATCH` at `86d0a2e` + `e342acc`):** after the peer rollback (`34bebe5`), `Experts` has **1 expert per organization** and `AHP_Weights` / `Fuzzy_TOPSIS_Ratings` are **company-level**, so `app/core/matching/scores.py` computes pair-specific `u` and `v` for Partner Rankings using each company's own expert weights. The solver layer (`market.py`, `solvers.py`, `/api/matching/solve`, `Terminated_Pairs`) is absent. The earlier "Phase 1 experts are industry-level" caveat applies only to pre-`133ed2b` code if cleanup reverts further.

## Status checklist

| # | Decision | Status | Answer / date |
| :--- | :--- | :--- | :--- |
| 1 | Single-year or multi-year satisfaction, and missing-year handling | ANSWERED 2027-01-01 | C + C2: configurable multi-year window + weights; average only qualified years with renormalised weights (no zero-fill) |
| 2 | Capacities: explicit sheet, generated from company size, or fixed defaults; meaning of a place | ANSWERED 2027-01-01 | Generated per company, independent of `company_size`; column on `Buyers`/`Suppliers`; buyers uniform `{2,3,4,5}`, suppliers uniform `{1,2,3,4}` via `STREAMS["matching"] = 11`; place = max simultaneous partners |
| 3 | Exact acceptability rule (all eligible except terminated, thresholds, or explicit list) | PARTIAL 2027-01-01 | **C explicit mutual consent (G1 random mutual, default `p=0.85`, configurable; stream 11) + O3a scoring**; dedicated 18th sheet `Matching_Acceptable_Pairs`; primary = consent only, thresholds as planned sensitivity; **low-degree = L2 error with dynamic actionable edit message**; consent sheet = standing pair-level table with five columns (R3 confirmed) |
| 4 | Does `Terminated_Pairs` survive cleanup, and permanent ban vs cooldown | ANSWERED 2027-01-01 | A: leave `Terminated_Pairs` out; no termination table (total 18 sheets once `Matching_Acceptable_Pairs` is added) |
| 5 | Phase 1 industry-level scores vs new company/pair-specific satisfaction | ANSWERED 2027-01-01 | A: use current company-level pair-specific scores as-is |
| 6 | Which preprocessing settings are fixed vs user-selectable | PARTIAL 2027-01-01 | All 3 methods kept for comparison and matching solved separately for all 3 (confirmed R4); `weight_source` selectable default `fuzzy_ahp`; VIKOR `v` default 0.5; `omega` default 0.5; floor 1e-4; time window default 3 years `[0.2,0.3,0.5]`, selectable 1–3 (confirmed R6); Gurobi→HiGHS fallback with distinct MODEL_INFEASIBLE vs SOLVER_ERROR messages (confirmed R9); same-industry fixed; remaining: P7 input basis (R5), settings location (R7), tie-break confirmation (R8), consent year scope/columns (R3) |

## Decisions to resolve

### 1. Single-year or multi-year satisfaction?
- **Options:** (A) matching year `T` only, weight 1; (B) explicit multi-year `scored_years` + `year_weights` (e.g. `T-2, T-1, T` with `0.2/0.3/0.5`, not assumed after cleanup).
- **Also decide:** missing/unqualified historical years — review recommends averaging only qualified years and renormalising, not zero-filling.
- **Answer / date (2027-01-01):** **C + C2** — configurable multi-year window and weights (`n_years` selectable, default 3 years `T-2, T-1, T`); for missing/unqualified historical years, average only over the years the company was qualified and renormalise the weights (no zero-fill).

### 2. Capacities: generated or stored, and what does a place mean?
- **Options:** (A) explicit editable `Matching_Capacities(entity_id, entity_type, places)`; (B) generated from `company_size` with documented mapping, seed, and isolated matching stream; (C) fixed defaults per side.
- **Also decide:** whether a place is a partner, contract, or quantity, plus default `q_b` / `q_s`.
- **Answer / date (2027-01-01):** **Generated per company at registration, independent of `company_size`.** Confirmed:
  - A "place" (`q_b`, `q_s`) = **maximum number of simultaneous partners** in that run; quota `q_b=3` means up to 3 suppliers at once (in Gale–Shapley, 3 identical single-slot clones).
  - Stored as a **column directly on `Buyers` and `Suppliers`** (no extra capacity sheet; total becomes 18 sheets once `Matching_Acceptable_Pairs` is added; company registers itself with its capacity).
  - Range/distribution via new isolated `STREAMS["matching"] = 11`, independent of size: **buyers uniform `{2,3,4,5}`**, **suppliers uniform `{1,2,3,4}`**.
  - **Defence note:** add to final defence notes that capacity is a company-registered attribute and ranges are a documented synthetic assumption (see [[Defence_Notes]]).

### 3. Exact acceptability rule for pairs
- **Options:** (A) all eligible same-industry pairs except terminated/refused; (B) minimum satisfaction thresholds `min_u` / `min_v` or combined `min_w`; (C) explicit `Matching_Acceptable_Pairs` / consent list.
- **Answer / date (2027-01-01):** User chose **C — explicit mutual consent / deal-breaker list** (`Matching_Acceptable_Pairs`; grounded in `23.pdf`, `238.pdf`, `122.pdf`), with:
  - **Scoring order = O3a** (user: "lets do it"): build `A` from the consent table first, then for each buyer score only its mutually acceptable suppliers, and for each supplier score only its mutually acceptable buyers.
  - **Persistence = dedicated new sheet** `Matching_Acceptable_Pairs` → **18 sheets total**; generated from isolated `STREAMS["matching"] = 11`; update tests/API assertions that currently require 17 sheets (`tests/test_data_generator.py:64`, `tests/test_api.py:440,498`). UI: **read-only display + API override first**; sheet editing later.
  - **Primary acceptability = consent only** (no satisfaction thresholds in baseline). **Threshold sensitivity is planned** for next steps and final defence (optional `min_u` / `min_v` filter on top of consent; see Planned sensitivity below).
  - **Consent generation = G1 selected (2027-01-01):** random mutual consent with configurable `p` each side, **default `p = 0.85` approved 2027-01-01** (may be tuned during testing; configurable); pair acceptable iff both sides say yes; generated from isolated `STREAMS["matching"] = 11`. Expected mutual share at 0.85 is `p² = 0.7225` (≈54/75 pairs in default 15×5 market); `p=0.75` gives `0.5625` (≈42/75). **Writing/defence note:** present G1 as a transparent, reproducible synthetic consent mechanism whose single tunable parameter `p` can be varied in sensitivity; state that real consent tables would be supplied by companies, and that G2 capacity-anchored shortlists are a future realism option. **Still open:** consent table year scope/columns (R3); low-degree rule decided as L2 with dynamic message.
- **Literature/real-life grounding:**
  - Stable matching with incomplete lists: an unacceptable pair is one that an agent prefers being unmatched to; acceptability is mutual, hospital/resident capacities are upper quotas (Manlove/HR; EJOR 2019 SMTI survey; Roth & Sotomayor).
  - Local paper `23.pdf` (Yahia et al. 2025): threshold filtering before AHP preference ranking and many-to-many allocation.
  - Local paper `92.pdf` (Jang & Matson 2020): utility thresholds/deal-breakers and avoidance of unacceptable matches.
  - Local paper `238.pdf` (Li et al. 2021): ideal and minimum acceptable levels plus transaction-threshold constraint.
  - Local papers `143.pdf` (reference points) and `207.pdf` (satisfaction matrices); `122.pdf` non-strict/incomplete preferences with contracts.
  - Agent-based trust matching simulation (ERS 2004): each agent has a minimum tolerance level and a quota; buyer's acceptance level is compared to its outside option (self-production).

### 4. `Terminated_Pairs` survival and treatment
- **If kept:** exclude when `end_year <= T`; decide permanent exclusion vs cooldown/re-entry.
- **If removed by peer cleanup:** add `Terminated_Pairs` back, or replace with `Matching_Acceptable_Pairs` / explicit refusal rule.
- **Answer / date (2027-01-01):** **A** — leave `Terminated_Pairs` out; no termination table. Acceptable pairs are determined by the Decision 3 consent table (`Matching_Acceptable_Pairs`, making 18 sheets total); no threshold table is added.

### 5. Phase 1 industry-level scores vs new company/pair-specific satisfaction
- Currently on `MCDM-MATCH` (`86d0a2e`, after rollback `34bebe5`), `Experts` has **1 expert per organization** (buyer experts judge suppliers; supplier experts judge buyers) and `AHP_Weights` / `Fuzzy_TOPSIS_Ratings` are company-level, so `scores.py` already gives company-specific `u` and `v` (each buyer's own weights × ratings of each supplier; each supplier's own weights × ratings of each buyer). No new company-level data is needed for Option A.
- **Options:** (A) use current company-level scores as-is (pair-specific through company weights × ratings; default); (B) switch back to industry-level expert panels (would require generator/weights change and loses company heterogeneity); (C) add explicit pair-specific satisfaction/compatibility tables or formula.
- **Answer / date (2027-01-01):** **A** — use the current company-level pair-specific scores as-is.

### 6. Fixed vs user-selectable preprocessing defaults
- Decide whether `method` (`TOPSIS`/`VIKOR`/`FUZZY_TOPSIS`), `weight_source` (crisp/fuzzy AHP), VIKOR `v`, `omega`, `score_floor`, `tie_break`, and solver engine/limits are per-solve UI/API settings or frozen protocol defaults.
- **Answer / date (2027-01-01):**
  - `method`: **keep all 3 outputs computed for comparison** (user: "we need the 3 outputs to compare"); pending: whether matching is solved independently for all 3 methods and compared, and P7 input basis (native vs harmonised sensitivity).
  - `weight_source`: **confirmed keep as is — selectable, default `fuzzy_ahp`** (crisp eigenvector vs Fuzzy AHP Buckley geometric mean + COA defuzzify; both exposed in UI/API).
  - VIKOR `v`: **selectable, default 0.5** until user changes it.
  - `omega`: **selectable, default 0.5** until user changes it.
  - `score_floor`: **fixed `1e-4`**, thresholds do acceptability filtering.
  - `tie_break`: deterministic rule `(score desc, entity_id asc)` plus a tie-sensitivity plan (see Implementation plans).
  - Solver engine: **Gurobi primary** via `gurobi_runtime.py`; **automatic fallback to HiGHS** if Gurobi fails for any reason; **if HiGHS also fails, show an error message**.
  - Scope: **same-industry frozen**.

## P6 — scoring-order options (ANSWERED 2027-01-01: O3a)

Relative MCDM methods use the alternative set as reference:
- TOPSIS vector-normalises each column by `sqrt(Σ_i x_ij²)` over the alternatives rated (`app/core/topsis.py:777–780`), ideal best/worst per column (lines `785–786`), closeness `P_i = S-_i/(S+_i + S-_i)` (`789–800`).
- VIKOR ideals `best_j = max_i x_ij` / `worst_j = min_i x_ij` (`app/core/vikor.py:245–246`), regret `d_ij = w_j |best_j − x_ij| / |span_j|` (`250–253`), `Q_i`/score from min/max `S,R` (`265–270`).
- Fuzzy TOPSIS also normalises by column maxima/minima and picks FPIS/FNIS from the weighted fuzzy matrix (`app/core/fuzzy_topsis.py:362–411`, `434+`).

Worked example (seed 42, Automotive 2023, `BUY-00001` with `EXP-00001` fuzzy weights, TOPSIS): full 15 suppliers → drop `SUP-00007`, `SUP-00004`, `SUP-00012` (12 remain): `SUP-00002` score `0.7000 → 0.6437` (−0.0563), `SUP-00001` `0.5351 → 0.4617` (−0.0734), mean absolute change of kept suppliers `0.0603`. Removing barred pairs shifts remaining scores.

- **O1 — One-shot:** compute MCDM over all qualified same-industry partners for scored years, then filter by consent/threshold. Simple; matches current Partner Rankings; P6 caveat: excluded pairs remain in reference set.
- **O2 — Iterative fixed point:** filter → recompute on remaining → repeat until `A` stops changing. Risk of shrinking/cycles, order dependence; not standard; not recommended.
- **O3 — Exogenous-first:** define `A` from consent/deal-breakers (independent of scores), then compute `u/v` only over acceptable partners.
  - O3a per-judge: for buyer `b`, alternatives = mutually acceptable suppliers; for supplier `s`, alternatives = mutually acceptable buyers. Cleanest for P6, but requires each judge to have ≥2 alternatives per scored year (guard/exclude otherwise) and differs from current Partner Rankings full-market scores.
  - O3b global acceptable subset: compute over all companies appearing in `A` on that side, then keep only pairs in `A`. Simpler middle ground.
- **Answer / date (2027-01-01): O3a selected.** Build `A` (same industry, both qualified in target year, mutual consent) before any MCDM score; each buyer gets only its acceptable supplier columns, each supplier only its acceptable buyer rows. Consequences to implement: (1) Partner Rankings view stays full-market, Matching view uses acceptable-set scores; (2) O3a needs **at least 2 mutually acceptable qualified alternatives per judge per scored year**, otherwise ranking is degenerate — low-degree rule still to decide; (3) consent generator must be deterministic and avoid or repair isolated companies.

### Why companies are dropped from a scoring matrix (clarified 2027-01-01)

- **Worked-example clarification:** the earlier P6 example removed `SUP-00007`, `SUP-00004`, `SUP-00012` arbitrarily just to show that relative MCDM scores change when alternatives are removed; that was illustrative, not a proposed pipeline rule.
- **Natural exclusions in current code:**
  1. **Wrong industry:** `qualified_companies` intersects company IDs with the selected industry (`app/core/matching/scores.py:73`).
  2. **Failed qualification gate in that year:** a gated criterion raw value `< 4.0` gets `gate_status="fail"` (`app/core/data_generator.py:23,881-883`); any fail in a company-year sets `is_qualified=False` (`app/core/data_generator.py:887-892`); `qualified_companies` keeps only passed rows (`app/core/matching/scores.py:70`). Example (seed 42, all industries, 30 suppliers/15 buyers): `SUP-00015` 2023 Compliance and Sustainability = `3.84` → excluded 2023; `BUY-00011` 2023 Compliance & Regulatory Standards = `3.56` → excluded 2023. A company can return in a later year if it passes then.
  3. **Deactivated company:** ratings end at `deactivation_year` (`app/core/data_generator.py:865`), so no later qualification rows exist. Example: `SUP-00018` deactivated in 2020 → absent from 2023.
  4. **Not qualified in the target year:** the matching market rows/columns are only target-year qualified companies (`app/core/matching/scores.py:146-147`), even if a company was qualified in earlier years.
  5. **Historical-year gap:** a target-year participant not qualified in an earlier scored year is absent from that year's `ranked` list (`app/core/matching/scores.py:123-140`). Current code zero-fills that year (`scores.py:140`, review P2), but Step 0 D1 says to average only over qualified years with renormalised weights and no zero-fill (still to implement).
  6. **Guard, not silent drop:** fewer than `MIN_COMPANIES = 2` qualified companies on either side in any scored year raises a clear `ValueError` (`app/core/matching/scores.py:26,95-97`).
- **Default demo (seed 42, single-industry Automotive, 15 suppliers/5 buyers):** all 15 suppliers and 5 buyers are qualified in 2023 with no deactivations, so there are **no natural drops**; all `75` pairs are scored.
- **Option-induced drops (P6):** O1 drops nobody before scoring (compute on all qualified, then ignore non-`A` pairs in matching); O2 drops after iterative threshold filtering; O3a drops counterparts not mutually acceptable to each judge before scoring; O3b drops companies with zero acceptable pairs globally. O3a needs at least 2 acceptable partners per judge per scored year, otherwise guard/error.

## Planned threshold sensitivity (next steps + final defence)

> **Note added 2027-01-01 at user request:** baseline matching uses **C only** (consent pairs, no satisfaction thresholds). Sensitivity analysis **will** run optional `min_u` / `min_v` thresholds on top of the consent set `A` and report effects on acceptable-pair count, matched pairs, objective `Z`, and stability. Include this as a planned experiment in the report and defence: thresholds are an optional real-world refinement, not the baseline acceptability rule.

## O3a low-degree explanation (2027-01-01)

- **Why at least 2 acceptable alternatives are needed:** Under O3a, the matrix is restricted to mutually acceptable partners before MCDM scoring. TOPSIS/VIKOR/Fuzzy TOPSIS compare each alternative against the best and worst alternatives in that matrix. With 0 alternatives there is nothing to score; with 1 alternative it is both best and worst, so the score is degenerate/meaningless. Thus every judge needs **≥2 mutually acceptable qualified counterparts in each scored year**.
- **Why G1 can violate it:** With default 15 suppliers × 5 buyers and `p=0.75`, each pair is mutually acceptable with probability `0.5625`. For a supplier considering its 5 buyers, expected acceptable buyers = `5 × 0.5625 = 2.8125`, but the count is random: `P(0) = 0.4375^5 ≈ 1.6%`, `P(1) = 5 × 0.5625 × 0.4375^4 ≈ 10.3%`, so `P(<2) ≈ 11.9%` per supplier; across 15 suppliers the chance at least one supplier has `<2` acceptable buyers is roughly `1 − (1 − 0.119)^15 ≈ 85%`. Buyers face 15 suppliers so are almost never low-degree.
- **Options in plain words:**
  - **L1 deterministic repair (recommended):** if a company ends up with 0 or 1 mutual partner, add deterministic backup acceptable pairs from stream 11 in fixed order until every company has ≥2 acceptable partners in every scored year. Reproducible same-seed result; defend as a documented minimum-coverage rule for synthetic data.
  - **L2 error:** stop with a clear message that a company has fewer than 2 acceptable partners; catches the issue but breaks automated runs.
  - **L3 O1 fallback for that judge:** score that one judge against all qualified partners (mixing acceptable-set and full-market scores); weaker P6 consistency.
  - **L4 exclude that judge:** drop that company from matching; it loses its capacity/opportunity.
- **Status / decision (2027-01-01): L2 chosen, enhanced with a dynamic actionable edit message.** Do **not** silently repair. When any judge has `<2` mutually acceptable qualified alternatives in a scored year, stop before scoring/solving with a clear structured error that lists every offending company, side, year, current acceptable count, and concrete recommended fixes computed from the actual workbook. No matching result is produced until the issue is fixed.

**Dynamic error message design (to implement):**

- Error code `LOW_DEGREE_ACCEPTABLE_SET` (HTTP 422) + structured details: `industry`, `scored_year`, `company_id`, `side` (`buyer`/`supplier`), `acceptable_count`, `required=2`, and list of current acceptable partner IDs.
- Message example for seed 42 default (`G1`, `p=0.75`): *"Cannot score 2023 Automotive with O3a: 3 suppliers have fewer than 2 mutually acceptable qualified buyers in 2023 — `SUP-00008` has 1 acceptable buyer, `SUP-00011` has 0, `SUP-00013` has 1. Current consent table: 36/75 pairs accepted (p=0.75). Recommended fixes: (1) raise consent probability p to 0.85 and regenerate (47/75 pairs accepted, every company has ≥2 acceptable partners for seed 42); (2) edit `Matching_Acceptable_Pairs` to add mutually acceptable pairs for these suppliers; or (3) change the workbook/seed."*
- Recommendation calculation must be **dynamic**: inspect actual counts and candidate `p` values (`0.75, 0.80, 0.85, 0.90, ...`) or identify the specific low-degree rows so the message always reflects the current workbook, not a hard-coded seed-42 text. UI can show an action link/button to regenerate with recommended settings or open the consent table preview; API returns the same structured `recommended_fixes`.
- **Seed-42 check (`p=0.75`, deterministic stream-11 prototype draw order):** 36/75 accepted pairs, 3 low-degree suppliers (`SUP-00008`, `SUP-00011`, `SUP-00013`), 0 low-degree buyers; `p=0.85` gives 47/75 accepted pairs and min supplier degree 2 (no error). **Resolved 2027-01-01:** default `p = 0.85` approved for clean default runs; `p` remains configurable and may be changed during testing; Step 8 testing suite will explicitly test both clean and low-degree cases.

## Solver fallback error classification (confirmed 2027-01-01, R9)

- **Flow:** try managed Gurobi first via `gurobi_env` / `gurobi_model`; on **any** failure to return a proven optimal solution, automatically try HiGHS; if HiGHS also fails, send a clear error containing both engines' messages/statuses.
- **Distinguish two error kinds in API/UI:**
  - `MODEL_INFEASIBLE`: both engines prove the model has no feasible stable matching / constraints are infeasible. Message explains this is a **model/data condition** (no feasible stable matching under current capacities/consent), not a solver fault; no fallback reason presented as engine failure.
  - `SOLVER_ERROR`: engine/license/runtime/timeout/numerical/non-optimal failure (or one engine fails without the other proving infeasibility). Message labels this a **solver/engine problem** and shows both engine error details so it is clear Gurobi failed and HiGHS failed too.
- **Result metadata:** `engine_used` (`gurobi`/`highs`), `fallback_used` boolean, `fallback_reason`, solver status, objective, runtime; fallback details recorded even when HiGHS succeeds.

The user rejected plain lexicographic `entity_id` tie-breaking as too shallow and selected **option 2 — data-driven secondary criterion**. Current seed-42 default scores have **zero exact ties** per judge's partner matrix at full precision for TOPSIS, VIKOR, Fuzzy TOPSIS, but ties can occur in small/degenerate markets or edge cases.

**Concrete chosen rule (implement in matching ranking builder):**
1. **Primary:** composite satisfaction (`u_bs` for buyer judging suppliers, `v_bs` for supplier judging buyers) descending. Treat scores as tied if equal after rounding to 12 decimals (consistent with `TOPSIS_Rank` at `app/core/topsis.py:801`; tolerance `1e-12`).
2. **Secondary — data-driven lexicographic criterion comparison:** take the judge company's **own criteria ordered by its criterion weight descending** (tie in weights → original `Criteria` sheet order). For each candidate partner, compute its multi-year weighted average **raw criterion value** over the same scored years and year weights contributing to the primary satisfaction (D1 renormalisation applied). Compare candidates lexicographically criterion by criterion in that priority order; **benefit criterion = higher raw value is better**, **cost criterion = lower raw value is better**; the first criterion where they differ decides the preference.
3. **Final last-resort fallback:** only if two candidates are identical on the primary score AND every criterion in the tie-break vector, fall back to `entity_id` ascending (genuinely indistinguishable data); record this rare fallback in tie diagnostics.
4. Keep **tie diagnostics** (number of tied groups per judge, ties at cutoff) and **tie-sensitivity tests** as validation; tie-aware weak/strong stability remains a possible future research extension, not current baseline.

**Earlier alternatives considered (for reference):**
1. **Tie-aware / weak-preference stable matching (recommended candidate for exploration):** treat equal-satisfaction partners as tied (same rank) rather than ordering them by ID. Define blocking pairs using strict preference: under **weak stability**, pair `(b,s)` blocks only if both sides strictly prefer each other to their current assignments (or are unmatched). Modify IP constraints to use strictly-better sets instead of arbitrary ranks; then the objective `Z` (and other global criteria) can resolve ties based on actual satisfaction instead of ID. Requires careful re-derivation of capacity/fullness constraints and a tie-aware stability verifier; compare weak/strong definitions and how Gale–Shapley handles ties (tie-broken GS as baseline).
2. **Data-driven secondary criterion:** keep strict orders, but on equal composite score break by a substantive existing measure (e.g., raw score on the highest-weight criterion, or lexicographic vector of weighted criterion scores) instead of ID. Easier, explainable, but still introduces a secondary preference rule and needs choice/justification.
3. **Tie-refinement robustness / Monte Carlo:** keep strict solver, but report outcomes across multiple tie refinements (all/seeded permutations of tied partners) instead of pretending one is unique; report match frequency and `Z` range. Good as validation/sensitivity layer, heavier and still needs a representative for UI.
4. **Plain deterministic ID tie-break:** current shallow option; transparent but arbitrary and potentially unfair; rejected as primary if a better method can be implemented.

**R8-2 (equal-`Z` solver optima)** was resolved after R8-1 — see the confirmed three-stage rule below.

## R8-2 equal-Z solver optima (CONFIRMED 2027-01-01: three-stage `Z` → S1 pairs → S2 distinct companies)

Even after R8-1 fixes preference ties, two different matchings can still achieve exactly the same maximum objective `Z*`. Plain report-ties was rejected. The user approved **both S1 and S2 in ordered stages** (2027-01-01):

- **Stage 1 — maximize welfare:** `max Z = Σ_{(b,s)∈A} w_bs x_bs` subject to C1–C6 → optimal value `Z*`.
- **Stage 2 — S1 maximize total matched pairs:** add constraint `Z = Z*` (with a documented numerical tolerance; since Stage 1 proved `Z*` optimal, use a tolerance that cannot admit a worse solution, e.g. `Z ≥ Z* − tol`, and record `tol`); maximize `M = Σ_{(b,s)∈A} x_bs` → optimal value `M*`.
- **Stage 3 — S2 maximize distinct matched companies:** keep `Z = Z*` and `M = M*`; add company-served binary indicators for every `b ∈ B, s ∈ S`:
  - `m_b ≥ x_bs` for every acceptable `(b,s)`, and `m_b ≤ Σ_{s:(b,s)∈A} x_bs`;
  - `m_s ≥ x_bs` for every acceptable `(b,s)`, and `m_s ≤ Σ_{b:(b,s)∈A} x_bs`;
  - maximize `D = Σ_b m_b + Σ_s m_s` → optimal value `D*`.
  - These indicators count each matched company **once**, regardless of how many partners it has. Do not reuse existing pair-level fullness switches `y_bs, z_bs`; use `m_b, m_s` (or `p_b, p_s`).
- **All original constraints remain enforced in every stage:** capacities C1–C2, fullness C3–C4, stability C5, integrality C6, plus consent/acceptable-pair restrictions.
- **If still tied after Stage 3:** report tie diagnostics and use a documented canonical last-resort rule only for deterministic reproducible output (not as the scientific objective).

**Priority semantics:** any gain in `Z` beats all pair/company changes; among equal `Z*`, more matched pairs wins; only when both `Z*` and `M*` are tied does serving more distinct companies decide.

**Illustrative compact example:** with equal `Z* = 1.50` and `M* = 2`, matching `{(B1,S1),(B1,S2)}` serves 3 distinct companies (`B1,S1,S2`), while `{(B1,S1),(B2,S2)}` serves 4 (`B1,B2,S1,S2`); Stage 3 selects the 4-company matching without changing `Z*` or `M*`.

**Detailed system worked example required (user 2027-01-01):** produce a step-by-step mathematical worked example using actual system outputs, with every number traceable to workbook/API/solver results. Specification and checklist: [[Matching_Worked_Example_Plan]].

**Earlier alternatives considered (not selected):**
- **Report ties only:** accept any optimal matching and record tie diagnostics/sensitivity; simplest but fallback/tests could return different pair lists with equal `Z`.
- **Option S3 — maximize unweighted `Σ(u+v)x`:** not useful at default `ω = 0.5` because `Z = 0.5 Σ(u+v)x`.

## MIP gap explained (R10 — G-selectable CONFIRMED 2027-01-01)

- The solver maximizes `Z`. It also maintains an **upper bound** `UB` on how high `Z` could possibly go (given remaining search). When it finds a feasible matching with value `Z_best`, the **MIP gap** is how far `Z_best` is from `UB`: `gap = (UB - Z_best) / |UB|` (relative gap).
- **Example:** best matching found `Z = 1.50`, solver bound says no solution can exceed `1.53`. Gap = `(1.53 - 1.50) / 1.53 ≈ 1.96%`. If the gap limit is `5%`, the solver is allowed to stop here and return `Z = 1.50` even if a `1.52` solution might exist. If the gap limit is `0` (exact), it must keep searching until it proves no better solution exists.
- **Option G-exact:** fixed gap `0` — guaranteed optimal solution, best for reproducible thesis comparisons and Gurobi vs HiGHS agreement; small 15×5 markets solve instantly. Combined with time limit 300 s: if time limit is hit before proof, result must be labelled `TIME_LIMIT` / feasible-not-proven-optimal.
- **Option G-selectable:** default gap `0` (exact) but user can change it (e.g. `0.001`, `0.01`, `0.05`) for larger markets; when `gap > 0` show a clear warning **“Approximate solution — not proven optimal”**, display actual achieved gap/upper bound, and record solver status. `gurobi_runtime.py` already accepts `mip_gap` (line 76); HiGHS equivalent must be mapped.
- **Decision 2027-01-01: G-selectable confirmed.** Default MIP gap = `0` (exact optimal); user may change it. Whenever `gap > 0`, display a clear warning **“Approximate solution — not proven optimal”** and show the achieved gap and upper bound; record solver status/gap/bound in result/history. **Writing/defence note (requested by user):** explain MIP gap definition `gap = (UB − Z_best)/|UB|`, why default 0 protects exact reproducibility/optimality, how relaxing gap speeds larger markets at the cost of proven optimality, and that approximate runs are labelled with achieved gap/UB. Document both Gurobi and HiGHS mapping to the same gap/time-limit semantics (Gurobi `mip_gap`; HiGHS equivalent). Link to [[Defence_Notes]].

## R4 comparison preview (2027-01-01)

Current full-market scores (seed 42, Automotive 2023, default 15 suppliers × 5 buyers, `fuzzy_ahp`, year weights `0.2/0.3/0.5`) before O3a/solver implementation show that the three methods already rank differently:

| Buyer | TOPSIS top supplier | VIKOR top supplier | FUZZY_TOPSIS top supplier |
| :--- | :--- | :--- | :--- |
| `BUY-00001` | `SUP-00002` (0.723) | `SUP-00002` (0.995) | `SUP-00002` (0.721) |
| `BUY-00002` | `SUP-00002` (0.790) | `SUP-00002` (0.997) | **`SUP-00011` (0.827)** |
| `BUY-00003` | `SUP-00002` (0.838) | `SUP-00002` (0.998) | `SUP-00002` (0.779) |
| `BUY-00004` | **`SUP-00011` (0.728)** | **`SUP-00002` (0.983)** | **`SUP-00005` (0.798)** |
| `BUY-00005` | `SUP-00011` (0.805) | `SUP-00011` (0.995) | `SUP-00011` (0.846) |

Supplier-side top choice is `BUY-00003` for all suppliers under all three methods in this snapshot, with second choices differing. Therefore solving matching separately per method is meaningful and the planned comparison page/report will show:

1. **Summary table:** method | matched-pair count | objective `Z = Σ w_bs x_bs` (`ω=0.5`) | sum of buyer satisfaction | sum of supplier satisfaction | number of pairs unique to method | overlap with TOPSIS | stability verified | solver engine/fallback.
2. **Pair matrix:** rows = buyer–supplier pairs, columns = `TOPSIS`, `VIKOR`, `FUZZY_TOPSIS`, cell = matched ✓/— (plus `w_bs`); highlights pairs matched by only some methods.
3. **Per-company table:** each buyer/supplier with matched partners and satisfaction per method.
4. Note caveat P7: current TOPSIS/VIKOR use raw ratings while Fuzzy TOPSIS uses expert fuzzy ratings; if M2 sensitivity is approved, an additional harmonised-input comparison will be labelled separately.

## Team scope pushback (2027-01-02) — pending scope confirmation

- The team asked to avoid "extreme cases right now" and requested something simple. Ibrahim pushed back that *simple* is not the same as *shallow*: tie handling and acceptability rules are the minimum needed to make the model reproducible and defensible.
- **Framing to use with the team:** the baseline is already simple — consent filter `A`, company-owned weights/ratings, 3-year weighted average (D1), registered capacities, one 0–1 stable-matching IP with C1–C6 maximizing `Z`. Threshold filtering (`min_u`/`min_v`) is **not** in the baseline; it was only planned as optional sensitivity. R8-1 tie-break only activates when primary scores are exactly equal (seed-42 defaults have zero tied groups), and is a deterministic data-driven rule rather than an experiment. R8-2 three-stage `Z → M → D` only resolves multiple optima with equal `Z*`.
- **Minimum defensible core if scope must be cut:** keep C (mutual consent), O3a, D1, capacities, C1–C6 IP + shared stability verifier, deterministic R8-1/R8-2 tie handling for reproducibility. Defer/cut optional evidence first: threshold `min_u`/`min_v` sensitivity, tie-refinement Monte Carlo, M2 harmonised sensitivity, extra UI settings (hide behind defaults).
- **Do not remove:** mutual-consent definition, stability verification, reproducibility for ties, and capacity semantics. Without these the model output is not well-defined or defensible.
- **Open:** confirm with the team/user which previously approved Step 7/8 items (threshold sensitivity, M2 harmonised sensitivity) are deferred as future work. No locked decision changed yet.

## Implementation roadmap (steps 1–8)

1. **Data generator inputs — DONE 2027-01-01 (`fae2b01`):** added `capacity` columns to `Buyers` (2–5) / `Suppliers` (1–4), added `Matching_Acceptable_Pairs` (G1, stream 11, default `p=0.85`; 18th sheet), updated validator/API metadata/tests to 18 sheets; seed 42 default gives 47/75 accepted, `p=0.75` gives 36/75; frozen Excel untouched. Verified full suite 641 passed, 5 xfailed; validator seeds 1/42/123 passed.
2. **Matching input builder — DONE 2027-01-02 (`0543795`):** implemented `app/core/matching/builder.py` (exported from `app/core/matching/__init__.py`) with O3a per-judge acceptable-set scoring on both sides, D1 qualified-year renormalisation with no zero-fill, workbook capacities, frozen `MatchingInstance` including `u,v,w,q_b,q_s`, strict preference orders/ranks, `S_b+(s)`/`B_s+(b)`, R8-1 data-driven tie-break + `TieDiagnostics`, consent-flag validation, and structured `LOW_DEGREE_ACCEPTABLE_SET` errors with dynamic `recommended_fixes` (p-grid search on the current market/qualification state + concrete consent edits). All three methods build separately. Added `tests/test_matching_builder.py`; seed 42 default `p=0.85` builds 47-pair instance, `p=0.75` raises the structured low-degree error (36/75, `SUP-00008/11/13`). Verified full `pytest -q` **678 passed, 5 xfailed, 12 warnings**; frontend `tsc --noEmit` and `npm run build` passed.
3. **IP solver:** managed Gurobi 0–1 IP (C1–C6) + automatic HiGHS fallback + distinct `MODEL_INFEASIBLE`/`SOLVER_ERROR` + shared stability verifier + three-stage tie handling (`Z` → S1 matched pairs → S2 distinct companies) + detailed system-generated worked example per [[Matching_Worked_Example_Plan]].
4. **Gale–Shapley baseline:** shared `MatchingSolver` interface, capacity clones, both proposing sides, stability verification, comparison with IP.
5. **API:** endpoints/schemas for acceptable-pairs preview, scores, solve, 3-method comparison, structured errors and recommendation fixes; consistent cache keys.
6. **Frontend:** Matching page controls, consent read-only preview/API override support, solve/compare tables, dynamic error display/recommended-edit actions.
7. **Sensitivity & report evidence:** threshold `min_u`/`min_v`, G1 `p`, capacities, `omega`, year weights, ties, P7 M2 harmonised sensitivity (required); document in defence and produce the [[Matching_Worked_Example_Plan]] exhibit.
8. **Whole-project testing suite — see [[Testing_Suite_Plan]]** (requested 2027-01-01): comprehensive automated/manual checks of every layer and decision, including all existing tests, frozen fixtures, solver fallback/error paths, API/frontend, end-to-end flow, sensitivity experiments, performance, and defence evidence.

## Remaining decisions (as of 2027-01-01)

| # | Decision | Options / note | Suggested default |
| :--- | :--- | :--- | :--- |
| R1 | **Consent table generation rule** | **ANSWERED 2027-01-01: G1 random mutual consent, configurable `p`, default `p=0.85` approved (may retune in testing), stream 11; report/defence note added.** G2/G3 not selected | G1 specification: buyer–supplier pair accepted iff buyer coin yes (`p`) and supplier coin yes (`p`), independent; expected `p²` |
| R2 | **Low-degree rule under O3a** | **ANSWERED 2027-01-01: L2 stop with structured error + dynamic recommended edit message** (lists low-degree companies/side/year/counts; recommends raising `p`, editing consent pairs, or changing workbook; no automatic repair). L1/L3/L4 not selected. **Default `p=0.85` approved 2027-01-01** (seed 42 clean; 0.75 still tested to exercise error path) | L2 + dynamic message; default `p=0.85` |
| R3 | **Consent table year scope & columns** | **ANSWERED 2027-01-01: standing pair-level table** `buyer_id, supplier_id, buyer_consents, supplier_consents, is_acceptable`, reused across years; filter by industry and target-year qualification; no year column | Confirmed |
| R4 | **3-method matching comparison** | **ANSWERED 2027-01-01: solve matching separately for TOPSIS, VIKOR, FUZZY_TOPSIS and show the comparison (summary + pair matrix + per-company + P7 caveat), as previewed above** | Confirmed |
| R5 | **P7 method input basis** | **ANSWERED 2027-01-01: M1 native inputs primary** (TOPSIS/VIKOR raw ratings; Fuzzy TOPSIS expert fuzzy ratings) with report caveat; **M2 harmonised sensitivity (TOPSIS/VIKOR on defuzzified fuzzy ratings) will be done in Step 8 (user confirmed 2027-01-01, no longer optional)** | M1 confirmed; M2 required in Step 8 |
| R6 | **Time-window defaults** | **ANSWERED 2027-01-01: approved default `n_years=3`, weights `[0.2,0.3,0.5]`, selectable 1–3; skip historical years with too few qualified companies and renormalise per D1** | Confirmed |
| R7 | **Settings location** | **ANSWERED 2027-01-01: settings live in the new Matching layer side panel and are sent per API request; defaults in code; no workbook settings sheet (workbook stays 18 sheets). Future Matching Graph (deleted during rebuild) will be restored and share the same settings/results/state.** | Confirmed |
| R8 | **Tie-break & multi-optimum confirmation** | **R8-1 ANSWERED 2027-01-01: data-driven secondary criterion** (lexicographic criterion comparison from actual ratings/criterion weights; ID only last-resort fallback if every criterion identical). **R8-2 ANSWERED 2027-01-01: three-stage lexicographic solve — Stage 1 max `Z`; Stage 2 fix `Z=Z*`, max matched pairs `Σ x_bs` (S1); Stage 3 fix `Z=Z*, M=M*`, max distinct matched companies `Σ_b m_b + Σ_s m_s` (S2) using binary company-served indicators; report ties if still tied after Stage 3.** Detailed system-generated worked example required — see [[Matching_Worked_Example_Plan]]. | Confirmed |
| R9 | **Solver fallback & error wording** | **ANSWERED 2027-01-01: any Gurobi failure to prove optimal → automatic HiGHS attempt; if both fail, return an error that clearly distinguishes model infeasibility from solver/engine failure and includes both engine messages/statuses.** Record `engine_used` and fallback reason | Confirmed with error classification |
| R10 | **Later/implementation details** | **Time limit:** default 300 s, user-changeable, plus “no limit” warning + stop button. **MIP gap:** G-selectable confirmed 2027-01-01 — default gap `0`, user-changeable, warning + achieved gap/upper bound when `gap > 0`; writing/defence note added. **Solve history:** Interpretation A confirmed — save every solve to history (file/database) and restore history page. **UI:** Matching layer side panel + future Matching Graph sharing state. **Gale–Shapley:** deferred but definitely later; start with 0–1 IP model first. | Recorded; build IP model first |

## Implementation plans (from Step 0 answers)

### Tie-break plan
1. Build strict preference orders with explicit deterministic key `(score desc, entity_id asc)`; never depend on `numpy.argsort` stability/ID generation order implicitly.
2. Record tie diagnostics per solve: number of tied pairs on buyer/supplier sides, ties at cutoff, whether the matched set changes across tie refinements.
3. Run a tie-sensitivity test: alternate deterministic orders (e.g. reversed entity ID, seeded permutations) on small/medium markets; report matched-pair overlap and `Z` variation. Optionally add a tie-aware (weak/strong stability) verifier later.

### Solver fallback plan
- `MatchingSolver` interface with primary `GurobiSolver` (managed `gurobi_env`/`gurobi_model`) and fallback `HighsSolver` (add `highspy` to `requirements.txt` if not present).
- Fallback triggers when Gurobi cannot produce an optimal solution (missing `gurobipy`/license/runtime error/non-optimal engine error); returned result records `engine_used`, status, objective, runtime, and fallback reason. If both engines fail, return/display a clear error message; infeasible model reports the model-infeasibility error rather than silently swapping. 

### Method comparison note (P7)
- All three methods (`TOPSIS`, `VIKOR`, `FUZZY_TOPSIS`) remain computed on the same qualified companies/years and shown side-by-side.
- Current input basis: TOPSIS/VIKOR use `Supplier_Ratings`/`Buyer_Ratings`; Fuzzy TOPSIS uses `Fuzzy_TOPSIS_Ratings` (P7 confound). Decide whether to keep native inputs with clear labels or add a harmonised sensitivity (e.g. TOPSIS/VIKOR on defuzzified fuzzy ratings).

## Related
- [[Matching_Model_Notes]]
- [[Matching_Model_Methodological_Review_2026-12-31]]
- [[Matching_Layer_Audit_2026-12-31]]
- [[Agenda_And_Status]]
