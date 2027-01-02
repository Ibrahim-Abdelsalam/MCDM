# Agenda & Status

Updated: 2027-01-02

## Gurobi Matching Layer Is on `MCDM-MATCH` (2027-01-02)
- PR #40 merged `aca747b` into `MCDM-MATCH` (`ff7620c`), so the solver layer is back: `app/core/gurobi_matching/` (`inputs.py`, `solver.py`, `runner.py`, `history.py`), its router and `GurobiMatchingPage.tsx`. Sections below saying the solver layer is absent are historical.
- Its modelling choices are still **provisional**: matching year only, TOPSIS + crisp AHP company scores, `q_b = q_s = 2`, `omega = 0.5`, every non-terminated same-industry pair acceptable, generated 5% terminated pairs (permanent). The six decisions in [[Matching_Replan_Open_Decisions]] are still unanswered.
- Matching and Gurobi tests in a clean cloud container: **27 passed, 2 failed**; both failures are `test_gurobi_runtime.py` scale tests hitting the size-limited Gurobi license there.
- `EJUST_Grad_Brain/blocking_pairs.md` was committed empty (0 bytes) in `c2c366c`.

## Chapter 1 Introduction Applied to CorTeX (2027-01-02)
- Wrote **Chapter 1 — Introduction** into `Final_Draft.tex` (`prj_8fa28e409c00416aa4b7ff85d2488b6c`; now contentRevision **36**) using the six existing subsections and a concrete disruption → bilateral selection → MCDM/matching gap narrative. **Tone rewrite (rev 34):** replaced robotic/meta phrasing with natural research-paper prose modeled on introductions in `08_Papers/` (concrete opening, flowing transitions, less checklist repetition); 19 citations ↔ 19 bib entries remain verified.
- **Skill-based polish (rev 36):** applied the new `academic-writing-style` skill to Chapter 1 in `Final_Draft.tex`: split overlong sentences/paragraphs, removed ML/RL/blockchain mention to satisfy the skill guardrail, fixed "six MCDM methods" → "five MCDM methods", made contribution narrative thematic, compacted the Report Outline, and sharpened the literature-gap synthesis; still 19 citations ↔ 19 bib entries, no DEMATEL/PRISMA.
- Added an explicit clarification that the Egyptian automotive assembler is an **illustrative composite** grounded in public 2021 events (Ever Given/Suez, semiconductor shortage), not confidential firm data; grounded practitioner context in the prior 2025 E-JUST thesis (Nissan, Nestlé, Al-Ahram, Natpack) without presenting its results as this project's results.
- Replaced the placeholder bibliography with **19 verified `\bibitem` entries** matching 19 unique in-text `\cite` keys; verified no missing/unused keys and no remaining `ref1`/Introduction placeholders. Browser preview resolves citations; CorTeX's undefined-citation review items still belong to old `Draft_Grad1.tex`.
- Report direction kept: Phase 1 implemented on `MCDM-MATCH`; Phase 2 matching planned/team-owned; no stale ML/RL/blockchain or 20-sheet claims. Academic year on title page (`2026–2027` vs `2025–2026`) still unconfirmed.
- **Team wording preference (2027-01-02):** avoid the **PRISMA** label in the report; use "structured literature search and screening" instead. Applied to `Final_Draft.tex` (rev 33): both Chapter 1 mentions removed and Chapter 2 heading changed to **"Review Methodology and Screening"**.
- **DEMATEL omitted at this stage (2027-01-02):** user noted DEMATEL is still not integrated and asked not to mention it now. Removed all 5 Chapter 1 mentions and 2 skeleton headings in `Final_Draft.tex` (rev 35: "Criteria Weighting (AHP and Fuzzy AHP)" and "Criteria Weights and Consistency"); 19 citations ↔ 19 bib entries remain verified.
- Next report task: Chapter 2 Literature Review (screening counts 299 screened / 28 included / 14 core / 2 maybe / 269 excluded / 11 full-text reviewed; no PRISMA label).

## Literature Source Cleanup & Chapter 1 Direction (2027-01-02)
- Indexed `/Users/ibrahim/Downloads/Graduation Papers` in [[Graduation_Papers_Index]]: canonical 32-PDF matching/MCDM library remains `08_Papers/` ([[Paper_Catalog]]); copied useful new docs (`Thesis (2025 Graduation).pdf`, `Search.pdf`, `supply_chain_matching_final_v2.xlsx`) into `08_Papers/Graduation_Papers_Reference/`. **Moved clean archives into vault:** `08_Papers/Grad1_Papers/` (72 PDFs) and `08_Papers/Rank_Validation_Papers/` (23 PDFs). Matching `Papers/` folder duplicates 31/32 vault PDFs (only `295.pdf` vault-only) and stays in Downloads; `Draft Graduation I.pdf` and ML folder marked stale and left in Downloads.
- **Chapter 1 direction locked:** keep six `Final_Draft.tex` subsections; narrative = **concrete real disruption story → bilateral buyer–supplier selection → MCDM and matching gap**; detailed technical/research style; remove stale ML/RL/blockchain/20-sheet content. First generic draft rejected — waiting to pick a concrete real disruption episode using the 2025 thesis practitioner context and/or new materials.
- Academic year (`2026–2027` vs `2025–2026`) and final scope/citation choices still unconfirmed.

## Active Branch Switched Back to MCDM-MATCH (2027-01-02)
- **Team reconsidering matching scope (2027-01-02):** after the simplicity-vs-shallow discussion, the team is reconsidering; Ibrahim requested a plain-language list of the cases/fixes for the discussion. Matching layer is still team-owned on `MCDM-MATCH`; `matching-rebuild` remains paused.
- **Report work while matching is on hold:** preparing Chapter 1 Introduction in CorTeX `Graduation 2`. Handoff note with paste-ready prompt/context created: [[Introduction_Draft_Handoff_2027-01-02]].
- Matching rebuild plan is **on hold**; local working copy switched from `matching-rebuild` back to `MCDM-MATCH`. The team said they will work on the matching layer to prepare it for the solver.
- Checked for team changes since the 2027-01-01 21:00 discussion: no new commits on `MCDM-MATCH` or any remote branch (latest `origin/MCDM-MATCH` is `9b17680`, 2027-01-01 13:31). Existing `matching-rebuild` commits (`fae2b01` Step 1, `0543795` Step 2, `aa92803`/`a15fa0c` notes) remain preserved on that branch.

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
- [ ] **#8** Draft Report Sections 1 & 2

## Stretch / M3+ (from GitHub)
- [ ] **#34** Plan & implement Gale–Shapley on the same `MatchingInstance`
- [ ] **#36** Compare & analyze IP vs. Gale–Shapley
- [ ] **#39** Implement matching UI & API endpoints (`MatchingPage`)
- [ ] **#18** End-to-end pipeline & UI testing (due Dec 31 / M3)
- [ ] **#11** Smart contract execution trigger (stretch, M4)
- [ ] **#13** Draft report body, front matter & appendices (Sections 3–7, A–E)
- [ ] **#14/#19/#21** Defense slides, mock rehearsal, defense day
