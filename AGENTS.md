# AGENTS.md — Graduation Project (MCDM + Two-Sided Matching DSS)

OpenCode auto-loads this file. Read it as the authoritative orientation for this repository.

- **Assistant name:** **Epsilon (ε)** — the user's chosen name for this assistant; use it when referring to yourself.
- **Code-parameter explanation rule (always):** Whenever anyone asks where a specific parameter, variable, score, or term comes from in the code, always answer with (1) the exact file path and line number from the current working tree, (2) the mathematical equation or definition used at that line, and (3) a concrete worked example using actual numbers/formulas and stating where each input value comes from. Never answer with prose or an equation alone; if the code state changed after cleanup/replan, state which branch or working-tree state the line numbers refer to.

## 1. Project Identity & Scope

- **Domain:** Two-sided **Supplier–Buyer Decision Support System (DSS)** across **7 industries**, years **`2018–2023`**, **9 supplier criteria (`S1–S9`)** and **9 buyer criteria (`B1–B9`)**, qualification gate **`< 4.0`**.
- **Phase 1 (Implemented):** AHP, Fuzzy AHP, DEMATEL, TOPSIS, Fuzzy TOPSIS, VIKOR.
- **Phase 2 (Next Up):** Many-to-many stable matching comparing **Gurobi 0–1 IP** vs. **Gale–Shapley** baselines on a shared frozen `MatchingInstance`.

## 2. Live Repo State (Verified on the active development line)

- **Recent commits:**
  - `Restore country, organization_type, Events_Log, and 3% supplier attrition`
  - `Add managed Gurobi runtime context managers and verification tests`
  - `Remove cancelled ML sheets, columns, scripts, and legacy datasets`
- **Important:** Google Drive (`Graduation Papers/MCDM/`) holds an **older pre-cleanup 20-sheet snapshot** (Oct–Nov 2026). **Never** assume Drive matches this repo. Always treat this local repo as truth.
- **Workspace note:** treat this repository as the canonical working copy, even if external shortcuts or symlinks point here.

## 3. Codebase Map (Exact Modules)

### Data & Pipeline (`app/core/data_generator.py`, `scripts/`)
- **17 workbook sheets:** `Criteria`, `Suppliers`, `Buyers`, `Supplier_Ratings`, `Buyer_Ratings`, `Qualification`, `Events_Log`, `Experts`, 6 `AHP_*` sheets, `Config`, `DEMATEL_Direct`, `Fuzzy_TOPSIS_Scale`, `Fuzzy_TOPSIS_Ratings`.
- **7 RNG streams (DO NOT alter existing stream IDs):**
  ```python
  STREAMS = {"entities": 1, "events": 2, "raw": 3, "ahp": 5, "dematel": 6, "ratings": 7, "matrix": 10}
  ```
- **Planned Phase 2 stream:** add `"matching": 11` only when implementing matching inputs.
- **Key helpers in `data_generator.py`:** `_rng`, `_generate_entities`, `_generate_events`, `_generate_ratings`, `_qualification`, `_generate_experts`, `saaty_value`, `linguistic_value`, `tfn_from_judgment`, `eigen_metrics`, `rounded_weights`, `_generate_ahp`, `_average_weights`, `_fuzzy_pairwise`, `_generate_dematel`, `rating_band`, `_generate_fuzzy_ratings`, `generate_sheets`, `write_workbook`, `_store_formula_values_and_fix_metadata`, `workbook_filename`, `generate_workbook`, `expert_weight_scenarios`, `generate_decision_matrix`.
- **Scripts:** `scripts/generate_data.py`, `scripts/validate_data.py`, `scripts/run_mcdm_pipeline.py`, `scripts/topsis_check.py`, `scripts/vikor_check.py`.
- **Current attrition:** fixed **3%** (pending literature-backed dynamic range task).
- **Config anchor:** preserve `Config!$B$2` for `tfn_delta` formulas.

### MCDM & Gurobi Core (`app/core/`)
- `ahp.py`, `fuzzy_ahp.py`, `dematel.py`, `topsis.py`, `fuzzy_topsis.py`, `vikor.py`
- `solver_engine.py`, `criteria.py`, `normalizer.py`, `company_manager.py`, `dataset_generator.py`, `exceptions.py`
- `gurobi_runtime.py`: exports `GurobiStatus`, `gurobi_env(...)`, `gurobi_model(...)`, `check_gurobi_status(*, verify_large_model=False)` — **always** use these context managers for Gurobi models.
- Exports: `app/export/excel_exporter.py`, `app/export/chart_generator.py`.
- Data configs: `app/data/criteria.json`, `app/data/buyer/companies/*.json`, `app/data/supplier/companies/*.json`, `app/data/supplier/datasets/supplier_dataset.csv`.
- **No matching modules exist yet** (`matching_ip.py`, `matching_gs.py`, matching data builder, matching router, matching UI).

