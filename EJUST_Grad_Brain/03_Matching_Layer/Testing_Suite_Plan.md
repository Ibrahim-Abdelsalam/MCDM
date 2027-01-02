---
title: Whole-Project Testing Suite Plan (Step 8)
tags: [testing, matching, quality, defence, step-8]
updated: 2027-01-02
---

# Step 8 — Whole-Project Testing Suite Plan

> Requested 2027-01-01: comprehensive testing suite for the **whole project in every detail** to check. This is Step 8 of the matching rebuild roadmap (see [[Matching_Replan_Open_Decisions]]). It must verify both old Phase 1 behavior and new Phase 2 matching behavior, plus all decision constraints and defence assumptions.

## 0. Test principles and guardrails

- Never modify/regenerate the 5 frozen `.xlsx` fixtures; verify their hashes are unchanged before/after every run.
- Never change existing RNG stream IDs (`entities=1, events=2, raw=3, ahp=5, dematel=6, ratings=7, matrix=10`); only add `matching=11`.
- Keep `Config!$B$2` (`tfn_delta` anchor) and the existing seed-42 Consumer Goods 2023 assertion intact (update only intentional 17→18 sheet count assertions).
- Every test run reported with exact pass/fail/skip counts and command used.
- Test both clean default seed-42 (`p=0.85`) and edge/error paths (`p=0.75`, low-degree, infeasible, forced solver failure).

## 1. Data generator and workbook tests

- Workbook sheet list/count: **18 sheets** (17 existing + `Matching_Acceptable_Pairs`), exact names, order, column schemas/dtypes, row counts.
- 17 original sheets plus the new 18th `Matching_Acceptable_Pairs`: deterministic same-seed equality, different-seed divergence, existing columns/data unchanged except intentional new `capacity` columns on `Buyers`/`Suppliers`; capacity ranges and consent consistency/same-industry coverage verified; frozen fixtures untouched.
- Capacities: integer range `buyers {2,3,4,5}`, `suppliers {1,2,3,4}`; independent of `company_size`; generated from `STREAMS["matching"]=11`; same seed same values; different seed varies; no effect on existing streams (compare old sheets byte-for-byte against pre-change generation where expected).
- `Matching_Acceptable_Pairs`: standing pair-level table `buyer_id, supplier_id, buyer_consents, supplier_consents, is_acceptable`; mutual rule `is_acceptable == (buyer_consents and supplier_consents)`; G1 default `p=0.85` configurable; deterministic same seed; no cross-industry acceptance; sheet counts/preview/read-only UI; API override leaves stored sheet unchanged.
- Low-degree validation: seed 42 default `p=0.85` clean; `p=0.75` raises structured `LOW_DEGREE_ACCEPTABLE_SET` with exact low-degree IDs/counts (`SUP-00008`, `SUP-00011`, `SUP-00013` in prototype) and dynamic `recommended_fixes`; test buyer-side low-degree too; test low-degree in historical scored year; test dynamic recommendation `p` search; test message never hard-coded.
- Qualification/activity/year logic: gate fail `< 4.0`, any failed gated criterion marks company-year unqualified, deactivation stops ratings/qualification rows, missing historical years, `MIN_COMPANIES=2` guard, same-industry filtering.
- Workbook round-trip: write/read Excel retains 18 sheets, columns, formulas/metadata (`Config!$B$2` values), API download filenames/CSV export; validation script `scripts/validate_data.py --seeds 1 42 123` updated and passing.

## 2. Phase 1 MCDM regression tests

- Unit tests for AHP, Fuzzy AHP (`tfn_delta`), DEMATEL, TOPSIS, Fuzzy TOPSIS, VIKOR (weights, eigenvector, consistency, ideal points, normalisation, defuzzification, scores/ranges).
- Existing frozen Excel validation fixtures and current Phase 1 tests; no behavioural change from new sheet/capacity columns.
- Existing APIs (`/api/weights`, `/api/solve`, `/api/dematel`, `/api/compare`, `/api/generator`, `/api/matching/scores`, etc.) schemas/status codes; seed-42 Consumer Goods 2023 assertion.
- Numeric invariants: weights sum to 1; satisfactions finite/in `(0,1]`; VIKOR `v` behavior; handling of zero norms/degenerate inputs; deterministic outputs.

## 3. Matching input builder tests (Phase 2 Step 1–2)

