---
title: Matching Replan Open Decisions (2026-12-31)
tags: [matching, replan, open-decisions, todo]
updated: 2026-12-31
---

# Matching Replan Open Decisions (2026-12-31)

> [!warning] Editable note — revisit before coding
> These decisions assume the matching layer from `133ed2b` is absent and we rebuild from Phase 1 only. Fill in each answer/date below before implementing. Companion LaTeX document: repo-root `matching_input_parameters.tex`; parameter tables: [[Matching_Model_Notes#Replan input contract — treat matching layer as absent (2026-12-31)]].

## Status checklist

| # | Decision | Status | Answer / date |
| :--- | :--- | :--- | :--- |
| 1 | Single-year or multi-year satisfaction, and missing-year handling | OPEN | |
| 2 | Capacities: explicit sheet, generated from company size, or fixed defaults; meaning of a place | OPEN | |
| 3 | Exact acceptability rule (all eligible except terminated, thresholds, or explicit list) | OPEN | |
| 4 | Does `Terminated_Pairs` survive cleanup, and permanent ban vs cooldown | OPEN | |
| 5 | Phase 1 industry-level scores vs new company/pair-specific satisfaction | OPEN | |
| 6 | Which preprocessing settings are fixed vs user-selectable | OPEN | |

## Decisions to resolve

### 1. Single-year or multi-year satisfaction?
- **Options:** (A) matching year `T` only, weight 1; (B) explicit multi-year `scored_years` + `year_weights` (e.g. `T-2, T-1, T` with `0.2/0.3/0.5`, not assumed after cleanup).
- **Also decide:** missing/unqualified historical years — review recommends averaging only qualified years and renormalising, not zero-filling.
- **Answer / date:** _to fill_

### 2. Capacities: generated or stored, and what does a place mean?
- **Options:** (A) explicit editable `Matching_Capacities(entity_id, entity_type, places)`; (B) generated from `company_size` with documented mapping, seed, and isolated matching stream; (C) fixed defaults per side.
- **Also decide:** whether a place is a partner, contract, or quantity, plus default `q_b` / `q_s`.
- **Answer / date:** _to fill_

### 3. Exact acceptability rule for pairs
- **Options:** (A) all eligible same-industry pairs except terminated/refused; (B) minimum satisfaction thresholds `min_u` / `min_v` or combined `min_w`; (C) explicit `Matching_Acceptable_Pairs` / consent list.
- **Answer / date:** _to fill_

### 4. `Terminated_Pairs` survival and treatment
- **If kept:** exclude when `end_year <= T`; decide permanent exclusion vs cooldown/re-entry.
- **If removed by peer cleanup:** add `Terminated_Pairs` back, or replace with `Matching_Acceptable_Pairs` / explicit refusal rule.
- **Answer / date:** _to fill_

### 5. Phase 1 industry-level scores vs new company/pair-specific satisfaction
- Phase 1 `Experts` has industry-level panels (5 experts per industry and side), not company-level panels. `AHP_Weights`, `AHP_Weights_Avg`, and `Fuzzy_TOPSIS_Ratings` give industry-level weights and per-company ratings, not company-specific or pair-specific satisfaction.
- **Options:** (A) use Phase 1 industry-level scores as-is (likely 1-D: `u_bs` depends only on supplier `s`, `v_bs` only on buyer `b`; weakens IP vs GS comparison); (B) add company-specific expert weights/panels; (C) add pair-specific satisfaction tables or a compatibility formula.
- **Answer / date:** _to fill_

### 6. Fixed vs user-selectable preprocessing defaults
- Decide whether `method` (`TOPSIS`/`VIKOR`/`FUZZY_TOPSIS`), `weight_source` (crisp/fuzzy AHP), VIKOR `v`, `omega`, `score_floor`, `tie_break`, and solver engine/limits are per-solve UI/API settings or frozen protocol defaults.
- **Answer / date:** _to fill_

## Related
- [[Matching_Model_Notes]]
- [[Matching_Model_Methodological_Review_2026-12-31]]
- [[Matching_Layer_Audit_2026-12-31]]
- [[Agenda_And_Status]]
