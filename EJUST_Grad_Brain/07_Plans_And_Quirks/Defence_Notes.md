---
title: Defence Notes
tags: [defence, assumptions, matching, viva]
updated: 2027-01-01
---

# Defence Notes

## Matching — capacity assumption (2027-01-01)

- **Decision:** each company registers its own capacity (number of places) at registration; capacity is **not derived from `company_size`**.
- **Synthetic generation:** per-company capacity is drawn independently of size from the new `STREAMS["matching"] = 11` stream: **buyers uniform `{2,3,4,5}`**, **suppliers uniform `{1,2,3,4}`**; stored as a `capacity` column on the `Buyers` and `Suppliers` sheets (workbook now 18 sheets including `Matching_Acceptable_Pairs`; Step 1 implemented 2027-01-01 in `fae2b01`).
- **Meaning of a place:** maximum number of simultaneous partners (quota `q_b` / `q_s`); `q_b = 3` means the buyer can hold up to 3 suppliers at once; Gale–Shapley models it as 3 identical single-slot copies.
- **Use in final defence:** state that capacity is an input the company registers itself with, not a size-derived rule; the ranges are a documented synthetic assumption (buy-side multi-sourcing 2–5, suppliers serve 1–4 buyers); report sensitivity to capacity ranges if questioned. Link: [[Matching_Replan_Open_Decisions]].

## Related
- [[Matching_Replan_Open_Decisions]]
- [[Agenda_And_Status]]

## Matching — acceptability & scoring assumptions (2027-01-01)

- **Decision 3 = explicit mutual consent / deal-breaker table** `Matching_Acceptable_Pairs`, added as the **18th sheet** and generated deterministically from isolated stream `STREAMS["matching"] = 11`. Baseline acceptability is **consent only** (no satisfaction threshold).
- **Scoring order = O3a (exogenous-first, per judge):** the consent table defines the acceptable set `A` before MCDM scoring; each buyer's suppliers and each supplier's buyers are restricted to mutually acceptable partners. This addresses methodological review point P6 (scores are relative to the alternatives in the matrix). Partner Rankings remains full-market; Matching uses acceptable-set scores.
- **Open details to settle:** consent generation method (G1 random mutual consent, G2 capacity-anchored shortlist, G3 attribute deal-breakers), consent table year scope/columns, and handling judges with fewer than 2 acceptable alternatives per scored year.
- **Planned threshold sensitivity (for next steps and final defence):** after the C-only baseline, run optional `min_u` / `min_v` satisfaction thresholds on top of the consent set as a sensitivity analysis and report the effect on acceptable pairs, matching, objective `Z`, and stability. State in the defence that thresholds are a refinement/sensitivity, not the baseline rule.
- **UI:** consent table is read-only display first, with API override; editing may come later.

## Related
- [[Matching_Replan_Open_Decisions]]
- [[Agenda_And_Status]]

## Matching — G1 consent generation assumption (2027-01-01)

- **Decision:** synthetic consent table `Matching_Acceptable_Pairs` is generated with **G1 random mutual consent**: each buyer independently consents to each supplier with probability `p`, and each supplier independently consents to each buyer with probability `p`; a pair is acceptable iff **both** consent. Default **`p = 0.85` approved 2027-01-01** (may be tuned in testing), configurable, drawn from isolated stream `STREAMS["matching"] = 11` (never touching existing streams 1–10).
- **Expected effect:** mutual acceptance probability at default `p=0.85` is `p² = 0.7225`; expected accepted pairs in the default 15×5 market = `75 × 0.7225 ≈ 54` (72%). `p=0.75` gives `0.5625` (≈42/75, 56%) and is retained as the error-path test case. Sensitivity can vary `p` (e.g. 0.6, 0.75, 0.85, 0.9) and show how the acceptable market and matching change.
- **Writing/defence framing:** G1 is a transparent, reproducible synthetic consent mechanism with one interpretable parameter `p`; real company consent/deal-breaker lists would replace this sheet in deployment; G2 capacity-anchored shortlists (each side shortlists near its registered capacity) are a documented future realism extension, not part of baseline.
- **O3a low-degree guard (decision 2027-01-01):** because O3a restricts each judge's MCDM matrix to mutually acceptable partners and ranks need ≥2 alternatives, G1 can leave some suppliers with `<2` acceptable buyers (about 12% per supplier at `p=0.75`, 5 buyers). **Chosen: L2 clear validation error with dynamic suggested edits** — stop before scoring, list every low-degree company/side/year/count, and recommend concrete fixes (e.g. raise `p`, edit `Matching_Acceptable_Pairs`, change workbook); no automatic repair. This is defensible as a data-quality safeguard: the system never silently fabricates consent.
- **Threshold sensitivity (already noted above):** baseline uses consent only; optional `min_u`/`min_v` thresholds will be tested as a planned sensitivity for next steps and final defence.

## Matching — time window, comparison, and solver error notes (2027-01-01)

