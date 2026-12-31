# Repo Map

Local GitHub repo root: `/Users/ibrahim/Documents/GitHub/MCDM`

## `app/core/`
- `data_generator.py` — 17-sheet synthetic workbook generator (7 streams).
- `gurobi_runtime.py` — managed `gurobi_env()` / `gurobi_model()` context managers, `check_gurobi_status()`.
- MCDM: `ahp.py`, `fuzzy_ahp.py`, `dematel.py`, `topsis.py`, `fuzzy_topsis.py`, `vikor.py`, `solver_engine.py`, `criteria.py`, `normalizer.py`, `company_manager.py`, `dataset_generator.py`, `exceptions.py`.
- **Planned matching:** `app/core/matching/` package (`MatchingInstance`, `MatchingSolver`, `MatchingResult`, `verify_stability`, `IPStableMatcher`, later `GaleShapleyMatcher`).

## `app/data/`
- `criteria.json`, `supplier/`, `buyer/`, `results/`.

## `backend/`
- `main.py`, `schemas.py`
- `routers/`: `solve.py`, `compare.py`, `weights.py`, `criteria.py`, `dematel.py`, `generator.py`, `companies.py`, `demo.py`.
- **Planned:** `routers/matching.py` with `GET /api/matching/status`, `POST /api/matching/solve`.

## `frontend/src/`
- `pages/`: `WeightsPage.tsx`, `RankingPage.tsx`, `CriteriaPage.tsx`, `ComparePage.tsx`, `DematelPage.tsx`, `GeneratorPage.tsx`.
- `components/`, `context/MCDMContext.tsx`, `lib/api.ts`, `types/api.ts`.
- **Planned:** `MatchingPage.tsx` in `App.tsx` and `Sidebar.tsx`.

## Other
- `scripts/`: `generate_data.py`, `validate_data.py`, `run_mcdm_pipeline.py`, `topsis_check.py`, `vikor_check.py`.
- `tests/`: 15 test files + frozen fixtures (`syn data corrected 1.xlsx`, `vikor_*`, `fuzzy_topsis_validation_syn_data_output.xlsx`). Never modify fixtures.
- `datasets/`, `stress_tests/`, `chat_history/`.

## Workbook Sheets (17)
`Criteria`, `Suppliers`, `Buyers`, `Supplier_Ratings`, `Buyer_Ratings`, `Qualification`, `Events_Log`, `Experts`, `AHP_Pairwise`, `AHP_Pairwise_Fuzzy`, `AHP_Weights`, `AHP_Weights_Avg`, `AHP_Consistency`, `Config`, `DEMATEL_Direct`, `Fuzzy_TOPSIS_Scale`, `Fuzzy_TOPSIS_Ratings`.
