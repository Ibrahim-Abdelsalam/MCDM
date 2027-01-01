---
title: Matching Replan Open Decisions (2026-12-31)
tags: [matching, replan, open-decisions, todo]
updated: 2027-01-01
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
| 2 | Capacities: explicit sheet, generated from company size, or fixed defaults; meaning of a place | PARTIAL 2027-01-01 | Generated per company at registration; **not** derived from `company_size`; range/storage to confirm |
| 3 | Exact acceptability rule (all eligible except terminated, thresholds, or explicit list) | PARTIAL 2027-01-01 | B: mutual satisfaction thresholds; literature-based options given; threshold values / P6 recompute to confirm |
| 4 | Does `Terminated_Pairs` survive cleanup, and permanent ban vs cooldown | ANSWERED 2027-01-01 | A: leave `Terminated_Pairs` out (17 sheets, no termination table) |
| 5 | Phase 1 industry-level scores vs new company/pair-specific satisfaction | ANSWERED 2027-01-01 | A: use current company-level pair-specific scores as-is |
| 6 | Which preprocessing settings are fixed vs user-selectable | PARTIAL 2027-01-01 | All 3 methods kept for comparison; VIKOR `v` selectable default 0.5; `omega` selectable default 0.5; floor fixed 1e-4; Gurobi primary → HiGHS auto fallback → error if both fail; same-industry fixed; weight_source pending after explanation |

## Decisions to resolve

### 1. Single-year or multi-year satisfaction?
- **Options:** (A) matching year `T` only, weight 1; (B) explicit multi-year `scored_years` + `year_weights` (e.g. `T-2, T-1, T` with `0.2/0.3/0.5`, not assumed after cleanup).
- **Also decide:** missing/unqualified historical years — review recommends averaging only qualified years and renormalising, not zero-filling.
- **Answer / date (2027-01-01):** **C + C2** — configurable multi-year window and weights (`n_years` selectable, default 3 years `T-2, T-1, T`); for missing/unqualified historical years, average only over the years the company was qualified and renormalise the weights (no zero-fill).

### 2. Capacities: generated or stored, and what does a place mean?
- **Options:** (A) explicit editable `Matching_Capacities(entity_id, entity_type, places)`; (B) generated from `company_size` with documented mapping, seed, and isolated matching stream; (C) fixed defaults per side.
- **Also decide:** whether a place is a partner, contract, or quantity, plus default `q_b` / `q_s`.
- **Answer / date (2027-01-01):** Generated per company as part of company registration, **independent of `company_size`** (user: "we won't use company size, it's an output the company registers itself with"). Pending confirm: registration capacity range/distribution (drawn via `STREAMS["matching"] = 11`), whether to store as a column on `Buyers`/`Suppliers` (keeps 17 sheets) or a separate `Matching_Capacities` sheet, and confirm "place" = max number of concurrent partners.

### 3. Exact acceptability rule for pairs
- **Options:** (A) all eligible same-industry pairs except terminated/refused; (B) minimum satisfaction thresholds `min_u` / `min_v` or combined `min_w`; (C) explicit `Matching_Acceptable_Pairs` / consent list.
- **Answer / date (2027-01-01):** **B** — threshold rule. Literature/real-life options provided (see below); pending confirm: mutual reservation thresholds (`min_u` + `min_v` vs combined `min_w`), absolute vs company-relative (percentile/top-k) values, and whether MCDM scores are recomputed over reduced `A` (review P6).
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
- **Answer / date (2027-01-01):** **A** — leave `Terminated_Pairs` out; keep 17 sheets, no termination table; acceptable pairs determined by Decision 3 thresholds.

### 5. Phase 1 industry-level scores vs new company/pair-specific satisfaction
- Currently on `MCDM-MATCH` (`86d0a2e`, after rollback `34bebe5`), `Experts` has **1 expert per organization** (buyer experts judge suppliers; supplier experts judge buyers) and `AHP_Weights` / `Fuzzy_TOPSIS_Ratings` are company-level, so `scores.py` already gives company-specific `u` and `v` (each buyer's own weights × ratings of each supplier; each supplier's own weights × ratings of each buyer). No new company-level data is needed for Option A.
- **Options:** (A) use current company-level scores as-is (pair-specific through company weights × ratings; default); (B) switch back to industry-level expert panels (would require generator/weights change and loses company heterogeneity); (C) add explicit pair-specific satisfaction/compatibility tables or formula.
- **Answer / date (2027-01-01):** **A** — use the current company-level pair-specific scores as-is.

### 6. Fixed vs user-selectable preprocessing defaults
- Decide whether `method` (`TOPSIS`/`VIKOR`/`FUZZY_TOPSIS`), `weight_source` (crisp/fuzzy AHP), VIKOR `v`, `omega`, `score_floor`, `tie_break`, and solver engine/limits are per-solve UI/API settings or frozen protocol defaults.
- **Answer / date (2027-01-01):**
  - `method`: **keep all 3 outputs computed for comparison** (user: "we need the 3 outputs to compare"); P7 input-basis question still to settle (native inputs vs harmonised defuzzified fuzzy input for TOPSIS/VIKOR).
  - `weight_source`: explanation requested; pending choice.
  - VIKOR `v`: **selectable, default 0.5** until user changes it.
  - `omega`: **selectable, default 0.5** until user changes it.
  - `score_floor`: **fixed `1e-4`**, thresholds do acceptability filtering.
  - `tie_break`: deterministic rule `(score desc, entity_id asc)` plus a tie-sensitivity plan (see Implementation plans).
  - Solver engine: **Gurobi primary** via `gurobi_runtime.py`; **automatic fallback to HiGHS** if Gurobi fails for any reason; **if HiGHS also fails, show an error message**.
  - Scope: **same-industry frozen**.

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
