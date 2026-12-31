# MCDM Decision Support System

This repository contains the working codebase for a supplier-buyer decision support system. It evaluates suppliers and buyers across seven industries and the years 2018–2023, using nine criteria for each side and a qualification gate that fails any company-year where a gated criterion drops below 4.0.

The implemented part of the project is Phase 1: multi-criteria decision making with AHP, Fuzzy AHP, TOPSIS, Fuzzy TOPSIS, VIKOR, and DEMATEL. The application is a FastAPI backend with a React/TypeScript frontend. Phase 2, the two-sided stable matching layer, has its core in `app/core/matching/`: company scores by three ranking methods over three years, Gale–Shapley, and the 0–1 model solved with HiGHS through SciPy. The Matching page and the `/api/matching` routes use it.

If you are new to the repository, start with the setup steps below, then open the Data Generation page to create a seeded workbook and load a scenario into the ranking pipeline.

## Running the application

### Requirements

- Python 3.11 or newer
- Node.js 20 or newer with npm
- `gurobipy` and a working Gurobi license only if you want to run the Gurobi runtime checks; the application and the matching layer do not need them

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
- **Data Generation** generates the deterministic 18-sheet workbook from a seed, company counts and an industry. It previews every sheet, exports the full workbook or a single sheet as CSV, and can load a year/industry/entity scenario into the pipeline. The default benchmark is seed 42 with 15 suppliers and 5 buyers in the Automotive industry.
- **Criteria Weights** provides the Saaty 1–9 pairwise matrix editor with reciprocal values filled automatically. It calculates crisp AHP weights and consistency metrics alongside Fuzzy AHP weights using the current triangular fuzzy number spread. It can show individual expert matrices from the generated data, one company's average, and the market average, and applying a result makes it the active weight set.
- **DEMATEL Causal** accepts a direct-influence matrix, computes the total-relation matrix, dispatches/receives values, prominence and net relation, and separates cause and effect criteria. It includes a causal scatter plot, a draggable influence graph, an alpha threshold slider, and an option to apply prominence weights.
- **MCDM Ranking** runs TOPSIS, Fuzzy TOPSIS, and VIKOR on the current decision matrix. TOPSIS and VIKOR can be viewed with crisp AHP versus Fuzzy AHP weights; VIKOR exposes the `v` parameter. Results include tables, charts, and a radar chart for comparing alternatives across criteria.
- **Method Compare** runs several ranking methods together and shows how the alternatives move between them. It also includes rank-correlation analysis and a weight comparison view for AHP versus Fuzzy AHP.
- **Matching** matches the buyers and suppliers of one industry and year. It shows the three ranking methods side by side with their agreement, lets you choose one, and shows the 0–1 model next to Gale–Shapley. Year weights, places, Terminated pairs and every expert's judgments can be changed there. The changes are kept in the browser for each workbook; the generated workbook does not change.

