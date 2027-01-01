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
| 2 | Capacities: explicit sheet, generated from company size, or fixed defaults; meaning of a place | PARTIAL 2027-01-01 | Generated per company (`company_size` mapping; values to confirm); "place" meaning to confirm |
| 3 | Exact acceptability rule (all eligible except terminated, thresholds, or explicit list) | PARTIAL 2027-01-01 | B: threshold rule; threshold values / P6 recompute to confirm |
| 4 | Does `Terminated_Pairs` survive cleanup, and permanent ban vs cooldown | ANSWERED 2027-01-01 | A: leave `Terminated_Pairs` out (17 sheets, no termination table) |
| 5 | Phase 1 industry-level scores vs new company/pair-specific satisfaction | OPEN (explanation requested) | |
| 6 | Which preprocessing settings are fixed vs user-selectable | OPEN (explanation requested) | |

## Decisions to resolve

### 1. Single-year or multi-year satisfaction?
- **Options:** (A) matching year `T` only, weight 1; (B) explicit multi-year `scored_years` + `year_weights` (e.g. `T-2, T-1, T` with `0.2/0.3/0.5`, not assumed after cleanup).
- **Also decide:** missing/unqualified historical years — review recommends averaging only qualified years and renormalising, not zero-filling.
- **Answer / date (2027-01-01):** **C + C2** — configurable multi-year window and weights (`n_years` selectable, default 3 years `T-2, T-1, T`); for missing/unqualified historical years, average only over the years the company was qualified and renormalise the weights (no zero-fill).

### 2. Capacities: generated or stored, and what does a place mean?
- **Options:** (A) explicit editable `Matching_Capacities(entity_id, entity_type, places)`; (B) generated from `company_size` with documented mapping, seed, and isolated matching stream; (C) fixed defaults per side.
- **Also decide:** whether a place is a partner, contract, or quantity, plus default `q_b` / `q_s`.
- **Answer / date (2027-01-01):** Direction **B — generated**: each company comes with its own generated capacity. Pending confirm: exact `company_size` mapping / numbers, whether a place = max number of concurrent partners, and whether capacity is deterministic from size or drawn via `STREAMS["matching"] = 11`.

### 3. Exact acceptability rule for pairs
- **Options:** (A) all eligible same-industry pairs except terminated/refused; (B) minimum satisfaction thresholds `min_u` / `min_v` or combined `min_w`; (C) explicit `Matching_Acceptable_Pairs` / consent list.
- **Answer / date (2027-01-01):** **B** — minimum satisfaction threshold rule. Pending confirm: exact threshold(s) (`min_u` / `min_v` / `min_w`) and values, and whether MCDM scores are recomputed over the reduced acceptable set `A` (review P6).

### 4. `Terminated_Pairs` survival and treatment
- **If kept:** exclude when `end_year <= T`; decide permanent exclusion vs cooldown/re-entry.
- **If removed by peer cleanup:** add `Terminated_Pairs` back, or replace with `Matching_Acceptable_Pairs` / explicit refusal rule.
- **Answer / date (2027-01-01):** **A** — leave `Terminated_Pairs` out; keep 17 sheets, no termination table; acceptable pairs determined by Decision 3 thresholds.

### 5. Phase 1 industry-level scores vs new company/pair-specific satisfaction
- Currently on `MCDM-MATCH` (`86d0a2e`, after rollback `34bebe5`), `Experts` has **1 expert per organization** (buyer experts judge suppliers; supplier experts judge buyers) and `AHP_Weights` / `Fuzzy_TOPSIS_Ratings` are company-level, so `scores.py` already gives company-specific `u` and `v` (each buyer's own weights × ratings of each supplier; each supplier's own weights × ratings of each buyer). No new company-level data is needed for Option A.
- **Options:** (A) use current company-level scores as-is (pair-specific through company weights × ratings; default); (B) switch back to industry-level expert panels (would require generator/weights change and loses company heterogeneity); (C) add explicit pair-specific satisfaction/compatibility tables or formula.
- **Answer / date:** _OPEN — explanation of the problem requested 2027-01-01._

### 6. Fixed vs user-selectable preprocessing defaults
- Decide whether `method` (`TOPSIS`/`VIKOR`/`FUZZY_TOPSIS`), `weight_source` (crisp/fuzzy AHP), VIKOR `v`, `omega`, `score_floor`, `tie_break`, and solver engine/limits are per-solve UI/API settings or frozen protocol defaults.
- **Answer / date:** _OPEN — explanation of the problem requested 2027-01-01._

## Related
- [[Matching_Model_Notes]]
- [[Matching_Model_Methodological_Review_2026-12-31]]
- [[Matching_Layer_Audit_2026-12-31]]
- [[Agenda_And_Status]]
