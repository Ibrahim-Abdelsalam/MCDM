# Multi-Criteria Decision Support System (MCDM DSS)

A comprehensive multi-criteria decision-support platform for **Supplier and Buyer Selection** featuring 6 MCDM methods:
- **AHP** (Analytic Hierarchy Process)
- **Fuzzy AHP** (Triangular Fuzzy Numbers with Extent Analysis)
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

1. **Setup Page**:
   - Dynamic criteria configuration (add/remove criteria, toggle Benefit vs. Cost).
   - Dynamic supplier/alternative roster.
   - Interactive spreadsheet-like matrix data editor with inline cell updates.
   - CSV data import and export.
   - **One-click Demo Data Loader** for examiner live demos (loads 5 real-world suppliers across 9 criteria).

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
│   ├── dataset_generator.py  # Synthetic data generation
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

### Synthetic Platform Dataset Generator (16-Sheet Schema)

Generate the synthetic platform workbook in the layout of `syn_data_corrected_1.xlsx`:

```bash
# Default run: seed 42, 100 suppliers, 25 buyers, 2018-2023, 70 experts
python generate_platform_dataset.py --suppliers 100 --buyers 25 --start-year 2018 --end-year 2023 --output-excel datasets/syn_data_platform.xlsx

# Optionally export individual CSV files:
python generate_platform_dataset.py --output-csv-dir datasets/csv_export/
```

Sheets, in order: `Metadata`, `Suppliers`, `Buyers`, `Supplier_Ratings`, `Buyer_Ratings`, `Events_Log`, `Direct_Weights`, `AHP_Pairwise`, `AHP_Weights`, `Relationships`, `Supplier_Business_Vars`, `Buyer_Business_Vars`, `Experts`, `Weights_Comparison`, `Validation`, `Change_Log`.

Rules the generator enforces:
- **Entities**: firmographics plus latent factors; `years_in_operation = start_year - creation_year`; Egypt is in Africa; buyers are always Active; `deactivation_year` is blank for active entities.
- **Ratings** (9 rows per entity-year, none after deactivation): `normalized_rating = (raw-1)/9` for benefit and `(10-raw)/9` for the cost criterion (Cost / Price Competitiveness); `gate_status` is `fail` exactly when raw < 4.0 (blank for non-gated criteria); `is_qualified` is False when any gate fails; year-over-year change at most 3 points.
- **Events**: the event type is drawn first, then the affected criterion from an event-type map; harmful events have `impact_magnitude <= 0`, beneficial `>= 0`; `raw_value_shift` (inverted for cost) flows into the ratings; `impact_magnitude_original = impact_magnitude`.
- **AHP**: full 9x9 Saaty matrices (1-9 and reciprocals rounded to 4 decimals, diagonal 1). Each matrix is aimed at a target CR band (80% highly consistent, 15% acceptable, 5% moderately inconsistent; noise scaled by the expert's `judgment_noise`); any matrix with CR > 0.10 is repaired one Saaty step at a time on its most inconsistent comparison. `ahp_weight`, `lambda_max`, `CI` and `CR` are the principal-eigenvector metrics of exactly the stored matrix (seed 42: mean CR 0.0219, max 0.0984, 18 of 420 matrices repaired).
- **Relationships**: about a third start in the first year, the rest spread over later years; Terminated exactly when `end_date` is present (at least 120 days after start, within the horizon); inactive suppliers' relationships are Terminated; no Active relationship with a counterparty disqualified in the final year; Excellent relationships have at most 2 disputes; delivery performance follows actual/agreed lead time.
- **Validation** re-checks all of the above on the generated data (37 checks, PASS/FAIL with detail); **Change_Log** maps each rule to the audit item it fixes; **Metadata** lists every sheet with its row count.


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
- **Consistency**: CI = (λmax − n)/(n − 1), CR = CI/RI with Saaty's RI table; CR > 0.10 is flagged

### Fuzzy AHP
- **Input**: The same pairwise matrix, fuzzified: judgment k becomes (k−1, k, k+1) limited to 1–9, equal judgments become (½, 1, 2), and reciprocals are (1/u, 1/m, 1/l)
- **Weights**: Buckley's fuzzy geometric mean, defuzzified by centroid and normalized to sum to 1
- **Output**: Criteria ranked by final weight, reported next to the crisp AHP weights so the shift is visible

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
