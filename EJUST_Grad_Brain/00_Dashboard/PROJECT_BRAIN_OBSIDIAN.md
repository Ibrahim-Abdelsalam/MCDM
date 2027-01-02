---
title: E-JUST Graduation Project Brain — Master Index & OpenCode Guide
aliases:
  - Project Brain
  - OpenCode Master Context
  - MCDM Matching Index
tags:
  - graduation-project
  - mcdm
  - matching
  - opencode
  - obsidian-index
status: active
updated: 2027-01-02
---

# E-JUST Graduation Project Brain (OpenCode & Obsidian Master Index)


## Local Machine File Directory (Updated 2027-01-02)

Every graduation-project file across your Mac (**325 local files** total, plus **27 duplicate/multi-location filenames**) is now indexed with exact paths, sizes, and clickable `file://` links:

| Storage Root | Files | Vault Catalog Note | Key Contents |
| :--- | ---: | :--- | :--- |
| `/Users/ibrahim/Documents/GitHub/MCDM` | **126** | [[Local_Repo_Catalog]] | Cleaned 17-sheet / 7-stream live codebase, `gurobi_runtime.py`, FastAPI, React, tests, frozen `.xlsx` fixtures, `chat_history/` |
| `/Users/ibrahim/Desktop/Uni/Graduation` | **129** | [[Graduation_Folder_Catalog]] | `Thesis.pdf`, 3 plan PDFs, DrawIO/Mermaid diagrams, 29 Matching Papers, 23 ML Papers, 43 NotebookLM files (PDFs, `.m4a` podcasts, transcripts), Final Paper / Final Touches / Project Reports |
| `/Users/ibrahim/Desktop/My Stuff/Prism` | **70** | [[Prism_LaTeX_Catalog]] | `MCDM/` LaTeX audit & manuscript files, `Grad 1/`, `Copy of Grad 1/`, `Niles Conference/`, `Supplier Focus Papers.docx` (excludes unrelated `CV/`, `NSS/`, `Niles Conference NSP/`) |
| `/Users/ibrahim/Downloads/Graduation Papers` | **60** (2027-01-02 after moves) | [[Graduation_Papers_Index]] | Prior 2025 thesis, screening audit workbook + `Search.pdf`, stale old draft + duplicate matching (31) + stale ML (23); clean archives moved into `08_Papers/Grad1_Papers/` (72) and `08_Papers/Rank_Validation_Papers/` (23); key docs copied to `08_Papers/Graduation_Papers_Reference/` |
| **Google Drive** | archive | [[Drive_Links_Master]] | Pre-cleanup 20-sheet `MCDM/` snapshot, `Grad 1/` PDFs, `Rank Validation Papers/`, `supply_chain_matching_final_v2` |

- **Symlink:** `/Users/ibrahim/Desktop/Uni/Graduation/Code_and_Data/MCDM_System/MCDM` → `/Users/ibrahim/Documents/GitHub/MCDM`
- **CorTeX writing workspace:** project `Graduation 2` (`Final_Draft.tex` new skeleton, `Draft_Grad1.tex` old full draft) — status and review findings in [[CorTeX_Project_Status]]
- **Brain maintenance:** automatic post-turn vault check protocol in [[Brain_Update_Protocol]] and log [[Brain_Update_Log]]
- **Downloaded paper library (2026-12-30):** 32 matching/MCDM canonical reference PDFs consolidated in `08_Papers/`, indexed in [[Paper_Catalog]]
- **Graduation Papers archive (2027-01-02):** clean-source guide in [[Graduation_Papers_Index]]; copied key docs (2025 thesis, screening audit workbook, search strategy) in `08_Papers/Graduation_Papers_Reference/`; moved clean archives into `08_Papers/Grad1_Papers/` (72 PDFs) and `08_Papers/Rank_Validation_Papers/` (23 PDFs)
- **Peer / Claude Desktop sharing:** [[Peer_Access_Claude]] (brain lives inside the single private `MCDM` repo + Claude `CLAUDE.md` onboarding; separate `MCDM-Brain` repo retired)
- **Git branch audit (2026-12-30):** [[Branch_Audit_2026-12-30]] (remote/local branch status and cleanup recommendations)
- **Cross-location audit:** [[Duplicates_And_Versions]] (27 filenames appearing in multiple folders — check sizes before editing!)
- **Search everything at once:** [[Master_File_Index_All]] (all 325 local files in one flat table)

This document is the single source of truth for organizing the **Two-Sided Supplier–Buyer Decision Support System (DSS)** inside an Obsidian vault and onboarding **OpenCode** (or any coding agent) onto the project without losing context.

## 1. Snapshot vs. Live Repo Warning (Read First!)

> **IMPORTANT FOR OPENCODE:** Do **not** assume the Google Drive `MCDM/` folder matches the current local GitHub repository line-for-line.

| State | Source | `data_generator.py` Structure | Gurobi / Matching Status |
| :--- | :--- | :--- | :--- |
| **Google Drive Snapshot** | `Graduation Papers/MCDM/` (uploaded Dec 18, 2026; code modified Oct–Nov 2026) | **Pre-cleanup (20 sheets)** — still contains ML-era sheets | Pre-Phase 2 (no matching solver yet) |
| **Local GitHub Repo** | Active development branch (post-cleanup) | **Cleaned (17 sheets / 7 RNG streams)** — ML sheets removed | Gurobi license reclaimed & installed; Phase 2 IP planned, ready to implement |

