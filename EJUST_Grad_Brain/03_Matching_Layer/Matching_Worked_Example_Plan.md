---
title: Matching Worked Example Plan (System-Generated)
tags: [matching, worked-example, report, defence, step-8]
updated: 2027-01-01
---

# Matching Worked Example Plan (System-Generated)

> **Requirement (user, 2027-01-01):** the user approved R8-2 as the **three-stage lexicographic solve** (`Z` → S1 matched pairs → S2 distinct matched companies) and will need a **worked example with step-by-step mathematical solutions in full detail from the actual system**. This note is the deliverable specification to fill from real solver/workbook outputs during Steps 1–3 and Step 8; do not invent final numbers before the system produces them. Linked from [[Matching_Replan_Open_Decisions]], [[Testing_Suite_Plan]], [[Matching_Model_Notes]], and [[Defence_Notes]].

## 1. Objective of the worked example

Demonstrate, with every number traceable to the actual system (workbook / API / solver history), how the matching model moves from raw Phase 1 data to the final stable matching and how the three lexicographic stages operate.

The worked example should be readable both as:
- a **numeric verification test** (hand arithmetic matches solver output), and
- a **report/defence exhibit** (tables + equations + provenance).

## 2. Required content — in order

1. **Provenance and settings**
   - Branch/commit, script/test command used to generate the example, seed, industry, target year, method (`TOPSIS`, `VIKOR`, or `FUZZY_TOPSIS`), `weight_source`, `omega`, VIKOR `v`, year window and weights, consent default `p`, capacity values, solver engine/status/time limit/MIP gap.
   - Workbook sheet/row/column references and source IDs for every input value.

2. **Input market snapshot**
   - Buyers `B`, suppliers `S`, capacities `q_b`, `q_s`.
   - Qualification/active/industry filtering and mutual-consent table rows (`buyer_consents`, `supplier_consents`, `is_acceptable`) used for the chosen market.
   - Acceptable pairs `A` and count `|A|`.

3. **From Phase 1 ratings to pair satisfaction**
   - One buyer example and one supplier example: raw criterion ratings, company criterion weights, direction-aware normalisation, year-by-year method score, D1 skipped-year/renormalisation if applicable.
   - Final `u_bs`, `v_bs`, and `w_bs = ω u_bs + (1 − ω) v_bs` for the worked pair(s), with arithmetic shown step by step.
   - Complete `u`, `v`, `w` tables for the small worked market (or a clearly delimited subset with full machine-readable artefact).

4. **Preference orders and tie-break**
   - Preference order per buyer/supplier for the small market; if a tie occurs, show the R8-1 data-driven lexicographic criterion comparison step by step. State tie diagnostics (counts and fallback if any).

5. **0–1 IP model instance**
   - List binary variables `x_bs, y_bs, z_bs` and counts `3|A|`.
   - Write every C1–C4 constraint with its numeric right-hand side for the worked market; show C5 stability constraints; state C6.
   - Show how `S_b+(s)` and `B_s+(b)` are built from the strict preference orders.

6. **Stage 1 — maximize `Z`**
   - Equation `max Z = Σ w_bs x_bs`, solver result `Z*`, matched pairs, engine/status/gap/upper bound/runtime.
   - Recalculate `Z*` by hand from `w_bs x_bs`; verify capacity and stability with the shared verifier.
   - If multiple equal-`Z*` optima are known or detected, document them here.

7. **Stage 2 — S1 maximize total matched pairs**
   - Add `Z = Z*` (record exact tolerance used and why it cannot admit a worse objective).
   - Objective `max M = Σ x_bs`; result `M*`, matched pairs, solver metadata.
   - Show whether the matching changed from Stage 1; hand-count `M*`.
   - Include the equal-`Z*` tie example: two matchings with `Z*=1.50`, one with `M=3`, one with `M=2`; Stage 2 picks the 3-pair matching.

8. **Stage 3 — S2 maximize distinct matched companies**
   - Keep `Z = Z*`, `M = M*`; add company-served binaries `m_b`, `m_s` for all `b∈B, s∈S`:
     - `m_b ≥ x_bs` for every acceptable `(b,s)`, and `m_b ≤ Σ_{s:(b,s)∈A} x_bs`;
     - `m_s ≥ x_bs` for every acceptable `(b,s)`, and `m_s ≤ Σ_{b:(b,s)∈A} x_bs`.
     - Use `m_b, m_s` rather than existing pair-level fullness switches `y_bs, z_bs`.
   - Objective `max D = Σ_b m_b + Σ_s m_s`; result `D*`, values of every `m_b, m_s`, final matched pairs.
   - Hand-count distinct companies from final pairs and verify against `D*`.
   - Include the S1-tied example: `{(B1,S1),(B1,S2)}` serves 3 companies vs `{(B1,S1),(B2,S2)}` serves 4; Stage 3 picks the 4-company matching with same `Z*` and `M*`.

9. **Final solution verification and reporting**
   - Complete constraint check: capacities C1–C2, fullness C3–C4, stability C5 (no blocking pairs, list blocking check if any), integrality C6.
   - Final `Z`, `M`, `D`, pair list, per-company partners and capacity loads.
   - Tie diagnostics after Stage 3; if still tied, document the canonical last-resort rule and why it was only for reproducibility.
   - Optional robustness: HiGHS fallback matches Gurobi final pairs/objectives; MIP gap/time-limit labels if relevant.
   - Include ready-to-paste report tables/equations and a machine-readable result artefact generated by a reproducible command.

## 3. Planned implementation artefacts

- Small deterministic system-generated fixture/test case in `tests/` with complete hand-calculated expectations for Stages 1–3, indicator constraints, and stability verification. (Planned path; confirm during implementation.)
- Reproducible generator script (e.g. `scripts/run_matching_worked_example.py`, planned) that runs the real matching input builder + solver on a chosen system market and writes a JSON/Markdown/LaTeX exhibit with all intermediate values.
- Link actual produced numbers back into this note and `Defence_Notes.md`; update `Testing_Suite_Plan.md` acceptance status.

## 4. Acceptance checklist

- [ ] Every input number in the worked example is traceable to a workbook cell/API field or solver history entry.
- [ ] Stage 1 `Z*`, Stage 2 `M*`, Stage 3 `D*` are shown with full equations and hand arithmetic matching the solver.
- [ ] The example explicitly illustrates an equal-`Z` Stage 2 choice and an equal-`Z`, equal-`M` Stage 3 choice.
- [ ] Final matching passes C1–C6 and shared stability verifier; tie diagnostics reported.
- [ ] Worked example can be regenerated by a documented command and is included in report/defence artefacts.

## Related
- [[Matching_Replan_Open_Decisions]]
- [[Testing_Suite_Plan]]
- [[Matching_Model_Notes]]
- [[Defence_Notes]]
