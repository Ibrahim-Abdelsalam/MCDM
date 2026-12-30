# MCDM Decision Support System

This repository contains the working codebase for a supplier-buyer decision support system. It evaluates suppliers and buyers across seven industries and the years 2018–2023, using nine criteria for each side and a qualification gate that fails any company-year where a gated criterion drops below 4.0.

The implemented part of the project is Phase 1: multi-criteria decision making with AHP, Fuzzy AHP, TOPSIS, Fuzzy TOPSIS, VIKOR, and DEMATEL. The application is a FastAPI backend with a React/TypeScript frontend. Phase 2, the two-sided stable matching layer (Gurobi 0–1 integer programming and a Gale–Shapley baseline), is the next part of the project and is not implemented here yet. The Gurobi runtime helper and its tests are already in place.

If you are new to the repository, start with the setup steps below, then open the Data Generation page to create a seeded workbook and load a scenario into the ranking pipeline.

## Running the application

### Requirements

- Python 3.11 or newer
- Node.js 20 or newer with npm
- `gurobipy` and a working Gurobi license only if you want to run the Gurobi runtime checks or future matching work; the rest of the application does not need a license

### Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cd frontend
npm install
cd ..
```

### Development mode

This starts FastAPI with hot reload on port 8000 and the Vite dev server on port 5173. Vite proxies `/api` requests to the backend.

```bash
./run_web.sh dev
```

Or run the two processes separately:

```bash
uvicorn backend.main:app --reload --port 8000

cd frontend
npm run dev
```

Open `http://localhost:5173`.

### Production-style mode

This builds the frontend into `frontend/dist`, then starts FastAPI on port 8000 and serves both the API and the built frontend from there.

```bash
./run_web.sh
```

Open `http://localhost:8000`. Interactive API documentation is available at `http://localhost:8000/docs`.

If `frontend/dist` does not exist, FastAPI still serves the API endpoints on port 8000, but not the web interface.

### About the Dockerfile

There is a `Dockerfile` in the repository root, but its `COPY data/ data/` line refers to a root-level `data/` directory that is not part of this checkout. Fix that path before relying on the container build.

## What the web app does

The sidebar switches between evaluating suppliers and evaluating buyers. The two pools have different criteria, sample companies, and generated datasets.

- **Criteria Definitions** shows the active criteria for the selected pool. You can add, rename, delete, and toggle a criterion between benefit and cost. The Decision Matrix manager is reachable from this page and from the ranking and comparison pages; it lets you edit the working matrix, import or export CSV, save and load company records, and manage the working set of alternatives.
- **Data Generation** generates the deterministic 17-sheet workbook from a seed and company counts. It previews every sheet, exports the full workbook or a single sheet as CSV, and can load a year/industry/entity scenario into the pipeline. The default benchmark is seed 42 with 100 suppliers and 25 buyers.
- **Criteria Weights** provides the Saaty 1–9 pairwise matrix editor with reciprocal values filled automatically. It calculates crisp AHP weights and consistency metrics alongside Fuzzy AHP weights using the current triangular fuzzy number spread. It can show individual expert matrices from the generated panel and the panel averages, and applying a result makes it the active weight set.
- **DEMATEL Causal** accepts a direct-influence matrix, computes the total-relation matrix, dispatches/receives values, prominence and net relation, and separates cause and effect criteria. It includes a causal scatter plot, a draggable influence graph, an alpha threshold slider, and an option to apply prominence weights.
- **MCDM Ranking** runs TOPSIS, Fuzzy TOPSIS, and VIKOR on the current decision matrix. TOPSIS and VIKOR can be viewed with crisp AHP versus Fuzzy AHP weights; VIKOR exposes the `v` parameter. Results include tables, charts, and a radar chart for comparing alternatives across criteria.
- **Method Compare** runs several ranking methods together and shows how the alternatives move between them. It also includes rank-correlation analysis and a weight comparison view for AHP versus Fuzzy AHP.

Quick scenarios in the sidebar load the five-supplier demo, the five-buyer demo, or the textbook example without creating a dataset by hand.