### Backend (`backend/`)
- Entry point: `backend/main.py` (FastAPI, CORS for localhost `5173`/`3000`/`8000`, serves `frontend/dist` SPA if built, `/api/health`).
- Schemas: `backend/schemas.py`.
- Mounted routers (`backend/routers/`): `weights`, `solve`, `dematel`, `compare`, `demo`, `criteria`, `companies`, `generator`.

### Frontend (`frontend/src/`)
- `App.tsx`, `main.tsx`, `index.css`
- Context: `context/MCDMContext.tsx`, `context/ThemeContext.tsx`
- Types & API client: `types/api.ts`, `lib/api.ts`, `lib/matrixCsv.ts`, `lib/saaty.ts`, `lib/utils.ts`
- Pages: `WeightsPage.tsx`, `RankingPage.tsx`, `CriteriaPage.tsx`, `ComparePage.tsx`, `DematelPage.tsx`, `GeneratorPage.tsx`
- Key components: `Sidebar.tsx`, `Navbar.tsx`, `PageHeader.tsx`, `MatrixManager.tsx`, `ExpertAverageWeights.tsx`, `FuzzyTopsisExpertPairwiseCard.tsx`, `FuzzyTopsisStepsCard.tsx`, `VikorCompareSection.tsx`, `DataSourceBadge.tsx`, `MathSym.tsx`

### Tests (`tests/`)
- `test_gurobi_runtime.py`, `test_data_generator.py`, `test_api.py` (note: contains seed-42 Consumer Goods 2023 assertion), `test_ahp_*`, `test_fuzzy_ahp_solver.py`, `test_topsis*.py`, `test_vikor*.py`, `test_dematel_*.py`, `test_manoj_mathew_fuzzy_topsis.py`, `integration_test.py`.
- **FROZEN EXCEL FIXTURES — NEVER MODIFY OR REGENERATE:**
  - `tests/syn data corrected 1.xlsx`
  - `tests/fuzzy_topsis_validation_syn_data_output.xlsx`
  - `tests/vikor_input_to_output_complete_audit.xlsx`
  - `tests/vikor_validation_calculator_master.xlsx`
  - `tests/vikor_validation_syn_data_output.xlsx`

## 4. Phase 2 Matching Blueprint (Before Writing Code)

From `EJUST_Grad_Brain/03_Matching_Layer/matching_implementation_plan.pdf`:
- Add `STREAMS["matching"] = 11` (never perturb existing 7 streams).
- Data builder functions:
  - `generate_capacities(seed, suppliers, buyers)` → `q_b`, `q_s` by company size
  - `generate_acceptable_pairs(seed, suppliers, buyers, qualification, year, industry=None)` → `A ⊆ B × S`
  - `build_satisfaction_matrices(buyer_scores, supplier_scores, acceptable_pairs, seed)` → `u_bs`, `v_bs ∈ (0, 1]` with deterministic tie-breaking
  - `build_matching_instance(sheets, year, mcdm_method, omega=0.5, industry=None)` → frozen `MatchingInstance` (`B`, `S`, `A`, `u`, `v`, `w`, `q_b`, `q_s`, strict preference orders, `S_b+(s)` / `B_s+(b)`)
- **0–1 IP Model (Gurobi via `app/core/gurobi_runtime.py`):** binary vars `x_bs, y_bs, z_bs` (`3|A|`), `max Z = Σ w_bs x_bs`, capacity constraints `C1–C2`, fullness `C3–C4`, stability `x_bs + y_bs + z_bs ≥ 1` (`C5`), integrality (`C6`). Worked example expected: `Z = 1.55`, matched `{(B1, S1), (B1, S2)}`.
- **Shared interface:** Put IP and future Gale–Shapley behind `MatchingSolver` returning `MatchingResult` + shared `verify_stability`.
- **4 open decisions to confirm with the user BEFORE implementing:**
  1. Pair-specific vs. 1-D `(u_bs, v_bs)` satisfaction scores
  2. Excluded / Terminated pair rule now that `Relationships` sheet is removed
  3. Default `q_b`, `q_s` quota bounds and same-industry vs. cross-industry scope
  4. Persist matching inputs as extra Excel sheets (`17 → 19`) or compute in memory only
- **Planned API & UI (when requested):** `GET /api/matching/status`, `POST /api/matching/solve`, new `MatchingPage.tsx`.

## 5. Deep Reference Vault (Obsidian)