With a generated scenario loaded, the Weights, DEMATEL, Ranking and Compare pages have a **Judged by** selector: the average of all companies' experts, or one company's own five.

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
python scripts/validate_data.py --seeds 1 42 123 --suppliers 40 --buyers 10 --industry "All industries"
```

The validator does not import the generator or the solvers. It reads the workbook and recomputes the derived values independently.

The generator writes these sheets in order:

`Criteria`, `Suppliers`, `Buyers`, `Supplier_Ratings`, `Buyer_Ratings`, `Qualification`, `Events_Log`, `Experts`, `AHP_Pairwise`, `AHP_Pairwise_Fuzzy`, `AHP_Weights`, `AHP_Weights_Avg`, `AHP_Consistency`, `Config`, `DEMATEL_Direct`, `Fuzzy_TOPSIS_Scale`, `Fuzzy_TOPSIS_Ratings`, and `Terminated_Pairs`.

The default workbook has 15 suppliers and 5 buyers, all in the Automotive industry, so that every buyer can deal with every supplier. Supported ranges are 5–500 suppliers and 5–200 buyers, in one industry or spread over all seven (`--industry "All industries"`). Label and event counts keep their proportions at any size, and the `Config` sheet records the seed, counts and industry. A market whose largest sheet would not fit in Excel (1,048,576 rows) is refused with a message; for example, 100 suppliers and 25 buyers need `"All industries"`.

The seeded generator works as follows:

- The seed decides which company gets which label, the raw values, events, AHP judgments, DEMATEL influences, and expert noise.
- Ratings have nine rows per company-year, with `raw_value` between 1 and 10 to two decimals and a year-to-year change of at most 3 points. A `gate_status` is `fail` exactly when a gated criterion is below 4.0; it is blank for criteria without a gate. A company-year is qualified only when no gate fails.
- `Cost / Price Competitiveness` is the only cost criterion, so a higher raw value is worse there. Events affect the relevant criteria in the direction of their impact.
- AHP uses the 36 upper-triangle Saaty judgments per matrix. Every company has its own five experts, who give a new matrix every year the company operates: a buyer's experts judge the supplier criteria and a supplier's experts judge the buyer criteria. A company's experts share its priorities, and each expert has a different noise level; any matrix with `CR > 0.10` is redrawn. `AHP_Weights`, `AHP_Consistency`, and the average sheet are computed from those judgments.
- `AHP_Weights_Avg` holds each company's own weights per year: the simple average of its five experts' AHP weights. The current pages rank with the market average, the mean over all companies on the judging side. The solvers do not read this sheet; `run_group_pipeline` combines the expert judgment matrices first, so its weights can differ slightly.
- Fuzzy AHP uses `(1, 1, 1)` for 1, `(9, 9, 9)` for 9, and `(k - tfn_delta, k, k + tfn_delta)` limited to 1–9 for 2–8, with reciprocals `(1/u, 1/m, 1/l)`. The `l`, `m`, and `u` cells are formulas that read `tfn_delta` from `Config` (cell `B2`).
- DEMATEL has one full 9×9 matrix per expert and year, with integers 0–4 and a zero diagonal. The typical influence levels are modelling assumptions, not empirical expert findings.
- For Fuzzy TOPSIS, each company's five experts rate every qualified company on the other side of its industry, so each buyer-supplier pair has its own ratings. Companies that fail a gate are not rated for that year.
- `Terminated_Pairs` lists 5% of the possible buyer-supplier pairs, whose relationship ended, with the year it ended.
- 3 of every 100 suppliers stop operating once during the six years (none in the default workbook). Buyers are not deactivated.

The web generator and the CLI share the same raw-score model. The older `DatasetGenerator` helper still writes a simpler CSV matrix to `app/data/{entity_type}/datasets/`, which is what the Data Generation UI can use for quick scenarios.

## Matching

```bash
python scripts/run_matching.py --year 2023 --buyer-places 4 --supplier-places 2 --year-weights 0.2 0.3 0.5
```

1. **Scores.** Each company ranks the qualified companies on the other side of its industry with its own five experts' average Fuzzy AHP weights, by TOPSIS, VIKOR and Fuzzy TOPSIS, separately for the matching year and the two years before it. The three years are weighted 0.2 / 0.3 / 0.5. An earlier year in which the partner failed a gate counts as 0; a company that fails in the matching year is not in the market.
2. **Market.** One method gives both sides' satisfaction. Pairs in `Terminated_Pairs` that ended in or before the matching year are refused. Every company has a number of places.
3. **Matching.** Gale–Shapley (either side proposing) and the 0–1 model, which finds the stable matching with the highest total satisfaction. On the Matching page, scoring updates automatically, but the matching starts only when you press **Run matching**; changing any matching input clears the old result until you press it again. The stable and unrestricted 0–1 solves are independent, so one can fail without losing the other. The 0–1 model runs on HiGHS through SciPy by default, or on Gurobi through `app/core/gurobi_runtime.py` when chosen in the Matching page (`solver`: `"highs"` or `"gurobi"` in the API). Every result is checked for blocking pairs by separate code.

Every `/api/matching/solve` attempt is appended to `app/data/matching_history.jsonl`, including partial and failed solver runs. Each line stores the full request, the response or solver errors, a status (`solved`, `partial`, or `unsolved`), timing, and metadata, so teammates see earlier cases after pulling the repository. The dedicated Solver History page (sidebar, Two-Sided Matching group) shows the stored cases (including both Gale–Shapley directions) newest first; read them with `GET /api/matching/history` or inspect the file directly. Set `MCDM_MATCHING_HISTORY` to use another path.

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
- **Fuzzy TOPSIS**: for an unchanged generated scenario, combines the experts' ratings in `Fuzzy_TOPSIS_Ratings` (smallest `l`, average `m`, largest `u`). Data that was typed in, imported or edited has no expert ratings, so each raw score is turned into its linguistic term. The Ranking page uses Fuzzy AHP weights.
- **VIKOR**: min-max normalization, group utility `S`, individual regret `R`, and compromise index `Q` with the `v` parameter in `[0, 1]`. The reported score is oriented so higher is better, matching the other ranking columns.
- **DEMATEL**: direct-influence matrix, normalization, total-relation matrix `T = X (I - X)^-1`, dispatcher/receiver vectors `D` and `R`, prominence `D + R`, and net relation `D - R`.

## API overview

All API routes are under `/api`. The table lists the main endpoints; the OpenAPI page at `/docs` is the source of truth for request and response fields.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Health check and list of registered methods |
| POST | `/api/weights` | AHP or Fuzzy AHP weights and consistency metrics |
| GET | `/api/weights/expert-averages` | Expert AHP weights and company averages, per company and year |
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
| POST | `/api/generator/load-into-pipeline` | Load a generated scenario into the active pipeline, judged by every company's experts or one company's |
| GET | `/api/matching/industries` | Industries of a workbook, and which can be matched in a year |
| POST | `/api/matching/scores` | Every company's scores for its possible partners by three methods, and their agreement |
| POST | `/api/matching/solve` | Match the market by the 0–1 model and Gale–Shapley |
| GET | `/api/matching/history` | Previous matching solves and their metadata, newest first |
| GET | `/api/matching/judgments` | One company's five expert matrices as generated |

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
    data_generator.py         explicit 18-sheet synthetic workbook generator
    gurobi_runtime.py         managed Gurobi environment/model context managers and status check
    workbook_inputs.py        expert matrices and combined ratings read from a generated workbook
    matching/                 company scores, market, Gale–Shapley, 0–1 model (HiGHS), stability check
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
    pages/                    Criteria, Generator, Weights, Dematel, Ranking, Compare, Matching
    components/               matrix manager, expert/weights cards, charts, layout components
    context/                  shared MCDM state and theme context
    lib/api.ts                typed API client
    types/api.ts              frontend request/response types
scripts/
  generate_data.py            generate the 18-sheet workbook
  validate_data.py            independent workbook validator
  run_mcdm_pipeline.py        run the full AHP -> Fuzzy AHP -> TOPSIS/VIKOR pipeline
  run_matching.py             score and match one generated market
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

- Phase 1 MCDM and Phase 2 stable matching are implemented.
- The generated workbook currently uses fixed 3% supplier attrition.
- There is no authentication, user accounts, or database.
- The sample criteria and data are fixed to the project's supplier and buyer definitions; criteria can be edited through the UI and API, but the workbook generator's canonical layout assumes the nine project criteria.
- The matching model uses HiGHS by default, which comes with SciPy. Gurobi is an optional engine through `app/core/gurobi_runtime.py`; it needs `gurobipy` and a working license.

## License

MIT License. See `LICENSE`.