> **Implemented 2027-01-02 (`0543795`):** `tests/test_matching_builder.py` covers O3a (all 3 methods, both sides), D1 renormalisation and historical-year gaps, low-degree structured errors (seed-42 `p=0.75`, buyer-side and historical-year synthetic cases, dynamic p recommendation/repair), capacities, multi-year settings, VIKOR `v`/`omega`, R8-1 tie-break and diagnostics, frozen-instance/validation checks. Full suite **678 passed, 5 xfailed, 12 warnings**.

- O3a scoring: each buyer's matrix includes only mutually acceptable qualified suppliers; each supplier's matrix includes only mutually acceptable qualified buyers; non-consenting partners excluded from normalisation/ideal points; both sides compare against owned weights/ratings.
- Three methods (`TOPSIS`, `VIKOR`, `FUZZY_TOPSIS`), `weight_source` (`fuzzy_ahp` default / `crisp_ahp`), VIKOR `v` default 0.5, `score_floor=1e-4`; P7 M1 native inputs primary; **M2 harmonised sensitivity required in Step 8** (TOPSIS/VIKOR also on defuzzified fuzzy ratings) and must be tested.
- D1 multi-year: default `n_years=3`, weights `[0.2,0.3,0.5]`, selectable 1–3; unqualified historical years skipped and weights renormalised (no zero-fill); target-year qualification; same-industry; no future-year leakage.
- Consent/settings/filters: all manual override validation; industry/year/p changes invalidate cache; request with low-degree company returns structured error before solver runs.
- `MatchingInstance`: frozen dataclass/fields `B,S,A,u,v,w,q_b,q_s`, strict preference orders using data-driven tie-break (primary score; equal -> lexicographic criteria vector by the judge's criterion weights, direction-aware raw values, same scored years/weights; entity_id only final fallback when all data identical), `S_b+(s)`/`B_s+(b)`; worked numeric assertions against hand-computed TOPSIS/VIKOR/Fuzzy TOPSIS; tie diagnostics.

## 4. Matching solver tests

- IP formulation: worked example `Z = 1.55`, matched `{(B1,S1),(B1,S2)}`; 4×4 example `Z = 5.10`; capacity C1–C2, fullness C3–C4, stability C5, binary C6.
- Three-stage tie rule (R8-2 confirmed): Stage 1 max `Z`; Stage 2 fix `Z=Z*` (tolerance documented) max `M=Σ x_bs`; Stage 3 fix `Z=Z*, M=M*` max `D=Σ_b m_b + Σ_s m_s` with indicator constraints `m_b ≥ x_bs`, `m_b ≤ Σ_s x_bs`, `m_s ≥ x_bs`, `m_s ≤ Σ_b x_bs`; construct explicit equal-`Z*` candidates to verify Stage 2 picks more pairs and equal-`Z*`/equal-`M*` candidates to verify Stage 3 picks more distinct companies; confirm tight tolerance does not change `Z*`; tie diagnostics when still tied.
- **Detailed system-generated worked example (user request 2027-01-01):** automatically verify a small actual-system instance end-to-end with hand arithmetic for scores→`u/v/w`→C1–C6→Stages 1–3, source-traceable numbers, report exhibit, and reproducible script; full spec/checklist in [[Matching_Worked_Example_Plan]].
- `verify_stability`: no blocking pair check agrees with brute-force enumeration on random small markets; invalid matches caught.
- Engines: Gurobi primary via `gurobi_runtime.py` (`gurobi_env`/`gurobi_model`); forced Gurobi failure falls back to HiGHS and records `engine_used`, `fallback_used`, `fallback_reason`; both fail → distinct `MODEL_INFEASIBLE` vs `SOLVER_ERROR` with both engine messages/statuses; successful fallback; time-limit/non-optimal handling; deterministic outcome across engines with tie rule.
- All 3 methods solved separately and comparison data outputs; `omega` boundaries 0/1 and 0.5; `v` variation; equal-Z multiple optima behavior (three-stage R8-2: `Z` → pairs → distinct companies); data-driven tie-break tests (equal composite score with different criterion values, cost vs benefit direction, multi-year weights) plus tie sensitivity; MIP gap exact/approximate warnings and time-limit/no-limit stop behavior.
- Gale–Shapley baseline (when built): buyer-proposing and supplier-proposing variants with capacity clones; validity, capacity, stability; agreement on stable matchings in small markets; IP-vs-GS comparison output.

## 5. API tests

- Endpoint contracts: acceptable-pairs preview, scores, solve, three-method comparison, industries/years; request validation and defaults; no state mutation from read-only preview; consistent response schema.
- Error handling: 422 `LOW_DEGREE_ACCEPTABLE_SET` with offending IDs/sides/years/counts + `recommended_fixes`; 422 invalid year/industry; `MODEL_INFEASIBLE` vs `SOLVER_ERROR` classification; API override consent pairs/parameters.
- Cache behavior: same request cached; changed year/industry/`p`/consent/weights/method/`omega`/`v` invalidates key; concurrency/thread-safety.
- History: every solve saved (file/database) with full settings/engine/status/fallback reason/result; history page/API lists and reloads entries; clearing/read-only behavior; old history behavior restored.
- Workbook endpoints: 18 sheets reflected in overview/list/preview/export; existing generator API tests updated only for intended sheet/capacity changes.

## 6. Frontend and UI tests

- `npx tsc --noEmit` and `npm run build` clean; no unused/import errors.
- Browser smoke/functional checks: generator screen shows new sheet/capacity; Matching page controls (year, industry, method, weight source, year weights, `omega`, VIKOR `v`, `p` if exposed) submit correctly; consent table preview read-only; dynamic low-degree error card shows offending companies and recommended edit actions; solve shows three-method comparison tables/pair matrix/company table; stable/infeasible/solver-error states clear; export/download if present.
- Check navigation/sidebar regrouped (Data Setup / MCDM Analysis / Two-Sided Matching), existing pages (Weights, DEMATEL, Ranking, Compare, Generator, Partner Rankings) still render; light/dark and responsive sanity; browser console/network errors checked.

## 7. End-to-end, regression, and performance

- Full `pytest` suite including `tests/test_gurobi_runtime.py`, data generator, API, all MCDM tests, matching tests; record exact `passed/failed/xfailed/skipped`.
- Full workflow test: generate workbook seed 42 default (18 sheets, capacities, consent `p=0.85`) → Phase 1 weights/scores → matching O3a inputs → Gurobi/HiGHS solve all 3 methods → comparison/UI; repeat with `p=0.75` to verify dynamic error path.
- Performance/scale: default 15×5, larger 30×8/all industries, worst-case `3|A|` binaries; solve time/memory; model-size guard/timeout behavior.
- Determinism: same seed/settings twice gives identical workbook, scores, consent, matching; fallback engine agrees with primary when tie rule fixed.
- Guardrail diffs: frozen fixtures unchanged hashes; streams 1–10 IDs unchanged; `Config!$B_2` intact; seed-42 existing test unchanged; git status/branch check; no secrets added.

## 8. Sensitivity and defence evidence tests

- Planned threshold sensitivity (`min_u`/`min_v` on top of consent) implemented and tested; report accepted-pair counts/matched pairs/`Z`/stability changes.
- G1 `p` sweep (e.g. 0.75, 0.80, 0.85, 0.90), capacity range sweep, `omega` sweep, year-weight/window sweep, P7 M2 harmonised sensitivity (required), tie-break permutations.
- Save reproducible result tables/artefacts for report/defence; verify numbers cited in `Defence_Notes.md` match code/test outputs; produce the detailed [[Matching_Worked_Example_Plan]] system-generated exhibit.

## 9. Acceptance checklist and commands

- [ ] All test suites pass; any known xfail/skip documented with reason.
- [ ] Frozen fixtures untouched; existing 7 streams unchanged; `Config!$B_2` and seed-42 assertion intact.
- [ ] `pytest` full report recorded; `scripts/validate_data.py --seeds 1 42 123` passes.
- [ ] `cd frontend && npx tsc --noEmit && npm run build` passes; browser smoke clean.
- [ ] All 8 roadmap steps and decision constraints have explicit test coverage.
- [ ] Detailed system-generated [[Matching_Worked_Example_Plan]] exhibit produced and checked.
- [ ] Sensitivity tables reproducible for report/defence.

Reference commands:
```bash
/opt/anaconda3/bin/python -m pytest -q
/opt/anaconda3/bin/python -m pytest -q tests/test_gurobi_runtime.py
/opt/anaconda3/bin/python scripts/validate_data.py --seeds 1 42 123
cd frontend && npx tsc --noEmit && npm run build
git diff --stat -- tests/*.xlsx
```

## Related
- [[Matching_Replan_Open_Decisions]]
- [[Defence_Notes]]
- [[Agenda_And_Status]]
- [[Matching_Model_Notes]]
- [[Matching_Worked_Example_Plan]]