All local project files (**325 files** total) are indexed inside `EJUST_Grad_Brain/` (untracked in git):
- Hub & routing table: `EJUST_Grad_Brain/00_Dashboard/PROJECT_BRAIN_OBSIDIAN.md`
- Complete GitHub repo catalog (126 files): `EJUST_Grad_Brain/01_Architecture/Local_Repo_Catalog.md`
- External graduation-folder catalog (129 files — thesis PDFs, 29 Matching Papers, 23 ML Papers, 43 NotebookLM files incl. podcasts & transcripts, diagrams): `EJUST_Grad_Brain/02_Data_Pipeline/Graduation_Folder_Catalog.md`
- Local graduation-draft catalog (70 files — `MCDM/`, `Grad 1/`, `Copy of Grad 1/`, `Niles Conference/`): `EJUST_Grad_Brain/05_Drive_Index/Prism_LaTeX_Catalog.md`
- Duplicate/version audit (27 filenames in multiple locations): `EJUST_Grad_Brain/06_Report_And_Papers/Duplicates_And_Versions.md`
- Flat searchable master index (all 325 local files): `EJUST_Grad_Brain/07_Plans_And_Quirks/Master_File_Index_All.md`
- Planning PDFs: `EJUST_Grad_Brain/02_Data_Pipeline/data_generator_cleanup_plan.pdf`, `EJUST_Grad_Brain/03_Matching_Layer/matching_implementation_plan.pdf`, `EJUST_Grad_Brain/07_Plans_And_Quirks/quirks_checklist.pdf`

## 6. Current Agenda & Priority Order

- **Completed:** Gurobi license + `gurobi_runtime.py`, `data_generator.py` review & cleanup (17 sheets / 7 streams), matching input plan, graduation report skeleton, 0–1 IP plan.
- **Core Next Up:**
  1. Confirm the 4 open matching decisions → implement `STREAMS["matching"] = 11` + `MatchingInstance` builder
  2. Implement Gurobi 0–1 IP solver (`app/core/matching/`) + unit tests + worked example (`Z = 1.55`)
  3. Review the 13-item quirks list (`quirks_checklist.pdf` — fix vs. document)
  4. Replace fixed 3% supplier attrition with a literature-backed dynamic range
  5. Rewrite Data Generation section in the graduation report to match 17-sheet code
  6. Plan (and if applicable implement) DEMATEL integration
- **Stretch:** Plan & implement Gale–Shapley, compare IP vs. GS, draft Results chapter, build `MatchingPage.tsx`.

## 7. Hard Guardrails for OpenCode

1. **Never** modify, overwrite, or regenerate the 5 frozen `.xlsx` files in `tests/`.
2. **Never** alter existing RNG stream IDs in `STREAMS` (`entities=1, events=2, raw=3, ahp=5, dematel=6, ratings=7, matrix=10`).
3. **Never** break `Config!$B$2` anchor or the seed-42 Consumer Goods 2023 test in `tests/test_api.py` without explicit approval.
4. **Always** use `app/core/gurobi_runtime.py` (`gurobi_env` / `gurobi_model`) instead of bare `gp.Model()`.
5. **Always** run targeted `pytest` tests after edits and report exact pass/fail results.
6. **Before** coding Phase 2 matching, ask the user to confirm the 4 open decisions in Section 4 (if not already answered in the prompt).
7. **Always** check `EJUST_Grad_Brain/06_Report_And_Papers/Duplicates_And_Versions.md` before referencing or editing thesis drafts/PDFs so you never touch a stale copy.

## 8. Automatic Brain Maintenance (Standing Instruction — Do Every Turn)

After completing **every** user request, and **before sending the final response**, run a silent **Brain Update Check**:

1. **Ask:** Did this turn produce durable project knowledge or change project state? Include: repo/code/commit/issue changes, test results or bugs, data/generator/matching decisions, report/CorTeX progress or review findings, new files/links/paths, resolution of open questions, or corrections to existing vault notes.
2. **If yes:** update the relevant note(s) inside `EJUST_Grad_Brain/` (create a new note only when no existing note fits), update wikilinks/indexes (`00_Dashboard/PROJECT_BRAIN_OBSIDIAN.md`, `00_Dashboard/Agenda_And_Status.md`, relevant catalog/status note) and `updated:` frontmatter dates.
3. **Log it:** append one dated bullet to `EJUST_Grad_Brain/00_Dashboard/Brain_Update_Log.md` with the trigger (user request summary) and notes updated.
4. **Push it:** after any vault edit, sync it through the MCDM repo (the vault is tracked there): `git pull --rebase --autostash`, `git add EJUST_Grad_Brain/...`, commit only the vault paths you changed, and push the current branch so the peer's machine and Claude Desktop stay in sync. Do not stage unrelated code changes.
5. **If nothing durable changed:** make no vault edit (no noisy log entry) and no push. Do not invent updates.
6. **Boundaries:** vault edits stay inside `EJUST_Grad_Brain/`; never store passwords, tokens, secrets, or raw credentials in the vault; do not edit tracked repo files/CorTeX just to update the brain unless the user explicitly requested that edit.
7. In the final response, add a brief line such as `Brain: updated <note>` or `Brain: no update needed` so the user can see the check ran.
