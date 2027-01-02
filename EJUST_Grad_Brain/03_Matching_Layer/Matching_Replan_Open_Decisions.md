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

> [!note] Repo check 2027-01-02 (`c2c366c`)
> The solver layer exists again in `app/core/gurobi_matching/` (PR #40). Provisional answers in the code, not team decisions: 1 = year `T` only; 2 = 2 places for every company, set per run; 3 = all qualified same-industry pairs except terminated; 4 = generated 5% terminated pairs, permanent ban, no workbook sheet; 5 = company-level scores; 6 = `omega`, `q_b`, `q_s` selectable, TOPSIS and crisp AHP fixed.

## Evidence for the discussion (2027-01-02, exploratory, no code changed)
12 generated Automotive 2023 markets (15 suppliers / 5 buyers, seeds 42 and 1-11). Base = current code defaults: 10 pairs in every market. One setting changed at a time:

| Decision | Change tested | Effect against base |
| :--- | :--- | :--- |
| 1 | 3 years weighted 0.2/0.3/0.5 | 8 of 12 markets change, by 1-4 of 10 pairs |
| 2 | `q_b = 4` | 20 pairs in every market |
| 2 | Places by size, Small 1 to Enterprise 4 (illustrative) | 11 pairs; 2-6 of the 10 base pairs replaced |
| 3 | Both scores at least 0.4 (illustrative) | acceptable pairs fall from 66-71 to 24-43; 7-10 pairs matched |
| 4 | No terminated pairs | 4 of 12 markets change, by 1-3 pairs |
| 6 | VIKOR / Fuzzy TOPSIS instead of TOPSIS | every market changes, by 1-8 of 10 pairs |

**Only one stable matching exists in all 96 default-size cases** (buyer- and supplier-proposing deferred acceptance agree, and Gurobi returns the same pairs). So `omega` cannot change the answer and Gurobi vs Gale-Shapley gives identical pairs there. In larger or balanced single-industry markets (15x15, 30x30, 40x20; 60 cases) 14 had more than one, with only 2-4 pairs differing. The IP vs Gale-Shapley comparison (#34/#36) therefore needs larger markets or another focus.

## Status checklist

| # | Decision | Status | Answer / date |
| :--- | :--- | :--- | :--- |
| 1 | Single-year or multi-year satisfaction, and missing-year handling | OPEN | |
| 2 | Capacities: explicit sheet, generated from company size, or fixed defaults; meaning of a place | DECIDED (2027-01-02) | Default `2` per buyer and `2` per supplier in sheet 18 `Matching_Capacities` (not mapped from `company_size`), editable per company or uniformly on Gurobi Matching |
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
- **Answer / date:** **DECIDED (2027-01-02, updated after user correction)** — Every buyer and every supplier defaults to **`2`** places in workbook sheet 18 `Matching_Capacities(entity_id, entity_type, industry, company_size, capacity)` (no `company_size` mapping; zero RNG perturbation to sheets 1–17). On Gurobi Matching, both side defaults remain `2` and the user can override them uniformly or edit individual company capacities (`q_b`/`q_s` accept `int | dict[str, int] | None`). **Caveat:** whether a place represents a partner, contract, or quantity remains to be stated clearly in the report.

### 3. Exact acceptability rule for pairs
- **Options:** (A) all eligible same-industry pairs except terminated/refused; (B) minimum satisfaction thresholds `min_u` / `min_v` or combined `min_w`; (C) explicit `Matching_Acceptable_Pairs` / consent list.
- **Answer / date:** _to fill_

### 4. `Terminated_Pairs` survival and treatment
- **If kept:** exclude when `end_year <= T`; decide permanent exclusion vs cooldown/re-entry.
- **If removed by peer cleanup:** add `Terminated_Pairs` back, or replace with `Matching_Acceptable_Pairs` / explicit refusal rule.
- **Answer / date:** _to fill_

### 5. Phase 1 industry-level scores vs new company/pair-specific satisfaction
- Currently on `MCDM-MATCH` (`86d0a2e`, after rollback `34bebe5`), `Experts` has **1 expert per organization** (buyer experts judge suppliers; supplier experts judge buyers) and `AHP_Weights` / `Fuzzy_TOPSIS_Ratings` are company-level, so `scores.py` already gives company-specific `u` and `v` (each buyer's own weights × ratings of each supplier; each supplier's own weights × ratings of each buyer). No new company-level data is needed for Option A.
- **Options:** (A) use current company-level scores as-is (pair-specific through company weights × ratings; default); (B) switch back to industry-level expert panels (would require generator/weights change and loses company heterogeneity); (C) add explicit pair-specific satisfaction/compatibility tables or formula.
- **Answer / date:** _to fill_

### 6. Fixed vs user-selectable preprocessing defaults
- Decide whether `method` (`TOPSIS`/`VIKOR`/`FUZZY_TOPSIS`), `weight_source` (crisp/fuzzy AHP), VIKOR `v`, `omega`, `score_floor`, `tie_break`, and solver engine/limits are per-solve UI/API settings or frozen protocol defaults.
- **Answer / date:** _to fill_

## Related
- [[Matching_Model_Notes]]
- [[Matching_Model_Methodological_Review_2026-12-31]]
- [[Matching_Layer_Audit_2026-12-31]]
- [[Agenda_And_Status]]
