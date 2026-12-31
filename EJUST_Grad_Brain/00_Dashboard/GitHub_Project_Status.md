---
title: GitHub Project Status (MCDM)
tags: [github, project-management, issues, milestones, opencode]
updated: 2026-12-30
---

# GitHub Project Status — `Ibrahim-Abdelsalam/MCDM`

## Connection
- **Repo:** `https://github.com/Ibrahim-Abdelsalam/MCDM` (private)
- **Access:** authenticated GitHub REST API using the stored git credential (no `gh` CLI installed locally).
- **Projects v2 board (accessible):** `https://github.com/users/Ibrahim-Abdelsalam/projects/3/views/2`
- **Stored git credential (updated 2026-12-30):** now has `project, repo` scopes; Projects v2 API works from the stored Keychain credential. No token is stored in the vault.
- **API access:** Issues, PRs, labels, milestones, and Projects v2 are readable via the stored Keychain credential.
- **Active branch:** `MCDM-MATCH` at commit `ecedf58` (synced with `origin/MCDM-MATCH`; 2026-12-30). Latest commit adds `AGENTS.md` + `.gitignore` entries for `EJUST_Grad_Brain/` and `.Rhistory`.
- **`main`:** fast-forwarded on 2026-12-30 to `MCDM-MATCH` at `ecedf58` (default branch now matches active line).
- **`ahp-weights-fuzzy-pipeline`:** kept at `b160a90` because it holds the ML reference file `references_ml_extension.bib` (297 lines, 26 entries); `MCDM-MATCH` left unchanged (file not merged into it).
- **Branch isolation policy (confirmed 2026-12-30):** future edits/commits/pushes touch only the branch explicitly named by the user; other branches are left untouched (no bulk pushes, rewrites, or cross-branch updates). Branches still share normal Git ancestor history.
- **Branch audit (2026-12-30):** full branch comparison and cleanup options in [[Branch_Audit_2026-12-30]].
- **Branch dedup (2026-12-30):** deleted remote `TOPSIS-CHANGES` (identical to old `main` at `5af4bcb`) and local `vikor-ahp-fahp-split` (identical to `ahp-weights-fuzzy-pipeline` at `b160a90`).
- **Branch cleanup approved & applied (2026-12-30):** deleted remote `AHP-data-Generator-Validation` (`ae7d019`), `ahp-fixes-no-company-size` (`4042103`), `preview-schema` (`d0b1055`), and `Ibrahim-mcdm` (`15a951f`); deleted local stale `Ibrahim-mcdm` (`22df17b`). Fast-forwarded `main` to `ecedf58`. Kept remote `ahp-weights-fuzzy-pipeline` (`b160a90`, with `references_ml_extension.bib`) and kept `MCDM-MATCH` as is (`ecedf58`). **3 remote branches remain:** `main`, `MCDM-MATCH`, `ahp-weights-fuzzy-pipeline`. Local `web-frontend-fastapi-react` remains untouched (not approved for deletion).
- **History cleanup (2026-12-30):** rewrote all 8 remote branches and force-pushed them to remove personal data from history and normalize commit titles; key new hashes `ecedf58` (MCDM-MATCH), `f5f6af1` (generator restoration), `1accb6b` (Gurobi runtime), `dfcb76a` (ML cleanup). Remote branch `Ibrahim-mcdm` was temporarily preserved at `15a951f` after cleanup, then deleted during the approved branch cleanup; the stale local WIP branch (`22df17b`) was also deleted. Author/committer metadata was intentionally left unchanged at cleanup time; GitHub may still cache old commits by SHA until GC/support purge.
- **PRs:** none open or closed.
- **Issues:** 16 open, 23 closed.

## Projects v2 Board — "Graduation Roadmap & Realignment"