## Generating and validating synthetic data

`app/core/data_generator.py` is the project's data generator.

```bash
# Write datasets/syn_data_seed42.xlsx. The same seed produces a byte-identical file.
python scripts/generate_data.py --seed 42

# Use a different company count. This writes datasets/syn_data_seed42_40sup_10buy.xlsx
# so the standard file is not replaced.
python scripts/generate_data.py --seed 42 --suppliers 40 --buyers 10

# Check one workbook with the independent validator.
python scripts/validate_data.py --workbook datasets/syn_data_seed42.xlsx

# Generate and check several seeds; one seed is generated twice to confirm determinism.
python scripts/validate_data.py --seeds 1 42 123
python scripts/validate_data.py --seeds 1 42 123 --suppliers 40 --buyers 10
```

The validator does not import the generator or the solvers. It reads the workbook and recomputes the derived values independently.

The generator writes these sheets in order:

`Criteria`, `Suppliers`, `Buyers`, `Supplier_Ratings`, `Buyer_Ratings`, `Qualification`, `Events_Log`, `Experts`, `AHP_Pairwise`, `AHP_Pairwise_Fuzzy`, `AHP_Weights`, `AHP_Weights_Avg`, `AHP_Consistency`, `Config`, `DEMATEL_Direct`, `Fuzzy_TOPSIS_Scale`, and `Fuzzy_TOPSIS_Ratings`.

The default workbook has 100 suppliers and 25 buyers. Supported ranges are 5–500 suppliers and 5–200 buyers. With non-default counts, the label and event counts keep their proportions, the expert panel and judgments stay the same, and the `Config` sheet records the supplier and buyer counts. The validator reads those counts from the workbook.

The seeded generator works as follows:

- The seed decides which company gets which label, the raw values, events, AHP judgments, DEMATEL influences, and expert noise.
- Ratings have nine rows per company-year, with `raw_value` between 1 and 10 to two decimals and a year-to-year change of at most 3 points. A `gate_status` is `fail` exactly when a gated criterion is below 4.0; it is blank for criteria without a gate. A company-year is qualified only when no gate fails.
- `Cost / Price Competitiveness` is the only cost criterion, so a higher raw value is worse there. Events affect the relevant criteria in the direction of their impact.
- AHP uses the 36 upper-triangle Saaty judgments per matrix. Each expert has a different noise level; any matrix with `CR > 0.10` is redrawn. `AHP_Weights`, `AHP_Consistency`, and the average sheet are computed from those judgments.
- `AHP_Weights_Avg` is the simple average of each criterion's AHP weight across the expert panel. The solvers do not read this sheet; `run_group_pipeline` combines the expert judgment matrices first, so its weights can differ slightly.
- Fuzzy AHP uses `(1, 1, 1)` for 1, `(9, 9, 9)` for 9, and `(k - tfn_delta, k, k + tfn_delta)` limited to 1–9 for 2–8, with reciprocals `(1/u, 1/m, 1/l)`. The `l`, `m`, and `u` cells are formulas that read `tfn_delta` from `Config` (cell `B2`).
- DEMATEL has one full 9×9 matrix per expert and scenario, with integers 0–4 and a zero diagonal. The typical influence levels are modelling assumptions, not empirical expert findings.
- Fuzzy TOPSIS has five experts per scenario and entity type rating each qualified company. Companies that fail a gate are not rated for that year.
- The current generator uses fixed 3% annual supplier attrition. Buyers are not deactivated.

The web generator and the CLI share the same raw-score model. The older `DatasetGenerator` helper still writes a simpler CSV matrix to `app/data/{entity_type}/datasets/`, which is what the Data Generation UI can use for quick scenarios.

## MCDM methods

The ranking pipeline is:

`AHP (eigenvector weights and consistency check) -> Fuzzy AHP (uncertainty-adjusted weights) -> TOPSIS and VIKOR (rank alternatives using the final weights)`

AHP and Fuzzy AHP only weight criteria; they do not rank alternatives. See `scripts/run_mcdm_pipeline.py` for a complete run on a generated workbook:

```bash
python scripts/run_mcdm_pipeline.py --seed 42 --year 2023 --top 10
```

- **AHP**: Saaty's principal eigenvector `A w = lambda_max w`, normalized to sum to 1. Consistency is `CI = (lambda_max - n) / (n - 1)` and `CR = CI / RI`; a matrix with `CR > 0.10` is flagged. Missing, duplicate, non-reciprocal, and out-of-range judgments are rejected, while values within 1% of a reciprocal and combined non-integer judgments are accepted.
- **Fuzzy AHP**: the crisp pairwise matrix is fuzzified around each judgment using `tfn_delta` (default 1), then Buckley's fuzzy geometric mean gives triangular fuzzy weights, which are defuzzified by centroid and normalized. The spread is set on the Criteria Weights page, in the API, or in `Config`.
- **TOPSIS**: vector-normalized decision matrix, distances to ideal and anti-ideal solutions, and closeness `C = D- / (D+ + D-)`.
- **Fuzzy TOPSIS**: uses the Fuzzy TOPSIS linguistic scale and the qualified companies' expert ratings from the generated workbook, with Fuzzy AHP weights.
- **VIKOR**: min-max normalization, group utility `S`, individual regret `R`, and compromise index `Q` with the `v` parameter in `[0, 1]`. The reported score is oriented so higher is better, matching the other ranking columns.
- **DEMATEL**: direct-influence matrix, normalization, total-relation matrix `T = X (I - X)^-1`, dispatcher/receiver vectors `D` and `R`, prominence `D + R`, and net relation `D - R`.

## API overview

All API routes are under `/api`. The table lists the main endpoints; the OpenAPI page at `/docs` is the source of truth for request and response fields.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Health check and list of registered methods |
| POST | `/api/weights` | AHP or Fuzzy AHP weights and consistency metrics |
| GET | `/api/weights/expert-averages` | Expert AHP/Fuzzy AHP weights and panel averages for a generated dataset |
| POST | `/api/solve` | Run a single solver on the workspace decision matrix |
| POST | `/api/solve/dataset` | Run a solver on a generated workbook scenario |
| POST | `/api/solve/vikor-compare` | Compare VIKOR results with crisp AHP versus Fuzzy AHP weights |
| POST | `/api/solve/topsis-compare` | Compare TOPSIS results with crisp AHP versus Fuzzy AHP weights |
| POST | `/api/solve/fuzzy-topsis-compare` | Compare Fuzzy TOPSIS expert-weight contexts |
| POST | `/api/solve/dataset/vikor-compare` | VIKOR comparison on a generated dataset |
| POST | `/api/dematel` | DEMATEL analysis, cause/effect groups, and influence edges |
| POST | `/api/compare` | Run multiple methods and return rankings and rank correlations |
| POST | `/api/compare/weights` | Compare AHP and Fuzzy AHP weight sets |
| GET/POST/PUT/DELETE | `/api/criteria` | Read, add, update, or delete criteria for `entity_type` |
| GET/POST/DELETE | `/api/companies` | List, save, or delete company records; `POST /generate` creates synthetic companies |
| GET | `/api/demo-data` | Built-in supplier, buyer, and textbook demo scenarios |
| GET | `/api/generator/workbook` | Generate or fetch a workbook summary and sheets |
| POST | `/api/generator/generate` | Generate a workbook for a seed and company counts |
| GET | `/api/generator/sheet/{sheet_name}` | Fetch one sheet with paging and filters |
| GET | `/api/generator/export-xlsx` | Download the generated workbook as `.xlsx` |
| GET | `/api/generator/export-csv/{sheet_name}` | Download one sheet as CSV |
| POST | `/api/generator/load-into-pipeline` | Load a generated scenario into the active pipeline |

CORS is configured for the local development origins on ports 5173, 3000, and 8000.

## Project layout