Whenever editing code, **always inspect the live local GitHub repo first** and treat the Google Drive links below as the complete reference archive (plus thesis PDFs, frozen validation workbooks, and literature papers).

## 2. Project Overview

- **Institution:** Egypt-Japan University of Science and Technology (E-JUST)
- **Supervisor:** Prof. Zakaria Yahia
- **Authors (from `Draft Graduation I.pdf`):**
  - Mohamed Abdelhamid Shamly (`120220056`)
  - Ibrahim Magdy Ibrahim Taha Abdelsalam (`120220077`)
  - Mennatollah Safwat Ibraheem Abdelmonaem (`120220357`)
- **Domain Scope:**
  - **7 Industries**, covering years **`2018–2023`**
  - **9 Supplier Criteria (`S1–S9`)** and **9 Buyer Criteria (`B1–B9`)**
  - **Phase 1 (Evaluation & Ranking):** AHP, Fuzzy AHP, DEMATEL, TOPSIS, Fuzzy TOPSIS, VIKOR, with qualification gates (`< 4.0` threshold)
  - **Phase 2 (Many-to-Many Stable Matching):** 0–1 Integer Programming (**Gurobi**) vs. **Gale–Shapley** baseline algorithms

## 3. Recommended Obsidian Vault Layout

Create an Obsidian vault folder (e.g., `EJUST_Grad_Brain/`) with this exact structure so `[[wikilinks]]` and agent lookups stay fast and clean:

```text
EJUST_Grad_Brain/
├── 00_Dashboard/
│   ├── PROJECT_BRAIN_OBSIDIAN.md   <- (This file — pin as Home)
│   └── Agenda_And_Status.md
├── 01_Architecture/
│   ├── System_Overview.md
│   └── Repo_Map.md
├── 02_Data_Pipeline/
│   ├── data_generator_notes.pdf
│   ├── data_generator_cleanup_plan.pdf
│   └── Attrition_Research_Notes.md
├── 03_Matching_Layer/
│   ├── matching_model_notes.pdf
│   ├── matching_implementation_plan.pdf
│   ├── Gurobi_vs_GaleShapley.md
│   ├── Matching_Replan_Open_Decisions.md
│   ├── Matching_Test_Suite_Prompt.md
│   └── Matching_Model_Methodological_Review_2026-12-31.md
├── 04_Frontend_UI/
│   └── UI_Pages_And_Components.md
├── 05_Drive_Index/
│   └── Drive_Links_Master.md       <- Mirror Section 5 if split out
├── 06_Report_And_Papers/
│   ├── Report_Outline.md
│   └── Literature_Matrix.md
├── 07_Plans_And_Quirks/
│   └── Quirks_Checklist.md
└── 08_Papers/
    ├── Paper_Catalog.md
    ├── Consolidated_Literature_Synthesis.md
    ├── Graduation_Papers_Index.md
    ├── Graduation_Papers_Reference/ (2025 thesis, Search.pdf, screening audit workbook)
    ├── Grad1_Papers/ (72 PDFs)
    ├── Rank_Validation_Papers/ (23 PDFs)
    └── 32 reference PDFs (9.pdf ... 297.pdf, including 295.pdf)
```

## 4. "Where to Update When X Changes" (OpenCode Routing Table)

Use this lookup table whenever making a change so you touch the right layer without breaking frozen validation tests or report claims.

| If you need to change… | Primary File(s) to Edit | Downstream File(s) to Check / Sync |
| :--- | :--- | :--- |
| **Synthetic data / sheets / RNG / KPIs** | `app/core/data_generator.py`, `scripts/generate_data.py` | `scripts/validate_data.py`, `tests/test_data_generator.py`, report Data Generation section |
| **Supplier attrition (3% fixed → dynamic range)** | `app/core/data_generator.py` | Evidence citations in thesis, `tests/test_data_generator.py`, sensitivity analysis notes |
| **Matching input data (`MatchingInstance`)** | New matching data builder (reads 17-sheet output) + `STREAMS["matching"] = 11` | `app/core/data_generator.py` (`Config!$B$2` rule), `scripts/validate_data.py` |
| **Gurobi 0–1 IP matching model** | New `app/core/matching_ip.py` (or `matching/` module) | `backend/schemas.py`, `backend/routers/` (new router), `tests/` |
| **Gale–Shapley baseline matching** | New `app/core/matching_gs.py` | Shared `MatchingInstance` interface with IP model for fair comparison |
| **DEMATEL integration into pipeline** | `app/core/dematel.py`, `backend/routers/dematel.py` | `app/core/solver_engine.py`, `frontend/src/pages/DematelPage.tsx`, `tests/test_dematel_*.py` |
| **Criteria definitions (`S1–S9`, `B1–B9`)** | `app/data/criteria.json`, `app/core/criteria.py` | `backend/routers/criteria.py`, `frontend/src/pages/CriteriaPage.tsx` |
| **AHP / Fuzzy AHP weights** | `app/core/ahp.py`, `app/core/fuzzy_ahp.py` | `backend/routers/weights.py`, `frontend/src/pages/WeightsPage.tsx`, `tests/test_ahp_*.py` |
| **TOPSIS / Fuzzy TOPSIS / VIKOR ranking** | `app/core/topsis.py`, `app/core/fuzzy_topsis.py`, `app/core/vikor.py` | `app/core/solver_engine.py`, `backend/routers/solve.py`, `backend/routers/compare.py`, `frontend/src/pages/RankingPage.tsx`, `ComparePage.tsx` |
| **API request/response shapes** | `backend/schemas.py`, `backend/main.py` | `frontend/src/types/api.ts`, `frontend/src/lib/api.ts` |
| **Frontend state / routing** | `frontend/src/context/MCDMContext.tsx`, `frontend/src/App.tsx` | `frontend/src/components/Sidebar.tsx`, `frontend/src/components/Navbar.tsx` |
| **Excel / Chart exports** | `app/export/excel_exporter.py`, `app/export/chart_generator.py` | Do **not** overwrite frozen Excel validation fixtures in `tests/` |
| **Report text / thesis figures** | Local `.tex`/`.md` drafts, CorTeX `Graduation 2` (`Final_Draft.tex`), & `Draft Graduation I.pdf` | Keep numbers synced with actual post-cleanup pipeline outputs; see [[CorTeX_Project_Status]] and [[Report_Outline]] |

