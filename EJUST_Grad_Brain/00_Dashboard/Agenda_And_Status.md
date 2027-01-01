# Agenda & Status

Updated: 2027-01-01

## Matching Layer Rollback to Partner Rankings (`34bebe5` on `MCDM-MATCH`, 2026-12-31)
- **Current state (2027-01-01, `86d0a2e` + `e342acc`):** `scores.py` remains for Partner Rankings; **1 expert per organization** with company-level AHP/Fuzzy AHP weights and ratings; no solver layer, `Terminated_Pairs`, or matching history; 17 sheets / 7 streams. The replan open-decisions note now reflects that company-level weights already exist (decision 5 updated).
- Aborted an unfinished `git cherry-pick 133ed2b`, restored working tree to `133ed2b`, and deleted the 4 files added in `f79c231` (`history.py`, `matching_history.jsonl`, `SolverHistory.tsx`, `MatchingHistoryPage.tsx`). Rebased onto `origin/MCDM-MATCH` (`4f7ecde`) as commit **`34bebe5`** (single-repo shared brain layout preserved).
- Stripped out the matching solver layer (`solvers.py`, `market.py`, `scripts/run_matching.py`, `POST /api/matching/solve`, `GET /api/matching/judgments`), `Terminated_Pairs` (18 → **17 sheets**, removed `STREAMS["matching"] = 11` keeping original 7 streams), `JudgmentEditor` / `with_judgments`, `TerminatedPairsEditor`, `MatchResults`, `CompanyPlaces`, `MethodPanel`, and the `"How alike the methods order the partners"` Spearman table.
- Switched `PANEL_SIZE` from `5` to **1 expert per organization** in `app/core/data_generator.py` and `scripts/validate_data.py` (with UI wording updated across `JudgeSelector`, `GeneratorPage`, `WeightsPage`, `FuzzyTopsisExpertPairwiseCard`, and `FuzzyTopsisStepsCard`).
- Kept for the small Automotive example (15 suppliers / 5 buyers): per-entity AHP/Fuzzy AHP weights, `JudgeSelector`, the Fuzzy TOPSIS workbook-ratings fix, and a clean **Partner Rankings** view (`MatchingPage.tsx`, `/api/matching/scores`, `/api/matching/industries`) showing buyer→suppliers and supplier→buyers rankings across TOPSIS, VIKOR, and Fuzzy TOPSIS.
- **Criteria Weights & 1-expert-per-organization UI update (`34bebe5`):** Deleted redundant `ExpertAverageWeights.tsx` (Crisp AHP Output 3 table) and removed the Fuzzy AHP panel-average table. Added `MatrixOrganizationSelector` (`Judged by Buyer` / `Judged by Supplier` dropdown following the sidebar's **Target Evaluation Pool**, plus explicit `"Weighting Supplier/Buyer criteria to evaluate Suppliers/Buyers"` subtitle and expert metadata) to both the Crisp AHP and Fuzzy AHP pairwise matrices in `WeightsPage.tsx`, with each selected organization's output criteria weights table immediately below its matrix. Updated `MCDMContext.tsx` (`switchRole` keeps generated workbook scenario loaded), `JudgeSelector.tsx`, `FuzzyTopsisExpertPairwiseCard.tsx` (removed 5 fabricated fallback experts), `FuzzyTopsisStepsCard.tsx` (`1 per company`), and docstrings.
- Verification: `python3 -m pytest -q --ignore=tests/test_gurobi_runtime.py` → **637 passed, 5 xfailed, 12 warnings** (`tests/test_gurobi_runtime.py` skipped: `gurobipy` not installed in `/opt/anaconda3`); `python3 scripts/validate_data.py --seeds 1 42 123` → **ALL CHECKS PASSED**; `cd frontend && npx tsc --noEmit && npm run build` → succeeded. Frozen `tests/*.xlsx` untouched.
- **Sidebar regrouped (`86d0a2e`, 2026-12-31):** Restored grouped sidebar navigation after peer rollback: **Data Setup** (Criteria Definitions, Data Generation), **MCDM Analysis** (Criteria Weights, DEMATEL Causal, MCDM Ranking, Method Compare), **Two-Sided Matching** (Partner Rankings); removed the **Quick Scenarios** demo buttons and unused sidebar imports. `tsc --noEmit` and `npm run build` passed.

## Matching Commit `133ed2b` (historical, pulled & audited 2026-12-31)
- `origin/MCDM-MATCH` and local `MCDM-MATCH` are at `133ed2b` ("Add company experts and the buyer-supplier matching layer"); working tree clean.
- Implements Phase 2 end-to-end: company-level expert panels, 18-sheet generator with `Terminated_Pairs`, company scores over 3 weighted years, Gale-Shapley both sides, 0–1 IP via SciPy/HiGHS, `/api/matching`, `MatchingPage`, editable judgments, `Judged by` selector.
- Resolves the 4 open matching decisions (see [[Matching_Model_Notes]]); default market now 15 suppliers / 5 buyers Automotive; matching uses HiGHS, not `gurobi_runtime.py`; old default/seed tests updated.
- Audit verdict: core IP/GS/stability logic matches the proposed model; matching tests **46 passed, 1 warning** after fixes; full suite **673 passed, 5 xfailed**. Non-blocking findings and interpretation checks in [[Matching_Layer_Audit_2026-12-31]].
- Follow-up decisions (2026-12-31): fixed #1 (independent 0–1 solves, separate `model_error` / `no_stability_error`, plus persistent solve history in `app/data/matching_history.jsonl`, `GET /api/matching/history`, and dedicated sidebar **Solver History** page showing Gale–Shapley/0–1 answers and metadata; sidebar nav grouped into Data Setup, MCDM Analysis, Two-Sided Matching (Quick Scenarios removed); solver selector added: HiGHS default + Gurobi via `gurobi_runtime.py`; matching made manual via **Run matching** button with old results cleared/aborted on input changes), #3 (`total_pairs` + `acceptable_pairs` replace `possible_pairs`), #4 (canonical last-wins judgment edits in score-cache key), #5 (stale spinner fixed with `AbortController` and early-return `setSolving(false)`; `tsc --noEmit` clean). #2 (workbook-wide validation) explained and awaiting user decision. #6 explicitly deferred but must be solved later: `workbookKey`/`tfn_delta` comment and buyer-only `TerminatedPairsEditor` filter.
- Local test server: production build served by uvicorn at `http://localhost:8000`; `app/data/matching_history.jsonl` is now tracked and committed.\n- Matching follow-up work committed and pushed on `MCDM-MATCH` as `f79c231` (“Add matching solver history, solver selection, and manual matching controls”).
- Solver selection DONE (2026-12-31): HiGHS default + Gurobi via `gurobi_runtime.py`. Next if requested: decide #2; revisit deferred #6 before UI polish/defense.
- **Methodological review (2026-12-31):** [[Matching_Model_Methodological_Review_2026-12-31]] — IP mathematically correct, but representational validity not yet established. Critical: near-complete acceptability/positive score floor; historical gate failures encoded as zero satisfaction. Major: cardinal use of relative MCDM scores, arbitrary ID tie-breaking, uncalibrated capacities, choice-set inconsistency, confounded method comparison, inactive/unvalidated `ω` objective. No code changes; 8 missing-information questions listed.
- **Matching Graph page (2026-12-31, uncommitted):** Added a separate sidebar **Matching Graph** tab (`MatchingGraphPage.tsx`, custom SVG `MatchingGraph.tsx`) with matching state lifted into `MatchingWorkspaceContext.tsx` so the table and graph share results and selection across tabs. Fixed two columns with the active Target Evaluation Pool side on the left; all matched/blocking/terminated links with toggles; company and pair hover cards; zoom/pan/fit. Frontend build and browser checks passed; no backend changes. See [[Matching_Layer_Audit_2026-12-31]].
- **Replan direction (2026-12-31):** Peer cleanup will remove nearly everything from `133ed2b`; until then treat the matching layer as absent and replan from scratch. Recorded the required model inputs and their sources in [[Matching_Model_Notes]] under “Replan input contract”: reuse existing Phase 1 company/qualification/rating/expert data; add capacities, acceptability/terminated rule, `omega`, method/weight/year weights, score floor/tie-break settings; derive `B,S,A,u,v,w,ranks,S_b+,B_s+` in a builder. No implementation changes this turn.
- **Replan LaTeX + editable decisions note (2026-12-31):** Created repo-root `matching_input_parameters.tex` (same self-contained style as `matching_model_review.tex`) with parameter tables, Phase 1 data sources, preprocessing settings, persistence/data flow, and a fill-in “Note to Revisit: Open Decisions” section (6 decisions). Created editable vault note [[Matching_Replan_Open_Decisions]] and corrected the Phase 1 caveat: pre-`133ed2b` experts/weights are industry-level, not company-specific. No code changes.
- **Satisfaction input visualization (2026-12-31, uncommitted):** Added `SatisfactionInput.tsx` to Matching page Section 2: flow diagram workbook sheets → company experts' Fuzzy AHP/AHP weights → per-year TOPSIS/VIKOR/Fuzzy TOPSIS → year weights → `u`/`v`, plus side-by-side buyer×supplier heatmaps of `u` and `v` for the chosen method (TOPSIS preview otherwise) with hover scores and terminated-pair hatching. No backend changes; frontend build passed. See [[Matching_Layer_Audit_2026-12-31]].
Master index: [[PROJECT_BRAIN_OBSIDIAN]]
GitHub live progress: [[GitHub_Project_Status]]
CorTeX writing progress: [[CorTeX_Project_Status]]
Brain maintenance protocol: [[Brain_Update_Protocol]] · log: [[Brain_Update_Log]]

## CorTeX Sync (2026-12-30)
- Accessed CorTeX project `Graduation 2` (`prj_8fa28e409c00416aa4b7ff85d2488b6c`) read-only via in-app browser after user Google sign-in.
- `Final_Draft.tex` is a **new 7-chapter report skeleton** with Phase 2 matching sections and updated title, but almost all sections are `[Text Here]`; content still lives in old `Draft_Grad1.tex`.
- CorTeX review on `Draft_Grad1.tex`: **20 undefined-citation items** (19 unique keys) + **199 advisories**.
- Immediate report fixes: migrate content into `Final_Draft.tex`; rewrite §4.5 "Business Variables...Relationships" (removed sheets); fix bibliography; confirm academic year (`2026–2027` vs `2025–2026`).

## GitHub Sync (2026-12-30)
- Connected to `Ibrahim-Abdelsalam/MCDM` via stored git credentials; `origin` fetched. Active branch `MCDM-MATCH` = `origin/MCDM-MATCH` at `ecedf58`; `main` fast-forwarded to `ecedf58` on 2026-12-30. Branch cleanup on 2026-12-30 deleted obsolete `AHP-data-Generator-Validation`, `ahp-fixes-no-company-size`, `preview-schema`, and `Ibrahim-mcdm`, keeping `ahp-weights-fuzzy-pipeline` (`b160a90`, ML refs) and `MCDM-MATCH` unchanged; 3 remote branches remain. On 2026-12-30 history was rewritten and all 8 remote branches force-pushed: personal data removed from history (AGENTS.md, LICENSE, chat_history, old Draft.tex, stress_tests, lock file, test docstrings; result PNG filenames renamed) and commit titles normalized to classic style. Vault not uploaded. See [[GitHub_Project_Status]].
- 16 open / 23 closed issues, no PRs. Projects v2 board **“Graduation Roadmap & Realignment”** is readable via stored Keychain credential (`project, repo` scopes; 32 items; 16 open) — see [[GitHub_Project_Status]] for board fields and dates.
- Board statuses: #7 In Progress; #15 Review; #29/#20/#30/#28/#8/#13 Research/Study; #18/#14/#34/#36/#39/#19/#21 To Do; #11 Optional. Scheduled dates put #28 before #7 and #34/#36/#39 around Jan 3–11; defense Jan 24.
- Milestones: M1 due Nov 11 (overdue, 8 closed/4 open), M2 canceled, M3 due Jan 12 (7 closed/6 open), M4 due Dec 31 (4 closed/1 open), M5 due Jan 24 (3 closed/5 open).
- Critical path: #28 inputs → #7 IP → #34 Gale–Shapley → #36 compare → #39 UI/API → #18 E2E.
- Parallel docs: #8 Sections 1–2, #13 report body/appendices; M1 leftovers: #15, #20, #29, #30.

## Current Repo Snapshot (verified locally)
- `app/core/data_generator.py`: 17 sheets, 7 RNG streams (`entities, events, raw, ahp, dematel, ratings, matrix`). No `matching` stream yet.
- Attrition is fixed **3%** (restored in commit `f5f6af1`, rewritten from old `6897091`, alongside `country`, `organization_type`, `Events_Log`).
- `app/core/gurobi_runtime.py` + `tests/test_gurobi_runtime.py`: done.
- No matching modules (`matching_ip.py`, `matching_gs.py`, `MatchingInstance`) and no matching backend router/UI page yet.
- Frozen Excel validation fixtures in `tests/` are untouched.

## Completed
- [x] Reclaim and install the Gurobi license
- [x] Review `data_generator.py`
- [x] Clean up `data_generator.py` (17 sheets / 7 RNG streams)
- [x] Plan the required input data for matching (see [[matching_implementation_plan]])
- [x] Structure the graduation report draft (`Final_Draft.tex` skeleton in CorTeX `Graduation 2` — see [[CorTeX_Project_Status]])
- [x] Plan the 0–1 IP model

## Next Up (Core)
- [ ] Migrate/rewrite `Draft_Grad1.tex` content into CorTeX `Final_Draft.tex` (§1–§7) for the cleaned 17-sheet repo
- [ ] Fix 20 undefined citations from `Draft_Grad1.tex` and rebuild bibliography
- [ ] Rewrite stale §4.5 ("Business Variables, Expert Judgments, and Relationships") for actual 17-sheet generator
- [ ] Resolve the 4 open matching modeling decisions (see [[Matching_Model_Notes]] / [[Quirks_Checklist]])
- [ ] **#28** Implement matching input data (`STREAMS["matching"] = 11`, capacities, acceptable pairs, satisfaction matrices, `MatchingInstance`)
- [ ] **#7** Implement & stress-test IP model (Gurobi, behind `MatchingSolver` interface)
- [ ] **#29** Review quirks & code-edits list (fix vs. document) — see [[Quirks_Checklist]]
- [ ] **#30** Research real-world evidence for supplier attrition and update fixed 3% → dynamic range
- [ ] **#13** Rewrite the Data Generation section in the graduation report (merged into report body)
- [ ] **#20** Plan DEMATEL integration (where, how, benefit) + go/no-go
- [ ] **#20** Implement DEMATEL integration (if applicable)
- [ ] **#15** Mathematical verification & MCDM integrity tests (`tests/test_mcdm_math.py`)
- [ ] **Step 8** Whole-project testing suite for every detail — see [[Testing_Suite_Plan]] (added 2027-01-01; covers all layers, guardrails, fallback/errors, API/UI, sensitivity; run and report exact results)
- [ ] **#8** Draft Report Sections 1 & 2

## Stretch / M3+ (from GitHub)
- [ ] **#34** Plan & implement Gale–Shapley on the same `MatchingInstance`
- [ ] **#36** Compare & analyze IP vs. Gale–Shapley
- [ ] **#39** Implement matching UI & API endpoints (`MatchingPage`)
- [ ] **#18** End-to-end pipeline & UI testing (due Dec 31 / M3)
- [ ] **#11** Smart contract execution trigger (stretch, M4)
- [ ] **#13** Draft report body, front matter & appendices (Sections 3–7, A–E)
- [ ] **#14/#19/#21** Defense slides, mock rehearsal, defense day

## Matching Rebuild Branch (`matching-rebuild`, 2027-01-01)
- Branched from `MCDM-MATCH` (`9b17680`) to keep `main` and `MCDM-MATCH` untouched.
- Step 0 partial answers: D1 = C+C2 (configurable multi-year, renormalise over qualified years), D2 = generated per-company capacities (mapping pending), D3 = B threshold acceptability (values pending), D4 = A no `Terminated_Pairs`. D5 (satisfaction basis) and D6 (fixed vs selectable preprocessing) remain OPEN pending explanation/decision; see [[Matching_Replan_Open_Decisions]].
- Step 0 update (2027-01-01): D5 = A; D6 partial (all 3 methods compared; v and omega selectable default 0.5; score floor fixed 1e-4; Gurobi primary → HiGHS fallback → clear error; same-industry fixed; weight_source pending explanation); D2 capacity generated per company at registration, independent of `company_size`. Still open: capacity range/storage, D3 threshold form/values/P6 recompute, `weight_source` choice, P7 harmonised-input decision.
- Step 0 update (2027-01-01): D2 finalized (capacity column on Buyers/Suppliers; buyers {2,3,4,5}, suppliers {1,2,3,4}; place = max simultaneous partners; defence note in [[Defence_Notes]]). D3 switched to C explicit consent/deal-breaker list (pending generation/persistence). P6 explanation added (O1/O2/O3; still open). Remaining decisions listed in [[Matching_Replan_Open_Decisions]].
- P6 clarification (2027-01-01): natural company drops come from industry filter, yearly qualification gate (<4.0), deactivation, target-year membership, and historical-year gaps; default seed-42 Automotive 15/5 has none in 2023. The 3 suppliers removed in the earlier worked example were illustrative only. Option-induced drops differ by O1/O2/O3a/O3b; see [[Matching_Replan_Open_Decisions]]. Commit convention: include descriptive commit messages going forward.
- Step 0 update (2027-01-01): P6/O3a selected (exogenous-first per-judge scoring); D3 sheet = new 18th `Matching_Acceptable_Pairs` via stream 11, read-only UI + API override, baseline consent-only with threshold sensitivity noted for next steps/defence; `weight_source` kept selectable default `fuzzy_ahp`. Remaining decisions R1–R10 recorded in [[Matching_Replan_Open_Decisions]]: consent generator G1/G2/G3, O3a low-degree rule, consent year scope/columns, 3-method matching compare, P7 input basis, time-window defaults, settings location, tie/multi-optimum and fallback wording.
- Step 0 update (2027-01-01): R1 consent generation = G1 random mutual, configurable p default 0.75, stream 11, with writing/defence note added. O3a low-degree rule explained (need ≥2 acceptable alternatives per judge per scored year; L1 deterministic repair recommended; pending confirmation). R4 comparison preview added showing TOPSIS/VIKOR/FUZZY TOPSIS top-supplier differences on seed-42 Automotive 2023 and planned comparison tables. Remaining decisions R2/R3/R4-confirm/R5–R9 in [[Matching_Replan_Open_Decisions]].
- Step 0 update (2027-01-01): R2 = L2 validation error with dynamic suggested-edit message (no auto-repair; seed 42 p=0.75 has 3 low-degree suppliers, p=0.85 clean); **default p = 0.85 approved 2027-01-01 (may retune in testing)**; R4 confirmed all-3-method solve comparison; R6 approved 3-year default window; R9 confirmed fallback with distinct model-infeasible vs solver-error messages. Added **Step 8 — Whole-project testing suite** plan in [[Testing_Suite_Plan]] and implementation roadmap steps 1–8. Remaining: R3 consent year scope/columns, R5 P7 input basis, R7 settings location, R8 tie-break/multi-optimum confirm, R10 later details.
- Decision update (2027-01-01): R3 approved standing pair-level consent table; R5 approved M1 native inputs primary (+ P7 caveat; M2 optional later); R7 confirmed settings in Matching layer side panel/API request (18 sheets; future Matching Graph shares state); R10 time limit default 300 s configurable with no-limit warning + stop button; solve history 'yes' needs clarification. R8-1 tie handling open: user rejected plain ID tie-break as shallow; tie-aware weak-stability being explored (see [[Matching_Replan_Open_Decisions]]).
- Decision update (2027-01-01): R8-1 tie-break chosen = data-driven secondary criterion (lexicographic own-weight-ordered criteria values; ID only last resort); solve history Interpretation A confirmed (save all solves + history page); M2 harmonised sensitivity confirmed required in Step 8; Gale–Shapley deferred for now, IP model first; MIP gap explanation given and awaiting choice; R8-2 equal-Z tie option pending.
- Decision update (2027-01-01): MIP gap = G-selectable confirmed (default 0 exact, user-changeable, >0 approximate warning + gap/UB display; writing/defence note added). R8-2 equal-Z two-stage secondary objective direction accepted; recommended secondary measure = maximize total matched pairs Sigma x_bs, pending user choice.
- Decision update (2027-01-01): R8-2 approved = three-stage lexicographic solve: Stage 1 max `Z`; Stage 2 fix `Z*`, max matched pairs `Σ x_bs` (S1); Stage 3 fix `Z*, M*`, max distinct matched companies `Σ_b m_b + Σ_s m_s` (S2). User requires a detailed system-generated worked example with step-by-step mathematics; spec created in [[Matching_Worked_Example_Plan]]. Step 0 fully locked; ready for Step 1 implementation.