```text
app/
  config.py                   shared constants such as score range and default VIKOR v
  core/
    ahp.py                    AHP solver and consistency checks
    fuzzy_ahp.py              Fuzzy AHP, TFN helpers, expert aggregation
    topsis.py                 TOPSIS solver and dataset helpers
    fuzzy_topsis.py           Fuzzy TOPSIS solver and linguistic scale helpers
    vikor.py                  VIKOR solver and comparisons
    dematel.py                DEMATEL solver
    solver_engine.py          pipeline orchestrator (run_pipeline, run_group_pipeline, run_analysis)
    normalizer.py             normalization helpers
    criteria.py               criteria configuration backed by app/data/criteria.json
    company_manager.py        saved company records in JSON
    dataset_generator.py      simple generated CSV datasets
    data_generator.py         explicit 17-sheet synthetic workbook generator
    gurobi_runtime.py         managed Gurobi environment/model context managers and status check
    exceptions.py             custom exceptions
  export/
    excel_exporter.py         formatted Excel result exports
    chart_generator.py        PNG charts for results
  data/
    criteria.json             supplier and buyer criteria definitions
    supplier/companies/       sample supplier JSON records
    buyer/companies/          sample buyer JSON records
backend/
  main.py                     FastAPI app, CORS, static frontend serving
  schemas.py                  Pydantic request/response models
  routers/
    weights.py, solve.py, dematel.py, compare.py
    criteria.py, companies.py, demo.py, generator.py
frontend/
  src/
    App.tsx                   page navigation
    pages/                    Criteria, Generator, Weights, Dematel, Ranking, Compare
    components/               matrix manager, expert/weights cards, charts, layout components
    context/                  shared MCDM state and theme context
    lib/api.ts                typed API client
    types/api.ts              frontend request/response types
scripts/
  generate_data.py            generate the 17-sheet workbook
  validate_data.py            independent workbook validator
  run_mcdm_pipeline.py        run the full AHP -> Fuzzy AHP -> TOPSIS/VIKOR pipeline
  topsis_check.py             diagnostic TOPSIS check
  vikor_check.py              diagnostic VIKOR check
tests/
  test_*.py                   solver, generator, API, and validation tests
  *.xlsx                      frozen validation fixtures
```

The old Streamlit/PyQt desktop entry points and `weight_manager.py` are not part of this checkout. The current application is the FastAPI backend plus the React frontend.

## Tests

Run the full suite from the repository root:

```bash
python -m pytest -q
```

At the time of writing this README, the suite ends with `615 passed, 5 xfailed`. The `xfailed` cases are expected markers, not failures. The suite covers the solvers, data generator, API endpoints, DEMATEL, and the Excel validation checks.

The Excel files in `tests/` are fixed validation fixtures. Do not edit or regenerate them when changing application code; the tests compare against those exact files.

`tests/integration_test.py` is also a convenience end-to-end check:

```bash
python -m tests.integration_test
```

## Data storage and files

- Criteria definitions live in `app/data/criteria.json` and are managed through `CriteriaConfig`.
- Saved company records live under `app/data/supplier/companies/` and `app/data/buyer/companies/` as JSON files.
- Generated workbooks are written to `datasets/` by the CLI and downloaded from the Data Generation page.
- Result exports and charts go to `app/data/results/`. That directory is ignored by git except for its placeholder.
- There is no database or authentication layer; the app works with local files and in-memory state.

A saved company record has this shape:

```json
{
  "company_name": "Apex Logistics",
  "entity_type": "supplier",
  "scores": {
    "Quality Performance": 9.2,
    "Delivery Performance": 8.5,
    "Cost / Price Competitiveness": 7.0
  }
}
```

## Current scope and limitations

- Phase 1 MCDM is implemented; Phase 2 stable matching is not implemented yet.
- The generated workbook currently uses fixed 3% supplier attrition.
- There is no authentication, user accounts, or database.
- The sample criteria and data are fixed to the project's supplier and buyer definitions; criteria can be edited through the UI and API, but the workbook generator's canonical layout assumes the nine project criteria.
- Gurobi support is limited to the runtime helper in `app/core/gurobi_runtime.py` and its tests. Downstream matching code must use `gurobi_env` and `gurobi_model` from that module.

## License

MIT License. See `LICENSE`.