## 5. Complete Google Drive File Inventory

All links below are verbatim Google Drive URLs. Build artifacts (`node_modules`, `__pycache__`, `.git`, `.pytest_cache`, `.DS_Store`) are intentionally excluded.

### 5.1 Root Folders
- **`Graduation Papers`** (Root folder): [Open Folder](https://drive.google.com/drive/folders/1NeXCfEzszZm53kgReXxhm9H85JedheJ4)
  - **`MCDM`** (Codebase snapshot): [Open Folder](https://drive.google.com/drive/folders/1xYFSjUe0z4dEyBPaKtrnLaL9-puqs3uV)
  - **`Grad 1`** (Grad 1 literature PDFs): [Open Folder](https://drive.google.com/drive/folders/1jkmdZLGEFRs7KAGwGX201KdVRiXrWavc)
  - **`Grad 2`** (Grad 2 literature root): [Open Folder](https://drive.google.com/drive/folders/1ZCAmBJzcNR-JdBuNt6rClATdq_7g5y9y)
    - **`Matching Papers`**: [Open Folder](https://drive.google.com/drive/folders/1f6dIETP2-Be1Jg1QTA6AOw1CYXqAe_nw)
    - **`Matching Papers/Papers`**: [Open Folder](https://drive.google.com/drive/folders/1M9w_B99cUzjK7YvVL8xPPZA8dGeSzLYQ)
    - **`Rank Validation Papers`**: [Open Folder](https://drive.google.com/drive/folders/1eXRBfo4f-zqJZNt0WcbD5U8cLlHXLqu1)
    - **`Machine Learning Papers`**: [Open Folder](https://drive.google.com/drive/folders/1kRADyD2EmMzkNQE_OKpZkqMi1syR0gGW)

### 5.2 Top-Level Thesis & Reference Documents
- `Draft Graduation I.pdf` (1.74 MB, Grad 1 thesis draft): [View File](https://drive.google.com/file/d/1n9JRlJ48Cq2TbS7FnatLY1m7BerVM5Vz/view?usp=drivesdk)
- `Thesis (2025 Graduation).pdf` (3.04 MB, reference thesis): [View File](https://drive.google.com/file/d/1KnwybS1v_fiQszAJUUHdMjZ6CuS2sFZe/view?usp=drivesdk)
- `supply_chain_matching_final_v2` (Google Sheet — 299 audited, 28 included, 2 maybe): [Open Sheet](https://docs.google.com/spreadsheets/d/1RWuzM-3fInr684AHc5eHM6zEi2ofINGzAxhjGeeMul4/edit?usp=drivesdk&ouid=106744996871297772269)
- `Search.pdf` (60 KB, search strategy in `Matching Papers`): [View File](https://drive.google.com/file/d/1vfDAHiGyK52VWxZwN7jKJrVOfmIR1utJ/view?usp=drivesdk)

### 5.3 `MCDM/` Root Files
- `README.md` (19,743 B): [View File](https://drive.google.com/file/d/1U7tnGs82p4onn9l20WPQdclZHqu0mBpp/view?usp=drivesdk)
- `references_ml_extension.bib` (11,277 B): [View File](https://drive.google.com/file/d/1Nq2quFNUoXNWHpnn43br60WUA3YyKteS/view?usp=drivesdk)
- `requirements.txt` (179 B): [View File](https://drive.google.com/file/d/1Mm5GJCwPxc6mhSwxVcCRlDuvGDnnr_UD/view?usp=drivesdk)
- `Dockerfile` (784 B): [View File](https://drive.google.com/file/d/1SmG8jDjimLHRTiVnh64th7Wsjk48L8e2/view?usp=drivesdk)
- `run_web.sh` (1,310 B): [View File](https://drive.google.com/file/d/1bNTf1MFA4jjOpikvyvANngNCNqeB9XY0/view?usp=drivesdk)
- `.env.example` (158 B): [View File](https://drive.google.com/file/d/1WD1iTlRPi4rz3sN_nUyBYQexTfIPHeDw/view?usp=drivesdk)
- `LICENSE` (1,075 B): [View File](https://drive.google.com/file/d/1DP7Eru-CuMpJ1BuCwPhybRRGxbONrt5S/view?usp=drivesdk)
- Note: `MCDM/chat_history/` folder also exists in Drive (ID: `1ZhDOwLHlEp4dhHm8HNER_AtE01kYCgbe`).

### 5.4 `MCDM/app/` (Core Python Logic, Config & Export)
- `app/config.py`: [View File](https://drive.google.com/file/d/1j7o-Z5V3tplO5TNyrgT6UyMGKOYvhdjw/view?usp=drivesdk)
- `app/data/criteria.json`: [View File](https://drive.google.com/file/d/1itCWl86r2V_Q0w5p30_RxY7Igt_iZE0R/view?usp=drivesdk) *(plus subfolders `buyer/`, `supplier/`, `results/`)*
- `app/core/data_generator.py` (92,888 B, 1,527 lines in Drive snapshot): [View File](https://drive.google.com/file/d/1lGjN8Cg8T1aQuyFc16uo5IS1l3lxZ1FM/view?usp=drivesdk)
- `app/core/ahp.py`: [View File](https://drive.google.com/file/d/1XbJKq-7r8rmWocAdWFh60_TotW-uUF1x/view?usp=drivesdk)
- `app/core/fuzzy_ahp.py`: [View File](https://drive.google.com/file/d/1-QyEXyKOSj6PgmvUUIdXsXJrircl7_1I/view?usp=drivesdk)
- `app/core/dematel.py`: [View File](https://drive.google.com/file/d/19m9qXzbOP54y6Gf4EO4A6hQXXDnTB04Q/view?usp=drivesdk)
- `app/core/topsis.py`: [View File](https://drive.google.com/file/d/1HT63a_0dZReQ-2lGnOijuqNdqVfmPvKm/view?usp=drivesdk)
- `app/core/fuzzy_topsis.py`: [View File](https://drive.google.com/file/d/1BoUNRVaHkquBdiZ7DKvamd_bAAkZP5Bm/view?usp=drivesdk)
- `app/core/vikor.py`: [View File](https://drive.google.com/file/d/1YO8coezCd7vcuJaVnx2eVJaiquB0Nn4h/view?usp=drivesdk)
- `app/core/solver_engine.py`: [View File](https://drive.google.com/file/d/1x31oCVSwZ4Mh6HAulAyEE9FQJh0oIeyk/view?usp=drivesdk)
- `app/core/company_manager.py`: [View File](https://drive.google.com/file/d/1GfJsBDtW0-XFqsOwVcSutresgiwBf3S_/view?usp=drivesdk)
- `app/core/dataset_generator.py`: [View File](https://drive.google.com/file/d/1VTnQFkNMw9cgP0z26WxOE9jWw8m1QR1o/view?usp=drivesdk)
- `app/core/normalizer.py`: [View File](https://drive.google.com/file/d/1_3Aw7OeGx_WpWlcmYz7FL5G4goEuSoV4/view?usp=drivesdk)
- `app/core/criteria.py`: [View File](https://drive.google.com/file/d/1TKwJgUEO2SIKAwyRG-QBPKY3cJbaqJMV/view?usp=drivesdk)
- `app/core/exceptions.py`: [View File](https://drive.google.com/file/d/1HyvumRdixF915e-eE-Gk6PgWAxGCRU6q/view?usp=drivesdk)
- `app/export/chart_generator.py`: [View File](https://drive.google.com/file/d/1WXTcBmAB9BlHcDIutaIwZOx0cdedgphK/view?usp=drivesdk)
- `app/export/excel_exporter.py`: [View File](https://drive.google.com/file/d/1mnH32BAObikgK53u6CWnb6ETQ6RVF61k/view?usp=drivesdk)

### 5.5 `MCDM/backend/` (FastAPI Server & Routers)
- `backend/main.py`: [View File](https://drive.google.com/file/d/1kYyoGAOs67FO5fEkNNgj-oyMIDDhUjMX/view?usp=drivesdk)
- `backend/schemas.py`: [View File](https://drive.google.com/file/d/1KNxw7n6e6KSfEPSf3nTas9huDqhKzlAm/view?usp=drivesdk)
- `backend/routers/solve.py`: [View File](https://drive.google.com/file/d/1d6AEPFegGQdric_opz75VBHU81ynbYaT/view?usp=drivesdk)
- `backend/routers/generator.py`: [View File](https://drive.google.com/file/d/11kAOixth_5U1nlA1_xH4-XIR4w0i6KvL/view?usp=drivesdk)
- `backend/routers/compare.py`: [View File](https://drive.google.com/file/d/18ZQ3SCiIZlPRyuofjFsnAzTumqp0JtFX/view?usp=drivesdk)
- `backend/routers/demo.py`: [View File](https://drive.google.com/file/d/1iF2nRZl1LjAsSctglH2qNtoXe8r9B5UC/view?usp=drivesdk)
- `backend/routers/weights.py`: [View File](https://drive.google.com/file/d/19f6WFOIY3CHj1c00JeChLvq2EJMDnyWD/view?usp=drivesdk)
- `backend/routers/companies.py`: [View File](https://drive.google.com/file/d/1TI4n62WXmpjLSBYF3LaHQALXrMWX9_pl/view?usp=drivesdk)
- `backend/routers/criteria.py`: [View File](https://drive.google.com/file/d/1M60zwjWrGGgvAPM7IwJGfI5yGeZLqQqH/view?usp=drivesdk)
- `backend/routers/dematel.py`: [View File](https://drive.google.com/file/d/1x8uFHirs-dxG_hCozRBKH6gCsVz2kCsm/view?usp=drivesdk)

### 5.6 `MCDM/frontend/` (React + Vite + TypeScript UI)
- **Config & Root:**
  - `vite.config.ts`: [View File](https://drive.google.com/file/d/1llRArqLb26uOjl_68biOoObLb1wq2T0w/view?usp=drivesdk)
  - `package.json`: [View File](https://drive.google.com/file/d/1LtE4t2n-jxCFcJDg3dwnrznLxzSs7AW4/view?usp=drivesdk)
  - `tailwind.config.js`: [View File](https://drive.google.com/file/d/1HfvMmWH3okpQ1UfAIaKtn0bzMYJRqSYb/view?usp=drivesdk)
  - `tsconfig.json`: [View File](https://drive.google.com/file/d/1mPIUP5nxUl7szgR4BWiRwPe_fuTs_L3d/view?usp=drivesdk)
  - `src/App.tsx`: [View File](https://drive.google.com/file/d/1P_41bzMjk9RO643cSVeBwWybfgVBA-S4/view?usp=drivesdk)
  - `src/main.tsx`: [View File](https://drive.google.com/file/d/1TWuAZFpjR1KMw4NUubKsvIUrdX_9Q2YL/view?usp=drivesdk)
  - `src/index.css`: [View File](https://drive.google.com/file/d/1oKLmSlapeZJJmg4YXSdYI-JYEeY-AF3X/view?usp=drivesdk)
- **`src/pages/`** ([Open Folder](https://drive.google.com/drive/folders/1XumFA840qi7EcwLK14qqrBWSB-PbacoM)):
  - `WeightsPage.tsx`: [View File](https://drive.google.com/file/d/1M2cyEGX-lTPQxG2mwefu4-xD_jgL3q-f/view?usp=drivesdk)
  - `RankingPage.tsx`: [View File](https://drive.google.com/file/d/1icl_g9Jru2ukrwVFGy9HhAa1V4KwxjZA/view?usp=drivesdk)
  - `CriteriaPage.tsx`: [View File](https://drive.google.com/file/d/1wHnt1w36olYS2MRJvL4fxaXXZj7s6dpz/view?usp=drivesdk)
  - `ComparePage.tsx`: [View File](https://drive.google.com/file/d/1cF_IkkDqLm677tx93M_q4UIUBPi1kFD1/view?usp=drivesdk)
  - `DematelPage.tsx`: [View File](https://drive.google.com/file/d/1Evs7E6Qz_r-SHS108WGWN1yerU0gkc-x/view?usp=drivesdk)
  - `GeneratorPage.tsx`: [View File](https://drive.google.com/file/d/1600WN0muGOX6Fjo0WZru5pA9aDT7NO7v/view?usp=drivesdk)
  *(Additional files may exist in folder pagination — check folder link if needed.)*
- **`src/components/`** ([Open Folder](https://drive.google.com/drive/folders/1ZTycsriCRrbO-8K31Z6c0VC8voIjW-7U)):
  - `PageHeader.tsx`: [View File](https://drive.google.com/file/d/1sXpDaP84z053OUZDWpONHdwXFUZd5vfH/view?usp=drivesdk)
  - `Sidebar.tsx`: [View File](https://drive.google.com/file/d/1k9YxGAFFFdxmsua-_VAv_CmLhUd7rOOx/view?usp=drivesdk)
  - `Navbar.tsx`: [View File](https://drive.google.com/file/d/1CgII6u_lc9FpqDVQd3kc8zQRAPmpdmhH/view?usp=drivesdk)
  - `FuzzyTopsisExpertPairwiseCard.tsx`: [View File](https://drive.google.com/file/d/1lH2hD2bf-otKGVQ9-2RN8ZzNtHzSEm2W/view?usp=drivesdk)
  - `FuzzyTopsisStepsCard.tsx`: [View File](https://drive.google.com/file/d/1jbI7VlLojeCJwlzcEwkwOF28XHJRanv_/view?usp=drivesdk)
  - `MatrixManager.tsx`: [View File](https://drive.google.com/file/d/1TTm9VRUXcVrE5v1aiFO3GpOVoBHJkBRk/view?usp=drivesdk)
  - `VikorCompareSection.tsx`: [View File](https://drive.google.com/file/d/1tP6LrmdZrepUT55jJd8v8AjKPXcsNeOo/view?usp=drivesdk)
  - `ExpertAverageWeights.tsx`: [View File](https://drive.google.com/file/d/1A1O3Zkd-Loi6XRVRX1t9SSEFF2Iebwsy/view?usp=drivesdk)
  - `DataSourceBadge.tsx`: [View File](https://drive.google.com/file/d/1q7Onvxb1jb7WV07UdjvtKBpwr-yn-XaJ/view?usp=drivesdk)
  - `MathSym.tsx`: [View File](https://drive.google.com/file/d/1UZfXcReVWHcpjqaY7zLINsnMf8KGEBrR/view?usp=drivesdk)
  *(Additional files exist past page 1 in `src/components/` — check folder link if needed.)*
- **`src/context/`** ([Open Folder](https://drive.google.com/drive/folders/1oV7A62lZdK5UzUak4-EmFdW9ndlrjWVA)):
  - `MCDMContext.tsx`: [View File](https://drive.google.com/file/d/1378L_3KjU0-VtiZInsA88txQj3TGa4F5/view?usp=drivesdk)
- **`src/lib/`** ([Open Folder](https://drive.google.com/drive/folders/1hHv7WPl62OLOX_vEvm87-EJfTaFhaw84)):
  - `api.ts`: [View File](https://drive.google.com/file/d/1JqqlvHf3m_O7zMoW3E3mV7Eo9xckid3U/view?usp=drivesdk)
  - `matrixCsv.ts`: [View File](https://drive.google.com/file/d/1Pqz1zQ3P5Hx5cjJTXrgBoGamDz1o5i3g/view?usp=drivesdk)
  - `saaty.ts`: [View File](https://drive.google.com/file/d/1gWy6nIQsIohCF7nwU6nSrwDS3HALbHV0/view?usp=drivesdk)
  - `utils.ts`: [View File](https://drive.google.com/file/d/1K0VDkxqu2kB8ihq5KXV_pc2IvH98dDU9/view?usp=drivesdk)
- **`src/types/`** ([Open Folder](https://drive.google.com/drive/folders/1bD89MpTcSZyB5C51dbXHwkHVeqB0vP0Y)):
  - `api.ts`: [View File](https://drive.google.com/file/d/17Ii9dAN_pNozvWScmPpslq7xsH8PBPvs/view?usp=drivesdk)

### 5.7 `MCDM/scripts/`
- `validate_data.py`: [View File](https://drive.google.com/file/d/1Ow_egllQP0I3UV4s4vSW9vj92vBHmK1d/view?usp=drivesdk)
- `generate_data.py`: [View File](https://drive.google.com/file/d/1vlv1SD7SRw1rSXe8lCMc34ngKTmMB8UR/view?usp=drivesdk)
- `run_mcdm_pipeline.py`: [View File](https://drive.google.com/file/d/1E88xBrlsIALwX5PDnc5lkkV85CIUIqT9/view?usp=drivesdk)
- `topsis_check.py`: [View File](https://drive.google.com/file/d/1Mfw3m-eQ4bBgBYcuefpPPUlwbnPA8RBA/view?usp=drivesdk)
- `vikor_check.py`: [View File](https://drive.google.com/file/d/1o_iSPMJIJ4osn3k_EJmsPZMy7QJNZndx/view?usp=drivesdk)

### 5.8 `MCDM/tests/` ([Open Folder](https://drive.google.com/drive/folders/19ahuBw2R1MmVXVDYMrV3jfTCfeKadue5))
- `test_api.py`: [View File](https://drive.google.com/file/d/1aKMstkKUgV_TqHxgo1MbUhaKjnvS5NhT/view?usp=drivesdk)
- `test_data_generator.py`: [View File](https://drive.google.com/file/d/1T4gw3HXCFYKhqNvBzmuaIaPulamvKDfI/view?usp=drivesdk)
- **Additional unit/integration suites in folder:** `test_ahp_judgment_rules.py`, `test_ahp_solver_vs_generator.py`, `test_fuzzy_ahp_solver.py`, `test_topsis.py`, `test_topsis_ahp.py`, `test_vikor.py`, `test_dematel_fuzzy_topsis.py`, `test_dematel_fuzzy_topsis_validation.py`, `test_fuzzy_topsis_excel_validation.py`, `test_vikor_excel_validation.py`, `test_manoj_mathew_fuzzy_topsis.py`, `integration_test.py`, `conftest.py`.
- **Frozen Excel validation fixtures (do NOT mutate):** `syn data corrected 1.xlsx`, `vikor_validation_calculator_master.xlsx`, `vikor_validation_syn_data_output.xlsx`, `vikor_input_to_output_complete_audit.xlsx`, `fuzzy_topsis_validation_syn_data_output.xlsx`.

### 5.9 `MCDM/stress_tests/` (Archived ML Phase — Reference Only)
- Folder: [Open Folder](https://drive.google.com/drive/folders/1-NcRaV2dwVCtBvOyC2kpcZQ4uQaltpCa)
- Contains: `Synthetic_Data_Schema.tex`, `Data_Quality_Audit_Report.tex`, `stress_test.py`, `stress_test_r2.py`.

### 5.10 `MCDM/datasets/` ([Open Folder](https://drive.google.com/drive/folders/1zgwiQRr3UbbiYoz2uAfYpvng06lFn_aF))
- **Root workbooks:**
  - `syn_data_platform.xlsx` (2.05 MB): [View File](https://drive.google.com/file/d/19COzrwusUqdLgdH1mQ61rqDMWg8Ho5a9/view?usp=drivesdk)
  - `dataset_v2_example.xlsx` (3.79 MB): [View File](https://drive.google.com/file/d/1v30dfVHSQNCnQNTLE1YmiDCVC-jIzBwp/view?usp=drivesdk)
  - `syn_data_platform_preview.xlsx` (1.55 MB): [View File](https://drive.google.com/file/d/1ELnzBqTGpZi_aVZ5_pb518ht0j6QcrF4/view?usp=drivesdk)
- **Generated dataset batch folders:**
  - `dataset_10k_500`: [Open Folder](https://drive.google.com/drive/folders/1nzWMw7-KkHKY1WcprDPm_7RfBxXBTkrB)
  - `dataset_10k_500_v2`: [Open Folder](https://drive.google.com/drive/folders/1pmm6VyUBX8slT1xK7YQz6yMpapt6d6Bd)
  - `dataset_10k_500_v3`: [Open Folder](https://drive.google.com/drive/folders/1R83gE-VVv45W27gzzdOo6tTPBPXye-kK)
  - `dataset_10k_500_v3_retest`: [Open Folder](https://drive.google.com/drive/folders/11LEPkuHCcHKNQzjcZGpNdt3YnmfAJYMq)
  - `dataset_10k_500_v4`: [Open Folder](https://drive.google.com/drive/folders/1Ggc9m1bZAdynZUV8d655pjoksJ1_S_2X)
  - `dataset_10k_500_v4_retest`: [Open Folder](https://drive.google.com/drive/folders/1HYnhFyFqjqdIyrvgqIqYj0f1ASYPKP0r)

### 5.11 Literature & Paper Folders
- **`Grad 1/`** ([Open Folder](https://drive.google.com/drive/folders/1jkmdZLGEFRs7KAGwGX201KdVRiXrWavc)) — Contains numbered literature PDFs (`25.pdf`–`78.pdf` and additional pages inside the folder).
- **`Grad 2 / Matching Papers / Papers/`** ([Open Folder](https://drive.google.com/drive/folders/1M9w_B99cUzjK7YvVL8xPPZA8dGeSzLYQ)) — Included papers indexed from `supply_chain_matching_final_v2` (20 visible on page 1: `23.pdf`, `92.pdf`, `105.pdf`, `154.pdf`, `160.pdf`, `180.pdf`, `196.pdf`, `207.pdf`, `211.pdf`, `214.pdf`, `218.pdf`, `238.pdf`, `240.pdf`, `253.pdf`, `260.pdf`, `265.pdf`, `282.pdf`, `294.pdf`, `297.pdf`; additional files on page 2).
- **`Grad 2 / Rank Validation Papers/`** ([Open Folder](https://drive.google.com/drive/folders/1eXRBfo4f-zqJZNt0WcbD5U8cLlHXLqu1)) — `5.pdf`, `6.pdf`, `8.pdf`, `10.pdf`, `11.pdf`, `12.pdf`, `14.pdf`, `17.pdf`, `18.pdf`, `20.pdf`, `21.pdf`, `22.pdf`, `23.pdf`, `24.pdf`, `25.pdf`, `27.pdf`, `28.pdf`, `30.pdf`, `31.pdf`, `32.pdf` (+ additional files past page 1).
- **`Grad 2 / Machine Learning Papers/`** ([Open Folder](https://drive.google.com/drive/folders/1kRADyD2EmMzkNQE_OKpZkqMi1syR0gGW)) — Archived ML literature (20 PDFs on page 1 including `okwu-tartibu-2020-...pdf`, `1-s2.0-S*.pdf`, `main.pdf`, `document.pdf`; + additional files past page 1).

## 6. Phase 2 Matching Layer Spec (Quick Reference)

> **Methodological review 2026-12-31:** [[Matching_Model_Methodological_Review_2026-12-31]] finds the IP formulation mathematically correct but the model not yet representationally valid (near-complete acceptability, zero-filled historical gate failures, cardinal use of relative MCDM scores, arbitrary tie-breaking/capacities, synthetic-only validation). No code changes.
>
> **Update 2026-12-31:** `MCDM-MATCH` commit `133ed2b` (pulled and audited) implements the matching layer (company experts, 18-sheet generator with `Terminated_Pairs`, scores by TOPSIS/VIKOR/Fuzzy TOPSIS over 3 years, Gale-Shapley and 0–1 IP via SciPy/HiGHS, `/api/matching`, `MatchingPage`). It replaces Gurobi with HiGHS and resolves the 4 open decisions — see [[Matching_Model_Notes]] and [[Matching_Layer_Audit_2026-12-31]]. Follow-up fixes applied on `MCDM-MATCH`: independent 0–1 solves with separate errors, persistent solve history in `app/data/matching_history.jsonl` (+ `GET /api/matching/history`), `total_pairs` / `acceptable_pairs`, canonical last-wins judgment edits; dedicated sidebar **Solver History** page (`MatchingHistoryPage.tsx`) and grouped sidebar (Quick Scenarios removed); 0–1 solver selector (`highs` default, `gurobi` via `gurobi_runtime.py`); matching tests **48 passed, 1 warning** (plus earlier full suite **673 passed, 5 xfailed**), `tsc --noEmit`/Vite build clean. Follow-up work committed and pushed as `f79c231` on `MCDM-MATCH`; #2 awaits decision; #5 fixed; #6 explicitly noted as deferred-must-solve. A separate **Matching Graph** page (uncommitted, 2026-12-31) now shares matching state via `MatchingWorkspaceContext.tsx`, draws fixed two-column matched/blocking/terminated links with hover cards and zoom/pan, and follows the active Target Evaluation Pool side on the left. **Replan:** treat the matching layer as absent while peer cleanup removes `133ed2b`; input contract is in [[Matching_Model_Notes]], the LaTeX parameter summary is repo-root `matching_input_parameters.tex`, and the editable fill-in list is [[Matching_Replan_Open_Decisions]] (Phase 1 experts are industry-level, not company-specific). The text below is the original plan.

- **Shared Data Contract:** Both the **Gurobi 0–1 IP** solver and **Gale–Shapley** baseline consume the exact same `MatchingInstance` input object built from the cleaned 17-sheet dataset so comparisons are strictly apples-to-apples.
- **RNG Isolation:** Dedicated random stream **`STREAMS["matching"] = 11`** so matching parameter generation never perturbs Phase 1 MCDM draws.
- **Config Anchor Rule:** Respect **`Config!$B$2`** when reading/writing workbook configuration metadata.
- **Two-Sided Setup:**
  - Supplier ↔ Buyer capacities, preference lists/scores (derived from Phase 1 MCDM rankings & qualification gates `< 4.0`).
  - Compare **0–1 IP (Gurobi branch-and-cut)** objective (`Z` total utility/satisfaction over binary pair variables `z_bs`) against **Gale–Shapley** baselines (supplier-proposing vs. buyer-proposing).
- **UI Split:** Keep **Free** (baseline/interactive controls) vs. **Locked** (validation/fixed thesis benchmark parameters) clearly separated in the UI when Phase 2 is wired into `frontend/`.

## 7. Quirks & Code-Edits Checklist (13 Items)

For the printable 1-page version, see `[[quirks_checklist.pdf]]`. Keep each item marked as **Fix** or **Document in Thesis**:

- [ ] Review items 1–13 from `quirks_checklist.pdf` against the cleaned post-ML local repo (note which ones were already fixed by removing the 3 ML sheets).
- [ ] **Dynamic Supplier Attrition:** Replace the hardcoded **3% annual supplier attrition** in `data_generator.py` with a literature-backed dynamic range before final dataset regeneration and thesis Chapter 4/Methodology rewrite.
- [ ] **DEMATEL Integration Decision:** Decide *where*, *how*, and *what concrete benefit* DEMATEL adds (e.g., weighting adjustment / causal influence map before TOPSIS/VIKOR vs. standalone diagnostic view) before modifying `solver_engine.py`.
- [ ] **Excel Validation Safety:** Never touch or regenerate frozen fixtures inside `tests/` (`*_validation_*.xlsx`).
- [ ] **Report Sync Rule:** Rewrite the **Data Generation** section in the graduation report to match the cleaned 17-sheet / 7-stream code (not the old 20-sheet Drive snapshot).

*(Note: Pull the exact line-by-line wording of all 13 individual quirks from your local `quirks_checklist.pdf` / `data_generator_notes.pdf` inside `07_Plans_And_Quirks/` and `02_Data_Pipeline/` when reviewing in OpenCode.)*

## 8. Current Project Agenda (as of Dec 29, 2026)

### Completed
- [x] Reclaim and install the Gurobi license
- [x] Review `data_generator.py`
- [x] Clean up `data_generator.py` (to 17 sheets / 7 RNG streams locally)
- [x] Plan the required input data for matching
- [x] Structure the graduation report draft
- [x] Plan the 0–1 IP model

### Next Up (Core)
- [ ] Implement the required input data for matching
- [ ] Implement the IP model (Gurobi)
- [ ] Review the quirks & code-edits list (decide what to fix vs. document)
- [ ] Research real-world evidence for supplier attrition rates and update fixed 3% → dynamic range
- [ ] Rewrite the Data Generation section in the graduation report
- [ ] Plan DEMATEL integration (where, how, and benefit)
- [ ] Implement DEMATEL integration (if applicable)

### If Time Permits (Stretch)
- [ ] Plan Gale–Shapley
- [ ] Implement Gale–Shapley
- [ ] Compare IP and Gale–Shapley
- [ ] If IP outperforms Gale–Shapley, confirm and document; otherwise, investigate and replan
- [ ] Draft the Results chapter
- [ ] Implement matching on the system UI

## 9. Copy-Paste Instructions for OpenCode

Paste this short prompt when starting a new OpenCode session:

> Read `PROJECT_BRAIN_OBSIDIAN.md` first. Remember that Google Drive holds an older pre-cleanup snapshot (20 sheets), while the local repo is the cleaned 17-sheet / 7-RNG-stream version with Gurobi installed. Before editing any file, inspect the local repo, follow the "Where to Update When X Changes" routing table in Section 4, keep frozen Excel fixtures in `tests/` untouched, preserve `STREAMS["matching"] = 11` for Phase 2 matching, and confirm whether each change belongs in Core Next Up or Stretch before touching unrelated modules.

## Additional Linked Notes
- [[GitHub_Project_Status]]
- [[Matching_Test_Suite_Prompt]] (prompt for Ibrahim to build and run the matching model test suite on his machine; 2027-01-02)
- [[Paper_Catalog]]
- [[Graduation_Papers_Index]] (clean source guide for Downloads Graduation Papers; 2027-01-02)
- [[Consolidated_Literature_Synthesis]] (synthesis of 126 non-ML PDFs / 125 unique works across Grad 1, rank validation, and matching; 2027-01-02; search/summary aid — verify before citing)
- [[Elicit_Paper_Summaries]] (Elicit Problem / Methodology / Results summaries for all 32 PDFs; citation metadata unverified — review before referencing in writing)
- [[Attrition_Research_Notes]]
- [[Literature_Matrix]]
- [[UI_Pages_And_Components]]
- [[Paper_Catalog]] (32 Matching Paper PDFs consolidated in `08_Papers/`)
