---
title: Local GitHub Repo Catalog (MCDM)
tags: [catalog, github, code, opencode]
updated: 2026-12-30
---

# Local GitHub Repo Catalog

- **Root path:** `/Users/ibrahim/Documents/GitHub/MCDM`
- **Symlink alias:** `/Users/ibrahim/Desktop/Uni/Graduation/Code_and_Data/MCDM_System/MCDM` → points here
- **Total code/data/test files (excl. vault, `.git`, `node_modules`, `__pycache__`):** **126**
- **State:** Cleaned **17-sheet / 7-RNG-stream** version (`entities`, `events`, `raw`, `ahp`, `dematel`, `ratings`, `matrix`). No `matching` stream yet; `app/core/gurobi_runtime.py` is ready.

## (root) (9 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [.dockerignore](file:///Users/ibrahim/Documents/GitHub/MCDM/.dockerignore) | 135 B |  |
| [.env.example](file:///Users/ibrahim/Documents/GitHub/MCDM/.env.example) | 158 B |  |
| [.gitattributes](file:///Users/ibrahim/Documents/GitHub/MCDM/.gitattributes) | 66 B |  |
| [.gitignore](file:///Users/ibrahim/Documents/GitHub/MCDM/.gitignore) | 649 B |  |
| [Dockerfile](file:///Users/ibrahim/Documents/GitHub/MCDM/Dockerfile) | 784 B |  |
| [LICENSE](file:///Users/ibrahim/Documents/GitHub/MCDM/LICENSE) | 1.0 KB |  |
| [README.md](file:///Users/ibrahim/Documents/GitHub/MCDM/README.md) | 19.1 KB |  |
| [requirements.txt](file:///Users/ibrahim/Documents/GitHub/MCDM/requirements.txt) | 188 B |  |
| [run_web.sh](file:///Users/ibrahim/Documents/GitHub/MCDM/run_web.sh) | 1.3 KB |  |

## `app/` (2 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [__init__.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/__init__.py) | 124 B |  |
| [config.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/config.py) | 415 B |  |

## `app/core/` (15 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [__init__.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/core/__init__.py) | 64 B |  |
| [ahp.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/core/ahp.py) | 13.4 KB | AHP weight derivation & consistency check |
| [company_manager.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/core/company_manager.py) | 7.6 KB | CRUD/loader for saved buyer & supplier JSON profiles |
| [criteria.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/core/criteria.py) | 4.7 KB | Criteria loader/helper (S1–S9, B1–B9) |
| [data_generator.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/core/data_generator.py) | 72.2 KB | Cleaned 17-sheet / 7-stream synthetic data generator (fixed 3% attrition) |
| [dataset_generator.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/core/dataset_generator.py) | 2.4 KB | Legacy/UI dataset generation wrapper |
| [dematel.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/core/dematel.py) | 16.6 KB | DEMATEL cause-effect influence matrix calculations |
| [exceptions.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/core/exceptions.py) | 763 B | Custom exception classes |
| [fuzzy_ahp.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/core/fuzzy_ahp.py) | 17.1 KB | Fuzzy AHP weight derivation |
| [fuzzy_topsis.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/core/fuzzy_topsis.py) | 29.2 KB | Fuzzy TOPSIS ranking |
| [gurobi_runtime.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/core/gurobi_runtime.py) | 5.2 KB | Managed Gurobi env/model context managers + license verification helper |
| [normalizer.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/core/normalizer.py) | 2.8 KB | Matrix normalization utilities |
| [solver_engine.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/core/solver_engine.py) | 9.7 KB | Orchestrates MCDM ranking methods |
| [topsis.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/core/topsis.py) | 31.6 KB | Crisp TOPSIS ranking |
| [vikor.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/core/vikor.py) | 33.5 KB | VIKOR compromise ranking |

## `app/data/` (1 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [criteria.json](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/criteria.json) | 2.8 KB |  |

## `app/data/buyer/companies/` (3 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [alpha_retail_corp.json](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/buyer/companies/alpha_retail_corp.json) | 477 B |  |
| [titan_aerospace.json](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/buyer/companies/titan_aerospace.json) | 475 B |  |
| [zenith_automotive.json](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/buyer/companies/zenith_automotive.json) | 477 B |  |

## `app/data/results/` (16 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [scatter_TOPSIS_all_schemes.png](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/scatter_TOPSIS_all_schemes.png) | 36.7 KB |  |
| [scatter_VIKOR_all_schemes.png](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/scatter_VIKOR_all_schemes.png) | 38.7 KB |  |
| [supplier_results_20261115_142139.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/supplier_results_20261115_142139.xlsx) | 9.3 KB |  |
| [supplier_results_20261115_145659.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/supplier_results_20261115_145659.xlsx) | 9.3 KB |  |
| [supplier_results_20261115_145730.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/supplier_results_20261115_145730.xlsx) | 9.3 KB |  |
| [supplier_results_20261115_150632.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/supplier_results_20261115_150632.xlsx) | 9.3 KB |  |
| [supplier_results_20261115_155411.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/supplier_results_20261115_155411.xlsx) | 9.3 KB |  |
| [supplier_results_20261115_155555.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/supplier_results_20261115_155555.xlsx) | 9.3 KB |  |
| [supplier_results_20261116_054234.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/supplier_results_20261116_054234.xlsx) | 9.3 KB |  |
| [supplier_results_20261117_015544.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/supplier_results_20261117_015544.xlsx) | 9.3 KB |  |
| [supplier_results_20261117_030253.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/supplier_results_20261117_030253.xlsx) | 9.3 KB |  |
| [supplier_results_20261117_124556.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/supplier_results_20261117_124556.xlsx) | 9.3 KB |  |
| [supplier_results_20261218_180133.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/supplier_results_20261218_180133.xlsx) | 9.3 KB |  |
| [supplier_results_20261229_112104.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/supplier_results_20261229_112104.xlsx) | 9.3 KB |  |
| [top10_TOPSIS_TOPSIS_equal_weights.png](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/top10_TOPSIS_TOPSIS_equal_weights.png) | 33.1 KB |  |
| [top10_VIKOR_VIKOR_equal_weights.png](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/results/top10_VIKOR_VIKOR_equal_weights.png) | 37.6 KB |  |

## `app/data/supplier/companies/` (3 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [apex_logistics.json](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/supplier/companies/apex_logistics.json) | 415 B |  |
| [global_components.json](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/supplier/companies/global_components.json) | 418 B |  |
| [nexus_manufacturing.json](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/supplier/companies/nexus_manufacturing.json) | 420 B |  |

## `app/data/supplier/datasets/` (1 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [supplier_dataset.csv](file:///Users/ibrahim/Documents/GitHub/MCDM/app/data/supplier/datasets/supplier_dataset.csv) | 768 B |  |

## `app/export/` (3 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [__init__.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/export/__init__.py) | 60 B |  |
| [chart_generator.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/export/chart_generator.py) | 5.7 KB |  |
| [excel_exporter.py](file:///Users/ibrahim/Documents/GitHub/MCDM/app/export/excel_exporter.py) | 4.8 KB |  |

## `backend/` (2 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [main.py](file:///Users/ibrahim/Documents/GitHub/MCDM/backend/main.py) | 2.4 KB | FastAPI entry point & router registration |
| [schemas.py](file:///Users/ibrahim/Documents/GitHub/MCDM/backend/schemas.py) | 23.0 KB | Pydantic API request/response schemas |

## `backend/routers/` (8 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [companies.py](file:///Users/ibrahim/Documents/GitHub/MCDM/backend/routers/companies.py) | 4.1 KB |  |
| [compare.py](file:///Users/ibrahim/Documents/GitHub/MCDM/backend/routers/compare.py) | 10.8 KB |  |
| [criteria.py](file:///Users/ibrahim/Documents/GitHub/MCDM/backend/routers/criteria.py) | 2.7 KB |  |
| [dematel.py](file:///Users/ibrahim/Documents/GitHub/MCDM/backend/routers/dematel.py) | 2.8 KB |  |
| [demo.py](file:///Users/ibrahim/Documents/GitHub/MCDM/backend/routers/demo.py) | 11.9 KB |  |
| [generator.py](file:///Users/ibrahim/Documents/GitHub/MCDM/backend/routers/generator.py) | 28.5 KB |  |
| [solve.py](file:///Users/ibrahim/Documents/GitHub/MCDM/backend/routers/solve.py) | 53.1 KB |  |
| [weights.py](file:///Users/ibrahim/Documents/GitHub/MCDM/backend/routers/weights.py) | 7.0 KB |  |

## `chat_history/` (2 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [antigravity.md](file:///Users/ibrahim/Documents/GitHub/MCDM/chat_history/antigravity.md) | 475.6 KB |  |
| [extract_chat.py](file:///Users/ibrahim/Documents/GitHub/MCDM/chat_history/extract_chat.py) | 1.3 KB |  |

## `frontend/` (8 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [index.html](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/index.html) | 774 B |  |
| [package-lock.json](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/package-lock.json) | 98.4 KB |  |
| [package.json](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/package.json) | 855 B |  |
| [postcss.config.js](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/postcss.config.js) | 81 B |  |
| [tailwind.config.js](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/tailwind.config.js) | 1.1 KB |  |
| [tsconfig.json](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/tsconfig.json) | 575 B |  |
| [tsconfig.tsbuildinfo](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/tsconfig.tsbuildinfo) | 802 B |  |
| [vite.config.ts](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/vite.config.ts) | 471 B |  |

## `frontend/src/` (3 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [App.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/App.tsx) | 1.9 KB |  |
| [index.css](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/index.css) | 730 B |  |
| [main.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/main.tsx) | 236 B |  |

## `frontend/src/components/` (10 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [DataSourceBadge.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/components/DataSourceBadge.tsx) | 1.6 KB |  |
| [ExpertAverageWeights.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/components/ExpertAverageWeights.tsx) | 8.4 KB |  |
| [FuzzyTopsisExpertPairwiseCard.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/components/FuzzyTopsisExpertPairwiseCard.tsx) | 18.4 KB |  |
| [FuzzyTopsisStepsCard.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/components/FuzzyTopsisStepsCard.tsx) | 37.2 KB |  |
| [MathSym.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/components/MathSym.tsx) | 629 B |  |
| [MatrixManager.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/components/MatrixManager.tsx) | 28.0 KB |  |
| [Navbar.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/components/Navbar.tsx) | 8.9 KB |  |
| [PageHeader.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/components/PageHeader.tsx) | 1.3 KB |  |
| [Sidebar.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/components/Sidebar.tsx) | 9.6 KB |  |
| [VikorCompareSection.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/components/VikorCompareSection.tsx) | 40.0 KB |  |

## `frontend/src/context/` (2 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [MCDMContext.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/context/MCDMContext.tsx) | 21.8 KB |  |
| [ThemeContext.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/context/ThemeContext.tsx) | 1.1 KB |  |

## `frontend/src/lib/` (4 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [api.ts](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/lib/api.ts) | 10.1 KB |  |
| [matrixCsv.ts](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/lib/matrixCsv.ts) | 5.9 KB |  |
| [saaty.ts](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/lib/saaty.ts) | 1.2 KB |  |
| [utils.ts](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/lib/utils.ts) | 1.6 KB |  |

## `frontend/src/pages/` (6 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [ComparePage.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/pages/ComparePage.tsx) | 38.5 KB |  |
| [CriteriaPage.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/pages/CriteriaPage.tsx) | 8.6 KB |  |
| [DematelPage.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/pages/DematelPage.tsx) | 22.4 KB |  |
| [GeneratorPage.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/pages/GeneratorPage.tsx) | 60.1 KB |  |
| [RankingPage.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/pages/RankingPage.tsx) | 48.0 KB |  |
| [WeightsPage.tsx](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/pages/WeightsPage.tsx) | 58.0 KB |  |

## `frontend/src/types/` (1 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [api.ts](file:///Users/ibrahim/Documents/GitHub/MCDM/frontend/src/types/api.ts) | 13.0 KB |  |

## `scripts/` (5 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [generate_data.py](file:///Users/ibrahim/Documents/GitHub/MCDM/scripts/generate_data.py) | 1.9 KB | CLI runner for synthetic workbook generation |
| [run_mcdm_pipeline.py](file:///Users/ibrahim/Documents/GitHub/MCDM/scripts/run_mcdm_pipeline.py) | 7.0 KB | End-to-end MCDM pipeline CLI runner |
| [topsis_check.py](file:///Users/ibrahim/Documents/GitHub/MCDM/scripts/topsis_check.py) | 7.4 KB | Quick TOPSIS verification script |
| [validate_data.py](file:///Users/ibrahim/Documents/GitHub/MCDM/scripts/validate_data.py) | 33.5 KB | Data integrity & schema validator |
| [vikor_check.py](file:///Users/ibrahim/Documents/GitHub/MCDM/scripts/vikor_check.py) | 5.0 KB | Quick VIKOR verification script |

## `tests/` (22 files)

| File | Size | Notes / Role |
| :--- | ---: | :--- |
| [__init__.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/__init__.py) | 54 B |  |
| [conftest.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/conftest.py) | 429 B |  |
| [fuzzy_topsis_validation_syn_data_output.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/fuzzy_topsis_validation_syn_data_output.xlsx) | 17.9 KB | FROZEN Excel validation fixture — DO NOT MODIFY |
| [integration_test.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/integration_test.py) | 6.8 KB |  |
| [syn data corrected 1.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/syn%20data%20corrected%201.xlsx) | 1.76 MB | FROZEN Excel validation fixture — DO NOT MODIFY |
| [test_ahp_judgment_rules.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/test_ahp_judgment_rules.py) | 18.4 KB |  |
| [test_ahp_solver_vs_generator.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/test_ahp_solver_vs_generator.py) | 2.9 KB |  |
| [test_api.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/test_api.py) | 52.9 KB | FastAPI endpoint tests (includes seed-42 Consumer Goods assertion) |
| [test_data_generator.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/test_data_generator.py) | 11.6 KB | Tests 17-sheet generator & RNG streams |
| [test_dematel_fuzzy_topsis.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/test_dematel_fuzzy_topsis.py) | 19.4 KB |  |
| [test_dematel_fuzzy_topsis_validation.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/test_dematel_fuzzy_topsis_validation.py) | 10.3 KB |  |
| [test_fuzzy_ahp_solver.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/test_fuzzy_ahp_solver.py) | 14.4 KB |  |
| [test_fuzzy_topsis_excel_validation.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/test_fuzzy_topsis_excel_validation.py) | 13.3 KB |  |
| [test_gurobi_runtime.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/test_gurobi_runtime.py) | 1.7 KB | Tests Gurobi license & runtime context managers |
| [test_manoj_mathew_fuzzy_topsis.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/test_manoj_mathew_fuzzy_topsis.py) | 4.4 KB |  |
| [test_topsis.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/test_topsis.py) | 23.8 KB |  |
| [test_topsis_ahp.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/test_topsis_ahp.py) | 21.9 KB |  |
| [test_vikor.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/test_vikor.py) | 26.6 KB |  |
| [test_vikor_excel_validation.py](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/test_vikor_excel_validation.py) | 14.7 KB |  |
| [vikor_input_to_output_complete_audit.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/vikor_input_to_output_complete_audit.xlsx) | 46.1 KB | FROZEN Excel validation fixture — DO NOT MODIFY |
| [vikor_validation_calculator_master.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/vikor_validation_calculator_master.xlsx) | 46.5 KB | FROZEN Excel validation fixture — DO NOT MODIFY |
| [vikor_validation_syn_data_output.xlsx](file:///Users/ibrahim/Documents/GitHub/MCDM/tests/vikor_validation_syn_data_output.xlsx) | 21.1 KB | FROZEN Excel validation fixture — DO NOT MODIFY |