- **Time window (R6):** default multi-year scoring uses `n_years = 3` with oldest-to-newest weights `[0.2, 0.3, 0.5]`; user can select 1–3 years. Missing/unqualified historical years are skipped and weights renormalised per D1 (no zero-fill).
- **Step 8 testing suite:** all project details will be checked by the comprehensive plan in [[Testing_Suite_Plan]], including frozen fixtures, streams, 18-sheet workbook, MCDM regression, O3a inputs, solver fallback/error distinctions, API/UI, end-to-end flow, and sensitivity tables for the defence.
- **3-method comparison (R4):** solve the matching separately for TOPSIS, VIKOR, and Fuzzy TOPSIS and show method comparison tables; label P7 input-basis caveat (TOPSIS/VIKOR raw vs Fuzzy TOPSIS expert fuzzy ratings).
- **Solver fallback (R9):** Gurobi primary, automatic HiGHS fallback on any Gurobi non-optimal failure; if both fail, report distinct `MODEL_INFEASIBLE` (no feasible stable matching/data condition) vs `SOLVER_ERROR` (engine/license/timeout/runtime issue) messages including both engine details.
- **Dynamic low-degree message (R2):** show actual offending companies/counts and recommended edits computed from current workbook; consider default `p=0.85` instead of 0.75 if a clean default seed-42 demo is desired (at 0.75 seed 42 has 3 low-degree suppliers; at 0.85 it has none).

## Matching — side panel, consent table, method inputs, and solver controls (2027-01-01)

- **Consent sheet (R3):** standing pair-level `Matching_Acceptable_Pairs` with columns `buyer_id, supplier_id, buyer_consents, supplier_consents, is_acceptable`; no year column; filtered by industry and target-year qualification. G1 default `p=0.85`, stream 11.
- **Method comparison inputs (R5):** M1 native inputs as primary — TOPSIS/VIKOR use raw ratings, Fuzzy TOPSIS uses expert-specific fuzzy ratings; report/defence must clearly state that method differences include both algorithm and input-rating effects; M2 harmonised sensitivity optional later.
- **Settings location (R7):** the new **Matching layer side panel** holds all matching settings and sends them with API requests; defaults in code; workbook remains 18 sheets. The deleted **Matching Graph** will be restored later and share the same matching state/settings/results.
- **Solver time limit (R10):** default 300 seconds; user can change it; a “no limit” option is available with a warning message and a stop/cancel button.
- **Tie handling (R8):** plain ID tie-break rejected as too shallow; explore tie-aware weak-preference stable matching (or data-driven secondary criterion) before finalising; user asked to invent/consider a better way.

## Matching — tie-handling, history, M2, and Gale–Shapley priority (2027-01-01)

- **Preference tie-break (R8-1):** data-driven, not arbitrary ID: primary composite satisfaction descending; if equal (rounded to 12 decimals), compare candidates lexicographically on the judge's own criteria ordered by criterion weight descending, direction-aware multi-year weighted raw criterion values; entity ID only as final fallback if all data identical. Report tie diagnostics and run tie-sensitivity checks.
- **Equal-Z solver ties (R8-2):** later confirmed 2027-01-01 as a three-stage lexicographic solve; see the final matching note section below.
- **Solve history:** Interpretation A confirmed — save every solve (settings, engine, status, fallback reason, results) to history file/database and restore the history page.
- **M2 harmonised sensitivity:** user confirmed it will be done in Step 8 (not optional): run TOPSIS and VIKOR on defuzzified fuzzy ratings to compare methods on identical input alongside M1 primary.
- **Gale–Shapley priority:** explicitly deferred for now, but definitely to be applied later; build our own 0–1 IP model first “the right way”. GS proposer side/capacity-clone choices can be settled when GS work starts.
- **MIP gap:** explanation pending user choice; recommend selectable default `0` exact with warning if changed (approximate solution).

## Matching — MIP gap and equal-Z tie notes (2027-01-01)

- **MIP gap decision (G-selectable):** default gap `0` ensures the returned matching is proven optimal (`Z = Z*`) for reproducible Gurobi vs HiGHS comparison. User can change the gap (`> 0`) for approximation on larger markets; when `gap > 0` the system must show **“Approximate solution — not proven optimal”** and display achieved gap and upper bound. Report/defence should explain `gap = (UB − Z_best)/|UB|`, the tradeoff between proven optimality and speed, and label approximate runs clearly.
- **Equal-Z solver ties (R8-2):** confirmed as three-stage lexicographic solve — see final section below.

## Matching — R8-2 three-stage tie objective CONFIRMED and worked-example requirement (2027-01-01)

- **R8-2 confirmed:** three-stage lexicographic solve: Stage 1 maximize total welfare `Z`; Stage 2 fix `Z = Z*` and maximize total matched pairs `Σ x_bs` (S1); Stage 3 fix `Z = Z*` and `M = M*`, maximize distinct matched companies `Σ_b m_b + Σ_s m_s` (S2) using binary indicators `m_b`, `m_s` bounded by the matched-pair variables. All original capacity/fullness/stability/consent constraints stay enforced. If still tied after Stage 3, report tie diagnostics and use only a documented canonical last-resort rule for reproducible output.
- **Defence explanation:** priority semantics are lexicographic — `Z` is never sacrificed; among equally optimal welfare matchings, fill more places; only when both welfare and pair count are tied, spread matches across more distinct companies.
- **Detailed worked example required:** user requested a step-by-step mathematical worked example with every detail traceable to actual system outputs (inputs → scores `u,v,w` → constraints → Stage 1 `Z*` → Stage 2 `M*` → Stage 3 `D*` → final verification). Specification: [[Matching_Worked_Example_Plan]].
