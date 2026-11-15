# Multi-Criteria Decision Support System (MCDM DSS)

A comprehensive multi-criteria decision-support platform for **Supplier and Buyer Selection** featuring 6 MCDM methods:
- **AHP** (Analytic Hierarchy Process)
- **Fuzzy AHP** (Triangular Fuzzy Numbers with Buckley's fuzzy geometric mean)
- **TOPSIS** (Technique for Order of Preference by Similarity to Ideal Solution)
- **Fuzzy TOPSIS** (Fuzzy Positive/Negative Ideal Solutions)
- **VIKOR** (Compromise Ranking with Compromise Solution Verification)
- **DEMATEL** (Decision Making Trial and Evaluation Laboratory for Causal Mapping)

---

## 🌟 Modern Web Platform (FastAPI + React)

A modern, responsive full-stack decision-support dashboard built with **FastAPI** (Python 3.11+) and **React** (Vite, TypeScript, Tailwind CSS, TanStack Table, Apache ECharts, React Query).

### 🚀 Quick Start (Web Platform)

#### Option 1: Unified Production Mode (Single Command, Single URL)
FastAPI automatically serves both the REST API endpoints (`/api/...`) and the production-built React frontend (`/`) at `http://localhost:8000`:

```bash
# Build frontend and start FastAPI server
./run_web.sh
# Or manually:
cd frontend && npm run build && cd ..
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```
Then open your browser to **`http://localhost:8000`**.

#### Option 2: Development Mode (Hot Reload)
Run the backend with hot-reload and Vite dev server with proxy:

```bash
# Terminal 1 - Backend API:
uvicorn backend.main:app --reload --port 8000

# Terminal 2 - Frontend Dev Server:
cd frontend
npm run dev
```
Open **`http://localhost:5173`** (Vite proxies all `/api` requests to port 8000).

#### Option 3: Docker
```bash
# Build and run container
docker build -t mcdm-platform .
docker run -p 8000:8000 mcdm-platform
```

---

### 🖥️ Web Platform Features

1. **Criteria Definitions Page**:
   - Dynamic criteria configuration (add, rename or remove criteria, toggle Benefit vs. Cost).
   - **Manage Decision Matrix & Entities** opens the Company & Decision Matrix Manager, also reachable from the Ranking and Method Compare pages:
     - **Decision Matrix**: type new companies, edit scores cell by cell, delete rows, import a CSV (`Alternative_ID, Criterion_1, Criterion_2, ...`) and export the table.
     - **Company Repository**: list, load and delete saved records in `app/data/{role}/companies/`, and save the table there. The repository only stores the canonical criteria with scores from 1 to 10.
     - **Weight Profiles**: create, edit, rename, apply or delete saved profiles. `Equal Weights` is protected.
   - A badge shows what is being ranked: `Custom User Matrix`, `Benchmark Demo` or `Generated Synthetic`.
   - Companies can also come from **Load Scenario** on the Data Generation page, or the **Quick Scenarios** demos in the sidebar, which open the Ranking page.

2. **Weights Page**:
   - Saaty 1–9 pairwise comparison matrix editor with automatic reciprocal filling ($a_{ji} = 1 / a_{ij}$).
   - **AHP** (principal eigenvector) followed by **Fuzzy AHP** (Triangular Fuzzy Numbers), with crisp and fuzzy weights shown side by side.
   - Real-time consistency verification with badge showing $\lambda_{\max}$, Consistency Index ($CI$), and Saaty Consistency Ratio ($CR \le 0.10$ green, $> 0.10$ red).
   - ECharts bar chart visualizing the final criteria weights.
   - "Apply to Global Weights" button to sync computed weights into the decision pipeline.

3. **Ranking Page**:
   - Multi-method solver: **TOPSIS**, **Fuzzy TOPSIS**, and **VIKOR**.
   - VIKOR weight of maximum group utility slider ($v \in [0, 1]$).
   - Top-3 winner podium with visual badges.
   - Ranked alternatives table showing rank, composite scores, and intermediate metrics ($S_i, R_i, Q_i$ for VIKOR; $d_i^+, d_i^-$ for TOPSIS).
   - Interactive Apache ECharts horizontal score bar chart.
   - **Multi-alternative Radar Chart** allowing users to select and visually cross-compare any subset of suppliers across all criteria.

4. **DEMATEL Page**:
   - Direct-influence relation matrix editor with scale guidance (0: No influence, 4: Very high).
   - Computes normalized matrix $X$, total-relation matrix $T$, Dispatcher vector $D$, Receiver vector $R$, Prominence ($D + R$), and Net Relation ($D - R$).
   - Automatic classification into **Cause Group** ($D - R > 0$) vs **Effect Group** ($D - R < 0$).
   - **Interactive Causal Scatter Plot** ($X = D + R, Y = D - R$) with zoom/pan and quadrant divider lines.
   - **Interactive Network Graph** with directional influence arrows and draggable nodes.
   - **Live $\alpha$ Threshold Slider** with auto-calculated default ($\alpha = \text{mean}(T)$) to filter network edges dynamically.
   - "Apply Prominence Weights" button to use DEMATEL centrality directly as decision weights.

5. **Compare Page**:
   - Multi-method side-by-side evaluation (compare TOPSIS, VIKOR, AHP, Fuzzy AHP, etc. simultaneously).
   - **Bump/Trajectory Rank Chart** showing how supplier positions shift across methodologies.
   - **Spearman Rank Correlation Heatmap Matrix** calculating pairwise $\rho$ coefficients between methods to quantify ranking consistency and detect methodological divergences.
   - Consolidated summary ranking table.

---

### 📡 REST API Reference

The FastAPI backend exposes the following endpoints (interactive OpenAPI docs at **`http://localhost:8000/docs`**):

| Endpoint | Method | Description |
|---|---|---|
| `/api/health` | `GET` | Server health check and list of active MCDM solver modules. |
| `/api/weights` | `POST` | Computes weights from pairwise matrix using AHP or Fuzzy AHP; returns $\lambda_{\max}$, $CI$, $CR$, and consistency status. |
| `/api/weights/expert-averages` | `GET` | Returns each expert's AHP weight next to the average per scenario, for an `entity_type` and `seed` of the generated dataset. |
| `/api/solve` | `POST` | Executes TOPSIS, Fuzzy TOPSIS, VIKOR, AHP, or Fuzzy AHP; returns ranks, scores, and intermediate metrics. |
| `/api/dematel` | `POST` | Computes total-relation matrix $T$, $D, R, D+R, D-R$, cause/effect groups, and network graph edges filtered by threshold $\alpha$. |
| `/api/compare` | `POST` | Executes multiple selected solvers on a single decision matrix; returns consolidated ranks and Spearman rank correlation matrix. |
| `/api/demo-data` | `GET` | Returns ready-to-run demo datasets: a 5-supplier scenario and the textbook worked example. |

---

## 🖥️ PyQt6 Desktop UI (Preserved & Untouched)

The original PyQt6 desktop application is fully preserved and operates independently:

```bash
# Run desktop UI
python app/main.py
```

---

## 🧪 Automated Test Suite

Run the complete 185-test regression and API verification suite:

```bash
pytest tests/
```
Output includes 178 solver unit & integration tests plus 7 FastAPI endpoint validation tests:
```
tests/integration_test.py .
tests/test_api.py .......
tests/test_dematel_fuzzy_topsis.py ...............................
tests/test_platform_generator.py .......
tests/test_topsis_ahp.py ................................
tests/test_vikor.py ....................................................
======================= 185 passed in 4.65s =======================
```

## System Architecture

```
/app
├── main.py                    # Streamlit UI entry point
├── config.py                  # Shared configuration
├── /core                      # MCDM computation engines
│   ├── criteria.py           # Fixed evaluation criteria
│   ├── company_manager.py    # Company data persistence
│   ├── weight_manager.py     # Weight scheme management
│   ├── data_generator.py     # Seeded data generator
│   ├── dataset_generator.py  # Saves generated matrices as CSV for the app
│   ├── normalizer.py         # Data normalization utilities
│   ├── ahp.py               # AHP solver
│   ├── topsis.py            # TOPSIS solver
│   ├── vikor.py             # VIKOR solver
│   └── solver_engine.py     # Analysis orchestrator
└── /export                    # Report generation
    ├── excel_exporter.py     # Excel workbook generation
    └── chart_generator.py    # Chart visualization

/data
├── /supplier
│   ├── /companies          # Supplier JSON records
│   ├── /weights            # Weight scheme files
│   ├── /datasets           # Generated CSV datasets
│   └── /results            # Analysis outputs
└── /buyer
    ├── /companies
    ├── /weights
    ├── /datasets
    └── /results

/tests
└── integration_test.py       # End-to-end validation
```

## Installation

### Prerequisites
- Python 3.9+
- pip or conda

### Quick Setup

```bash
# Clone or navigate to the project
cd MCDM_System

# Install dependencies
pip install -r requirements.txt

# Verify installation
python -m tests.integration_test
```

## Usage

### Running the Web UI

```bash
streamlit run app/main.py
```

The UI opens at `http://localhost:8501` with 5 pages:

1. **🏠 Home** — System overview and statistics
2. **🏢 Manage Companies** — Add/remove supplier or buyer records
3. **⚖️ Manage Weight Schemes** — Create/delete custom weight profiles
4. **⚙️ Generate Test Data** — Create synthetic datasets for testing
5. **🚀 Run Analysis** — Execute MCDM analysis and export results

### Programmatic Usage

```python
from app.core.dataset_generator import DatasetGenerator
from app.core.solver_engine import MCDMSolverEngine
from app.core.weight_manager import WeightSchemeManager

# Generate synthetic suppliers
generator = DatasetGenerator()
dataset = generator.generate("supplier", n=50, seed=42)

# Create a weight scheme
weight_mgr = WeightSchemeManager()
weight_mgr.save_scheme("supplier", "Equal Weights", 
    {criterion: 1.0 for criterion in [...]}
)

# Run analysis
engine = MCDMSolverEngine()
results = engine.run_analysis(
    "supplier",
    dataset,
    ["Equal Weights"],
    ["TOPSIS", "VIKOR"],
    v=0.5
)

# Or run the full pipeline from a pairwise matrix:
# AHP (eigenvector weights + CR check) -> Fuzzy AHP (final weights) -> TOPSIS and VIKOR
pipeline = engine.run_pipeline(pairwise_matrix, dataset, criteria_names)
```

### Data Generator

`app/core/data_generator.py` is the project's only data generator. Generate the 20-sheet workbook for a seed, then check it with the separate validator:

```bash
# Writes datasets/syn_data_seed42.xlsx. The same seed gives a byte-identical file.
python scripts/generate_data.py --seed 42

# Choose the number of companies (default 100 suppliers and 25 buyers; 5-500 suppliers, 5-200 buyers).
# Writes datasets/syn_data_seed42_40sup_10buy.xlsx, so the standard file is never replaced.
python scripts/generate_data.py --seed 42 --suppliers 40 --buyers 10

# Check one workbook
python scripts/validate_data.py --workbook datasets/syn_data_seed42.xlsx

# Generate and check several seeds, run one twice to compare the files, and print a pass/fail table
python scripts/validate_data.py --seeds 1 42 123
python scripts/validate_data.py --seeds 1 42 123 --suppliers 40 --buyers 10
```

The validator imports nothing from the generator or the solvers. It reads the workbook and recomputes every derived value with its own copy of the rules.

With other company numbers, the label, event and relationship counts keep the standard proportions, the experts and their judgments stay the same, and the `Config` sheet also records `n_suppliers` and `n_buyers`. The standard workbook is unchanged. The validator reads the numbers from the `Suppliers` and `Buyers` sheets. Its cost-direction limits are set for the standard workbook, so for other numbers it checks only the sign of those links.

Sheets, in order: `Criteria`, `Suppliers`, `Buyers`, `Supplier_Ratings`, `Buyer_Ratings`, `Qualification`, `Events_Log`, `Experts`, `AHP_Pairwise`, `AHP_Pairwise_Fuzzy`, `AHP_Weights`, `AHP_Weights_Avg`, `AHP_Consistency`, `Supplier_Business_Vars`, `Buyer_Business_Vars`, `Relationships`, `Config`, `DEMATEL_Direct`, `Fuzzy_TOPSIS_Scale`, `Fuzzy_TOPSIS_Ratings`.

What the seed changes:
- **Drawn at random**: which company gets which label (the number of companies per industry, country, size and segment stays fixed), creation years, raw values, events, AHP judgments, DEMATEL influences and expert noise.
- **Computed from those inputs**: `linguistic_value`, the fuzzy `l`, `m`, `u`, `gate_status`, `Qualification`, `AHP_Weights`, `AHP_Weights_Avg`, `AHP_Consistency`, `Fuzzy_TOPSIS_Ratings`, the business variables and the relationship values.
- **Row counts**: fixed for every sheet except `Fuzzy_TOPSIS_Ratings`, which has 3 experts x 9 criteria x the number of qualified company-years.

Rules the generator follows:
- **Ratings**: 9 rows per company-year, `raw_value` from 1 to 10 with 2 decimals, year-to-year change at most 3 points. `gate_status` is `fail` exactly when a gated criterion is below 4.0, and blank for criteria without a gate. A company-year is qualified only if no gate fails.
- **Direction**: `Cost / Price Competitiveness` is the only cost criterion, so a higher raw value is worse. A positive event impact lowers it.
- **Events**: harmful events have a negative impact, beneficial events a positive one, and each event type affects only certain criteria. The impact flows into that year's raw value.
- **AHP**: 36 upper-triangle Saaty judgments per matrix. Experts differ in how noisy their judgments are, so some matrices reach the CR limit, and any matrix with CR > 0.10 is redrawn. `ahp_weight`, `lambda_max`, `CI` and `CR` are computed from the principal eigenvector of that matrix.
- **Averaged AHP weights**: `AHP_Weights_Avg` has one row per scenario, entity type and criterion. `avg_ahp_weight` is the plain average of that criterion's `ahp_weight` across the experts, and `expert_count` is how many experts it covers (always 5). The solvers don't read this sheet: `run_group_pipeline` combines the experts' judgment matrices first, so its weights differ slightly. The web app's Criteria Weights page and the Expert Averages tab of the desktop weight dialog show each expert's weight next to the average, for reference only.
- **Fuzzy AHP**: 1 is (1, 1, 1), 9 is (9, 9, 9), and 2-8 are (k - `tfn_delta`, k, k + `tfn_delta`) limited to 1-9, with reciprocals (1/u, 1/m, 1/l). `l`, `m`, `u` are live formulas that read `tfn_delta` from the `Config` sheet.
- **DEMATEL**: one full 9x9 matrix per expert and scenario, integers 0-4 with a zero diagonal, never symmetric. The typical influence levels are modelling assumptions, not expert findings.
- **Fuzzy TOPSIS**: 3 experts per scenario and entity type rate each qualified company. Companies that fail a gate are not rated that year.

The web app and desktop GUI generate their decision matrices through `DatasetGenerator`, which uses the same raw value model.


## Evaluation Criteria

### Supplier Criteria (9 factors)
1. Quality Performance
2. Delivery Performance
3. Cost Competitiveness *(cost criterion)*
4. Financial Stability
5. Technical Capability
6. Compliance & Sustainability
7. Systems Integration
8. Flexibility
9. Experience & Track Record

### Buyer Criteria (9 factors)
1. Financial Stability & Creditworthiness
2. Payment Performance
3. Order Volume & Growth Potential
4. Demand Stability & Predictability
5. Responsiveness & Collaboration
6. Compliance & Regulatory Standards
7. Technical Sophistication & Systems Integration
8. Market Reputation & Brand Impact
9. Long-Term Strategic Value

## MCDM Methods

### Pipeline order
AHP (eigenvector weights + consistency check) → Fuzzy AHP (uncertainty-adjusted weights) → TOPSIS and VIKOR (rank alternatives using the final weights). AHP and Fuzzy AHP only weight criteria; they do not rank alternatives. See `scripts/run_mcdm_pipeline.py` for a run on the generated dataset.

### AHP (Analytical Hierarchy Process)
- **Weights**: Saaty's principal eigenvector, A·w = λmax·w, normalized to sum to 1
- **Consistency**: CI = (λmax − n)/(n − 1), CR = CI/RI with Saaty's RI table (up to 15 criteria); CR > 0.10 is flagged
- **Input rules**: Missing, duplicate and non-reciprocal judgments and values outside 1/9 to 9 are rejected. Rounded reciprocals such as 0.3333 (within 1%) and non-integer combined judgments are accepted.

### Fuzzy AHP
- **Input**: The same pairwise matrix, fuzzified: 1 becomes (1, 1, 1), 2–8 become (k − `tfn_delta`, k, k + `tfn_delta`) limited to 1–9 with `tfn_delta` 1 by default (set it on the Criteria Weights page, in the desktop weight dialog, through the API, or on the workbook's `Config` sheet), 9 becomes (9, 9, 9), and reciprocals are (1/u, 1/m, 1/l). A single non-integer judgment is interpolated between these values.
- **Several experts**: `run_group_pipeline` runs AHP on the geometric mean of their judgments and Fuzzy AHP on the geometric mean of their TFNs.
- **Weights**: Buckley's fuzzy geometric mean, defuzzified by centroid and normalized to sum to 1
- **Output**: Criteria ranked by final weight, reported next to the crisp AHP weights so the shift is visible. The total shift is split into a method shift (eigenvector to the plain geometric mean of the same judgments) and a fuzzy shift (geometric mean to final weight), and only the fuzzy shift is the effect of the judgment uncertainty.

### TOPSIS (Technique for Order Preference by Similarity to Ideal Solution)
- **Normalization**: Vector normalization (Euclidean)
- **Method**: Distance to ideal and anti-ideal solutions
- **Scoring**: C_i = D- / (D+ + D-)

### VIKOR (VlseKriterijumska Optimizacija I Kompromisno Resenje)
- **Normalization**: Min-max per criterion
- **Method**: Group utility (S) and individual regret (R)
- **Parameter**: v ∈ [0, 1] (0=regret-averse, 1=utility-focused)
- **Scoring**: Inverted Q-index for consistency with AHP/TOPSIS

## Output Formats

### Excel Reports
- **Sheet per method**: Rank, Company_ID, Score (sorted by rank)
- **Summary sheet**: Top 5 across all method-scheme combinations
- **Formatting**: Colored headers, highlighted top 10 rows

### Visualizations (PNG)
- **Bar charts**: Top 10 per method-scheme (method-specific colors)
- **Scatter plots**: Cross-scheme comparison per method

## File Storage

All data stored as **JSON** (companies, weight schemes) or **CSV** (datasets):

```
# Company record
{
  "company_name": "Acme Corp",
  "entity_type": "supplier",
  "scores": {
    "Quality Performance": 8,
    "Delivery Performance": 7,
    ...
  }
}

# Weight scheme
{
  "scheme_name": "Balanced",
  "entity_type": "supplier",
  "weights": {
    "Quality Performance": 10,
    "Delivery Performance": 10,
    ...
  }
}
```

## Integration Test

Verify complete system functionality:

```bash
python -m tests.integration_test
```

Expected output:
- ✓ 50 synthetic suppliers generated
- ✓ Weight scheme created and normalized
- ✓ All 3 MCDM methods executed
- ✓ Excel report generated (11+ KB)
- ✓ 6 visualization charts produced

## Configuration

Edit `app/config.py` to customize:
- `BASE_DIR` — Application root directory
- `SCORE_MIN` / `SCORE_MAX` — Evaluation score range
- `DEFAULT_VIKOR_V` — Default VIKOR v parameter

## Known Limitations

- Max 10,000 entities per analysis
- Criterion names fixed (cannot be customized)
- Single criterion type per entity (all benefit/cost pre-defined)
- Local file storage only (no database)

## Future Enhancements

- Multi-language support
- Database backend (PostgreSQL)
- REST API for external integrations
- Advanced sensitivity analysis
- Collaborative decision-making features

## License

Proprietary — Based on Thesis Project

---

**Version**: 1.0.0  
**Last Updated**: May 2026