- **Project:** `Graduation Roadmap & Realignment` (private), URL `https://github.com/users/Ibrahim-Abdelsalam/projects/3`
- **Views:** 1 Backlog (table), 2 Kanban (board), 3 Roadmap / Gantt, 4 My items (table), 6 Type (table), 7 Assignees (table)
- **Fields:** Status (`Canceled, Optional, To Do, Research / Study, In Progress, Review, Done`), Priority (`High, Medium, Low`), Category (`Coding & Implementation, Documentation & Thesis, Data & Experiments, UI & Presentation`), Milestone Phase (M1–M5), Start date, Target date, Duration (days), plus standard GitHub fields.
- **Snapshot 2026-12-30 (32 items):** 12 Done, 4 Canceled (M2 ML items #3–#5, #16), 16 open = 1 In Progress (#7), 1 Review (#15), 6 Research / Study (#29, #20, #30, #28, #8, #13), 7 To Do (#18, #14, #34, #36, #39, #19, #21), 1 Optional (#11).

| # | Item | Status | Priority | Category | Start | Target |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| #29 | Review Generator Quirks & Code-Edits List | Research / Study | High | Coding | 2026-12-30 | 2027-01-03 |
| #20 | DEMATEL Integration & Hybrid Criteria Weighting | Research / Study | High | Coding | 2027-01-03 | 2027-01-09 |
| #30 | Replace Fixed 3% Supplier Attrition with Evidence-Backed Range | Research / Study | High | Data | 2027-01-02 | 2027-01-05 |
| #28 | Implement Required Input Data for Matching (MatchingInstance) | Research / Study | High | Data | 2026-12-30 | 2027-01-02 |
| #8 | Draft Report Sections 1 & 2 | Research / Study | High | Documentation | 2027-01-01 | 2027-01-07 |
| #13 | Draft Report Body, Front Matter & Appendices (Sections 3–7, A–E) | Research / Study | High | Documentation | 2027-01-06 | 2027-01-16 |
| #7 | Implement & Stress-Test 0–1 IP Stable Matching Model | In Progress | High | Coding | 2027-01-01 | 2027-01-08 |
| #15 | Mathematical Verification & MCDM Integrity Testing | Review | High | Data | 2026-11-09 | 2026-11-10 |
| #18 | End-to-End Pipeline Integration & UI Testing | To Do | High | Coding | 2027-01-11 | 2027-01-12 |
| #34 | Plan & Implement Gale–Shapley Matcher | To Do | Medium | Documentation | 2027-01-03 | 2027-01-07 |
| #36 | Compare & Analyze IP vs. Gale–Shapley Matching Results | To Do | Medium | Data | 2027-01-08 | 2027-01-10 |
| #39 | Implement Matching UI & API Endpoints (MatchingPage) | To Do | Medium | UI & Presentation | 2027-01-07 | 2027-01-11 |
| #14 | Brainstorming, Defense Slide Deck & Prototype Demo Rehearsal | To Do | High | UI & Presentation | 2027-01-13 | 2027-01-20 |
| #19 | Final Quality Audit & Mock Defense Rehearsal | To Do | High | Documentation | 2027-01-20 | 2027-01-23 |
| #21 | Graduation Defense Day | To Do | High | UI & Presentation | 2027-01-24 | 2027-01-24 |
| #11 | Smart Contract Execution Trigger (Stretch) | Optional | Low | Coding | 2026-12-25 | 2026-12-29 |

## Milestones & Progress
| Milestone | Due | Status (from issues) | Key content |
| :--- | :--- | :--- | :--- |
| **M1: MCDM & Data Engine** | 2026-11-11 (overdue) | 8 closed / 4 open | Closed: generator audit/cleanup, weighting trio, ranking trio, benchmark, schema freeze, DEMATEL plan/impl. Open: #15 math verification, #20 DEMATEL integration plan+go/no-go, #29 quirks review, #30 attrition range. |
| **M2: ML Benchmark [CANCELED]** | 2026-11-19 | Canceled | #3–#5, #16 closed as obsolete. |
| **M3: Matching Phase** | 2027-01-12 | 7 closed / 6 open | Closed: Gurobi license (#22), plan input data (#25), plan IP (#27), matching lit screening (#6), plus duplicate-merges (#17, #35, #37). Open: #28 inputs, #7 IP, #34 Gale–Shapley, #36 IP vs GS, #39 Matching UI/API, #18 E2E. |
| **M4: Platform, Blockchain & E2E** | 2026-12-31 (tomorrow) | 4 closed / 1 open | Closed: #12 FastAPI+React DSS platform. Open: #11 smart contract trigger (stretch). E2E testing tracked under #18 (M3). |
| **M5: Documentation, Brainstorming & Defense** | 2027-01-24 | 3 closed / 5 open | Closed: outline (#26), data-generation rewrite merged into #13, results chapter merged into #13. Open: #8 Sections 1–2, #13 report body/appendices, #14 slides/demo, #19 mock defense, #21 defense day. |

## Open Issues (16)
| # | Title | Milestone | Labels |
| :--- | :--- | :--- | :--- |
| [#39](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/39) | [Phase 3] Implement Matching UI & API Endpoints (MatchingPage) | M3 | — |
| [#36](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/36) | [Phase 3] Compare & Analyze IP vs. Gale–Shapley Matching Results | M3 | — |
| [#34](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/34) | [Phase 3] Plan & Implement Gale–Shapley Matcher | M3 | — |
| [#30](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/30) | [Phase 1] Replace Fixed 3% Supplier Attrition with Evidence-Backed Range | M1 | core-next-up |
| [#29](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/29) | [Phase 1] Review Generator Quirks & Code-Edits List (Fix vs. Document) | M1 | core-next-up |
| [#28](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/28) | [Phase 3] Implement Required Input Data for Matching (MatchingInstance) | M3 | core-next-up |
| [#21](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/21) | [Phase 5] Graduation Defense Day | M5 | — |
| [#20](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/20) | [Phase 1] DEMATEL Integration & Hybrid Criteria Weighting (Plan + Conditional Impl) | M1 | enhancement, core-next-up |
| [#19](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/19) | [Phase 5] Final Quality Audit & Mock Defense Rehearsal | M5 | — |
| [#18](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/18) | [Phase 3] End-to-End Pipeline Integration & UI Testing | M3 | — |
| [#15](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/15) | [Phase 1] Mathematical Verification & MCDM Integrity Testing | M1 | — |
| [#14](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/14) | [Phase 5] Brainstorming, Defense Slide Deck & Prototype Demo Rehearsal | M5 | — |
| [#13](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/13) | [Phase 5] Draft Report Body, Front Matter & Appendices (Sections 3–7, A–E) | M5 | documentation, core-next-up |
| [#11](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/11) | [Phase 4] Smart Contract Execution Trigger (Stretch) | M4 | — |
| [#8](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/8) | [Phase 5] Draft Report Sections 1 & 2 (Introduction & Literature Review) | M5 | — |
| [#7](https://github.com/Ibrahim-Abdelsalam/MCDM/issues/7) | [Phase 3] Implement & Stress-Test 0–1 IP Stable Matching Model (Gurobi) | M3 | core-next-up |

## Issue Details / Acceptance Criteria (core next-up)
- **#28 Matching inputs:** add `STREAMS["matching"] = 11`; `generate_capacities()`, `generate_acceptable_pairs()`, `build_satisfaction_matrices()`, `build_matching_instance()` frozen `MatchingInstance`; keep `Config!$B$2`; existing Phase 1 outputs unchanged.
- **#7 IP model:** `app/core/matching/` with `MatchingSolver`, `MatchingResult`, `verify_stability()`, `IPStableMatcher` using `gurobi_runtime.py`; tests `tests/test_matching_ip.py` (worked example `Z = 1.55`, matched `{(B1,S1),(B1,S2)}`, zero blocking pairs, ω = 0/0.5/1, reproduc.; simulation 100 seeds, capacity quotas, degenerate/tied cases).
- **#34 Gale–Shapley:** buyer-/supplier-proposing many-to-many deferred acceptance on the same `MatchingInstance` + deterministic tie-break; tests for zero blocking pairs, capacities, reproducibility.
- **#36 Compare IP vs GS:** objective Z, blocking pairs, avg satisfaction, avg rank, capacity fill, runtime on identical instances; verdict documented for Chapter 5.
- **#39 UI/API:** `GET /api/matching/status`, `POST /api/matching/solve`; `MatchingPage` in Sidebar/App; model-agnostic results/diagnostics view.
- **#29 Quirks:** recorded fix-vs-document decision for every quirk (incl. >10.0 baselines right-censoring, `Config!$B$2`, RNG shifts + seed-42 test, country/size refs, column widths, validator, stale labels).
- **#30 Attrition:** literature-backed dynamic range replacing fixed 3%, cited in code + thesis notes.
- **#20 DEMATEL:** go/no-go plan (where, how, benefit) before conditional alpha-blended weight/DANP/fuzzy implementation.
- **#15 Math verification:** `tests/test_mcdm_math.py` — reciprocity, CR ≤ 0.10, weight normalization, VIKOR C1/C2.
- **#13 Report:** front matter + Sections 3–7 + refs + appendices A–E; includes data-generation rewrite and results chapter; align GS subsections with #34/#36.
- **#8 Report Sections 1–2:** all subsections 1.1–1.6, 2.1–2.6 + citations.
- **#18 E2E:** full pipeline through Matching + FastAPI/React UI; all pages load; edge inputs; optional blockchain trigger.

## Planning Notes
- **Immediate gate:** confirm the 4 open matching decisions (see [[Matching_Model_Notes]]) before touching #28.
- **Critical path to Jan 12 (M3):** #28 → #7 → #34 → #36 → #39 → #18.
- **Parallelizable doc/core:** #8/#13 can proceed while matching is built; #29/#30/#20/#15 are M1 tasks still open (M1 due date already passed).
- **Next deadlines:** M4 Dec 31 (tomorrow; #11 stretch), M3 Jan 12, M5 Jan 24 (defense).

## Related
- [[PROJECT_BRAIN_OBSIDIAN]]
- [[Agenda_And_Status]]
- [[Matching_Model_Notes]]
- [[Quirks_Checklist]]
