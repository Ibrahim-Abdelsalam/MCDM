# Matching Model Test Report (`matching-test-suite`)

Generated on **2027-01-02** from branch `matching-test-suite` (branched from `MCDM-MATCH` at `7cfb8c5`). **No model or application code was modified** — only new test files, the `slow` pytest marker registration in `tests/conftest.py`, and this report were added. Nothing was pushed or merged.

---

## 1. Environment, Gurobi Version & License

| Item | Value |
| :--- | :--- |
| Operating System | `macOS-27.3.1-arm64-arm-64bit-Mach-O` |
| CPU / Architecture | `Apple M3` (`8` cores, `arm64`) |
| RAM | `8.0 GB` |
| Python | `3.13.9` (`/opt/anaconda3/bin/python`) |
| Gurobi (`gurobipy`) | `13.0.0` |
| License Type | **Full Academic License** (`licensed_full=True`, verified > 2,000 variables/constraints; Academic License `2896714` at `/Users/ibrahim/gurobi.lic`) |
| Real History Isolation | `app/data/matching_runs` verified absent before and after all tests |

---

## 2. Test Counts: Baseline vs. New Suite

| Suite Run | Passed | Failed | XFailed | Skipped / Deselected | Duration |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Baseline (`MCDM-MATCH` @ `7cfb8c5`)** | `653` | `0` | `5` | `0` | `29.94s` |
| **Fast Suite (`pytest tests/ -m "not slow" -q`)** | `686` | `3` | `5` | `2` deselected (`slow`) | `37.24s` |
| **Slow Suite (`pytest -m slow tests/test_matching_scale_sensitivity.py -v -s`)** | `2` | `0` | `0` | `0` | `14.81s` |
| **Combined Total (Fast + Slow)** | **`688`** | **`3`** | **`5`** | `0` | `52.05s` |

*Net new tests added:* **38** (`25` mathematical + `11` functional + `2` slow scale/sensitivity): **35 passed, 3 failed** (all 3 failures expose real edge-case bugs/defects preserved intentionally — see Section 6).

### Commands to Run Each Group

```bash
# Part A — Mathematical verification (25 tests)
/opt/anaconda3/bin/pytest tests/test_matching_math.py -v

# Part B — Functional tests: scores, inputs, API, history, failures, E2E (11 tests)
/opt/anaconda3/bin/pytest tests/test_matching_functional.py -v

# Part C — Slow scale & sensitivity benchmarks (2 tests)
/opt/anaconda3/bin/pytest -m slow tests/test_matching_scale_sensitivity.py -v -s

# Normal fast suite (excludes Part C)
/opt/anaconda3/bin/pytest tests/ -m "not slow" -q
```

---

## 3. Code vs. Documentation Discrepancies Found

Where brain notes / PDFs and live code disagree, **live code was treated as truth**:

1. **`Model.pdf` vs. `app/core/gurobi_matching/solver.py`:** `Model.pdf` states that exact ties are broken deterministically without specifying the rule. Live `solver.py` implements **Tie A** (`(-u, -v, partner_id)` for buyers; `(-v, -u, partner_id)` for suppliers) and **Tie B** (`keep_Z >= best_z - Z_TOL` with `Z_TOL = 1e-7`, maximize total `u`, then lexicographic pair-list ID order, reporting up to `MAX_TIED = 50` tied optimal matchings).
2. **`Matching_Model_Notes.md` vs. live `MCDM-MATCH` code:** Notes still describe an older `133ed2b` HiGHS-based setup (`q_b = 4, q_s = 2`, 3-year `0.2/0.3/0.5`, `app/data/matching_history.jsonl`, `Terminated_Pairs` sheet 18). Live `MCDM-MATCH` actually uses:
   - **Gurobi** via `app/core/gurobi_runtime.py` (`app/core/gurobi_matching/`),
   - **Single-year `TOPSIS` (`n_years=1`) with `crisp_ahp`** (`inputs.py:66-67`),
   - **Default `q_b = 2, q_s = 2`** (`backend/routers/gurobi_matching.py:24-25`),
   - **5% generated terminated pairs on `STREAM = 11`** (`inputs.py:13-14`, computed in memory, not persisted as sheet 18),
   - **Per-run JSON files** in `app/data/matching_runs/`.
3. **Two different defaults inside the codebase:** `/api/gurobi-matching/solve` defaults to single-year `TOPSIS` + `crisp_ahp`, whereas `app/core/matching/scores.py` and `/api/matching/scores` default to 3-year `(0.2, 0.3, 0.5)` + `fuzzy_ahp` across all 3 methods (`TOPSIS`, `VIKOR`, `FUZZY_TOPSIS`).

---

## 4. Constraint, Objective & Tie-Rule Coverage Matrix

| Model Element | Definition | Covering Test(s) | Status |
| :--- | :--- | :--- | :---: |
| **Objective `Z`** | `max Σ w_bs x_bs`, `w = ωu + (1−ω)v` | `test_a1_pdf_table3_and_rejected_matching`, `test_a3_brute_force_oracle_300_markets`, `test_a5_gale_shapley_bounds_and_extremes`, `test_a6_structural_properties` | PASS |
| **C1 (Buyer quota)** | `Σ_s x_bs ≤ q_b` | `test_a1_pdf_table3_and_rejected_matching`, `test_a2_each_constraint_individually`, `test_a3_brute_force_oracle_300_markets`, `test_a4_checker_matches_independent_checker` | PASS |
| **C2 (Supplier quota)** | `Σ_b x_bs ≤ q_s` | `test_a1_pdf_table3_and_rejected_matching`, `test_a2_each_constraint_individually`, `test_a3_brute_force_oracle_300_markets`, `test_a4_checker_matches_independent_checker` | PASS |
| **C3 (Buyer fullness)** | `h_b(s) ≥ q_b y_bs` | `test_a1_pdf_table3_and_rejected_matching` (all 5 Table 3 rows), `test_a2_each_constraint_individually`, `test_a3_brute_force_oracle_300_markets` | PASS |
| **C4 (Supplier fullness)** | `h_s(b) ≥ q_s z_bs` | `test_a1_pdf_table3_and_rejected_matching` (all 5 Table 3 rows), `test_a2_each_constraint_individually`, `test_a3_brute_force_oracle_300_markets` | PASS |
| **C5 (No blocking pair)** | `x_bs + y_bs + z_bs ≥ 1` | `test_a1_pdf_table3_and_rejected_matching`, `test_a2_each_constraint_individually`, `test_a3_brute_force_oracle_300_markets`, `test_a5_gale_shapley_bounds_and_extremes` | PASS |
| **C6 (Integrality)** | `x, y, z ∈ {0, 1}`, `3|A|` vars | `test_a2_each_constraint_individually`, `test_c1_scale_benchmarks` | PASS |
| **Tie A (Partner rank)** | Own score → partner's score → ID | `test_a7_tie_a_secondary_partner_score_and_id`, `test_a3_brute_force_oracle_300_markets`, `test_a6_structural_properties` | PASS |
| **Tie B (Equal `Z`)** | Keep `Z`, max total `u`, then ID order | `test_a7_tie_b_and_combined_ties`, `test_a3_brute_force_oracle_300_markets` (incl. 40 symmetric tie markets) | PASS *(exact ties)* |
| **Sub-tolerance `Z`** | Distinct `Z` differing by `5e-8 < Z_TOL` | `test_a7_sub_tolerance_score_difference` | **FAIL (Bug #1)** |
| **Invalid inputs** | `ω`, `q`, `u/v`, mismatched keys, `NaN` | `test_a8_*`, `test_b3_api_nan_omega_returns_422` | **2 FAIL (Bugs #2–#3)** |

*Additional Part A highlights:*
- **Table 3 (`Model.pdf`)**: all 5 rows (`(B1,S1), (B1,S2), (B1,S3), (B2,S1), (B2,S2)`) match exactly (`Z = 1.55`); rejected matching `{(B1,S1),(B1,S3)}` produces exact blocking pairs `{(B1,S2),(B2,S2)}` and is infeasible in Gurobi.
- **300-market brute-force oracle**: **300 / 300** markets (260 random + 40 structured symmetric multi-optimal markets across `ω ∈ {0, 0.3, 0.5, 0.7, 1}`) matched on `Z`, chosen matching, and complete tied optimal set.
- **Gale–Shapley bounds**: across 60 random markets, both buyer-proposing and supplier-proposing DA matchings are stable, `Z_IP ≥ Z_DA` always holds, `ω = 1.0` matches buyer-DA total `u`, and `ω = 0.0` matches supplier-DA total `v`.
- **Structural properties**: Rural Hospitals invariant (identical partner counts across all stable matchings), input-order invariance, buyer–supplier swap symmetry, monotonicity in `ω`, and constant-pairs linear `Z` on unique-stable markets all passed.
- **Part B end-to-end**: `Automotive` 2018–2023 (6/6 solved) and multi-industry `100×25` across all 7 industries × 6 years (**42/42 solved, 0 violations** against independent stability checker).

---

## 5. Part C: Scale & Sensitivity Results

> **Assumption note:** Default capacity `q_b = q_s = 2` and the `5%` generated terminated pairs (`STREAM = 11`) are **modeling assumptions**, not real industrial contract data. Sensitivity tables are observational reports, not pass/fail assertions.

### C1. Scale Benchmarks (Full Academic Gurobi `13.0.0`, `q=2`, `5%` excluded, `ω=0.5`)

| Market (`B × S`) | Acceptable Pairs (`|A|`) | Binary Vars (`3|A|`) | Constraints | Gurobi Time (s) | Wall Time (s) | Nodes | Simplex Iters | MIP Gap | Objective `Z` | Matched Pairs |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `20 × 40` | `760` | `2,280` | `2,340` | `0.0733` | `0.0951` | `0` | `0` | `0.0` | `31.539474` | `40` |
| `40 × 80` | `3,040` | `9,120` | `9,240` | `1.4722` | `1.5883` | `1` | `4,365` | `0.0` | `61.271396` | `80` |
| `60 × 120` | `6,840` | `20,520` | `20,700` | `11.7881` | `12.1427` | `1` | `13,685` | `0.0` | `92.572192` | `120` |

Every market solved to **proven optimality (`MIP gap = 0.0`)** and passed the independent stability checker with 0 violations. Note that `20×40` (`2,280` vars) already exceeds Gurobi's free 2,000-variable trial cap, so the full/academic license is required for all three benchmark sizes.

### C2. Sensitivity Analysis (Default `Automotive 2023`, 5 Buyers × 15 Suppliers, `seed=42`, `n_years=1`, `crisp_ahp`)

*Baseline:* `TOPSIS`, `ω = 0.5`, `q_b = q_s = 2`, `terminated_rate = 0.05` → `Z = 6.336194`, `10` matched pairs, `avg_buyer_rank = 2.4`, `avg_supplier_rank = 2.5`, `0` unmatched buyers, `9` unmatched suppliers.

#### Sweep 1: Balance Weight `ω` (`0.0` to `1.0`)

| `ω` | `Z` | Total `u` | Total `v` | Matched | Avg Buyer Rank | Avg Supplier Rank | Unmatched B / S | % Same as Baseline |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `0.0` | `5.462227` | `7.21016` | `5.462227` | `10` | `2.4` | `2.5` | `0 / 9` | `100.0%` |
| `0.1` | `5.63702` | `7.21016` | `5.462227` | `10` | `2.4` | `2.5` | `0 / 9` | `100.0%` |
| `0.2` | `5.811814` | `7.21016` | `5.462227` | `10` | `2.4` | `2.5` | `0 / 9` | `100.0%` |
| `0.3` | `5.986607` | `7.21016` | `5.462227` | `10` | `2.4` | `2.5` | `0 / 9` | `100.0%` |
| `0.4` | `6.1614` | `7.21016` | `5.462227` | `10` | `2.4` | `2.5` | `0 / 9` | `100.0%` |
| `0.5` | `6.336194` | `7.21016` | `5.462227` | `10` | `2.4` | `2.5` | `0 / 9` | `100.0%` |
| `0.6` | `6.510987` | `7.21016` | `5.462227` | `10` | `2.4` | `2.5` | `0 / 9` | `100.0%` |
| `0.7` | `6.68578` | `7.21016` | `5.462227` | `10` | `2.4` | `2.5` | `0 / 9` | `100.0%` |
| `0.8` | `6.860573` | `7.21016` | `5.462227` | `10` | `2.4` | `2.5` | `0 / 9` | `100.0%` |
| `0.9` | `7.035367` | `7.21016` | `5.462227` | `10` | `2.4` | `2.5` | `0 / 9` | `100.0%` |
| `1.0` | `7.21016` | `7.21016` | `5.462227` | `10` | `2.4` | `2.5` | `0 / 9` | `100.0%` |

*Insight:* On the default `Automotive 2023` TOPSIS market, the stable matching is **unique** (`other_optimal_count = 0`), so `ω` scales `Z` linearly without altering a single pair (confirming P8 from `Matching_Model_Methodological_Review_2026-12-31.md`).

#### Sweep 2: Capacities (`q_b = q_s ∈ {1, 2, 3, 4, 5}`)

| `q_b = q_s` | `Z` | Matched | Avg Buyer Rank | Avg Supplier Rank | Unmatched B / S | % Same as Baseline |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `1` | `3.162924` | `5` | `1.8` | `2.6` | `0 / 10` | `50.0%` |
| `2` | `6.336194` | `10` | `2.4` | `2.5` | `0 / 9` | `100.0%` |
| `3` | `9.290869` | `15` | `2.733` | `2.533` | `0 / 8` | `90.0%` |
| `4` | `12.109077` | `20` | `2.9` | `2.75` | `0 / 8` | `90.0%` |
| `5` | `14.988581` | `25` | `3.0` | `2.88` | `0 / 8` | `100.0%` |

#### Sweep 3: Terminated Pair Share (`0%, 5%, 10%, 20%`)

| Terminated Rate | Acceptable Pairs | `Z` | Matched | Avg Buyer Rank | Avg Supplier Rank | Unmatched B / S | % Same as Baseline |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `0%` | `75` | `6.336194` | `10` | `2.6` | `2.5` | `0 / 9` | `100.0%` |
| `5%` | `71` | `6.336194` | `10` | `2.4` | `2.5` | `0 / 9` | `100.0%` |
| `10%` | `67` | `6.410494` | `10` | `2.3` | `2.2` | `0 / 9` | `80.0%` |
| `20%` | `60` | `5.962233` | `10` | `2.3` | `2.3` | `0 / 8` | `60.0%` |

*Notable observation:* At `10%` terminated, `Z` increases slightly (`6.336194 → 6.410494`) because removing a blocking-pair threat expands the feasible stable set to a higher-`Z` matching.

#### Sweep 4: MCDM Ranking Method (`TOPSIS` vs. `VIKOR` vs. `FUZZY_TOPSIS`)

| Method | `Z` | Total `u` | Total `v` | Matched | Avg Buyer Rank | Avg Supplier Rank | Unmatched B / S | % Same as Baseline |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `TOPSIS` | `6.336194` | `7.21016` | `5.462227` | `10` | `2.4` | `2.5` | `0 / 9` | `100.0%` |
| `VIKOR` | `6.712969` | `9.042085` | `4.383853` | `10` | `2.5` | `2.6` | `0 / 9` | **`40.0%`** |
| `FUZZY_TOPSIS` | `6.039194` | `7.764298` | `4.314091` | `10` | `1.5` | `3.3` | `0 / 9` | **`30.0%`** |

*Major finding:* Only **40%** (`VIKOR`) and **30%** (`FUZZY_TOPSIS`) of matched pairs match the `TOPSIS` baseline. This strongly reinforces the thesis's multi-method triangulation contribution (and highlights that Fuzzy TOPSIS uses linguistic workbook ratings while TOPSIS/VIKOR use raw workbook ratings — P7).

---

## 6. Bugs & Edge Defects Found (No Code Changed)

All 3 failing tests are preserved in `tests/` so fixes can be verified directly once approved:

### Bug #1 (Medium — Mathematical Tie Precision): `Z_TOL = 1e-7` lets Tie B override a strictly higher `Z`
- **Where:** `app/core/gurobi_matching/solver.py:9, 145`
- **Test:** `tests/test_matching_math.py::test_a7_sub_tolerance_score_difference`
- **Minimal reproducer:**
  ```python
  Market(
      ["B1", "B2"], ["S1", "S2"], {"B1": 1, "B2": 1}, {"S1": 1, "S2": 1},
      {("B1", "S1"): 0.6, ("B2", "S2"): 0.6, ("B1", "S2"): 0.4, ("B2", "S1"): 0.4},
      {("B1", "S1"): 0.4, ("B2", "S2"): 0.4, ("B1", "S2"): 0.6 + 5e-8, ("B2", "S1"): 0.6 + 5e-8},
      omega=0.5,
  )
  ```
- **Expected:** `[("B1", "S2"), ("B2", "S1")]` with `Z = 1.00000005` (`u = 0.8`).
- **Observed:** `[("B1", "S1"), ("B2", "S2")]` with `Z = 1.0` (`u = 1.2`) because `keep_Z` relaxes the lower bound by `Z_TOL = 1e-7`, letting Step 2 maximize `u` at the expense of `5e-8` in `Z`.
- **Suggested fix (not applied):** Tighten `Z_TOL` to match Gurobi's `1e-9` tolerance (e.g. `1e-9` or `1e-8`) or document `1e-7` explicitly as the numerical indifference threshold.

### Bug #2 (Low — Error Message): `Market` rejects `q_b = NaN` with Python's raw `int()` error
- **Where:** `app/core/gurobi_matching/solver.py:38`
- **Test:** `tests/test_matching_math.py::test_a8_invalid_capacity_rejected[nan]`
- **Minimal reproducer:** `Market(["B1"], ["S1"], {"B1": float("nan")}, {"S1": 1}, {("B1", "S1"): 0.5}, {("B1", "S1"): 0.5})`
- **Expected:** `ValueError("q_b must be a whole number of at least 1; check ['B1'].")`
- **Observed:** `ValueError("cannot convert float NaN to integer")` (raised inside `int(places[m])` before the friendly message).
- **Suggested fix (not applied):** Check `math.isfinite(places[m])` before calling `int(places[m])`.

### Bug #3 (Medium — API 500 Crash): `POST /api/gurobi-matching/solve` crashes on JSON `NaN`
- **Where:** `backend/routers/gurobi_matching.py` / FastAPI default `RequestValidationError` handler
- **Test:** `tests/test_matching_functional.py::test_b3_api_nan_omega_returns_422`
- **Minimal reproducer:** `POST /api/gurobi-matching/solve` with raw JSON body `{"omega": NaN}`
- **Expected:** HTTP `422 Unprocessable Entity` JSON validation error.
- **Observed:** Unhandled HTTP `500 ValueError: Out of range float values are not JSON compliant: nan` when FastAPI's validation handler attempts to echo `input: nan` back into JSON.
- **Suggested fix (not applied):** Add a custom `RequestValidationError` handler in `backend/main.py` that sanitizes non-finite floats before serializing the `422` response.

---

## 7. What These Tests Do Not Prove

- These tests **prove** that the `0–1` IP formulation (C1–C6, Tie A, Tie B), Gurobi integration, `scores.py` calculations, input filtering, API routes, and history persistence behave correctly on synthetic and hand-constructed test markets.
- These tests **do not prove** that:
  1. Synthetic ratings, AHP weights, or Fuzzy TOPSIS ratings accurately reflect real industrial companies.
  2. Uniform capacities (`q_b = q_s = 2`) or the `5%` randomly generated terminated pairs correspond to real contract volumes, budgets, or business exclusions.
  3. Relative MCDM scores (`TOPSIS`, `VIKOR`, `FUZZY_TOPSIS`) are interpersonally comparable cardinal utilities justifying `w = ωu + (1−ω)v` (as raised in `Matching_Model_Methodological_Review_2026-12-31.md`).
  4. The market results are externally validated against historical real-world buyer–supplier contracts at `T+1`.

---

## 8. Defense Readiness Summary (January 24)

- **Is the model mathematically correct?** **Yes.** C1–C6, Tie A, exact Tie B, `Model.pdf` Table 3, all 300 brute-force oracle markets (including 40 symmetric tie lattices), Gale–Shapley bounds, Rural Hospitals, swap symmetry, and `60×120` Gurobi scale runs (`11.79s`, `gap = 0.0`) all pass cleanly.
- **Does the software work?** **Yes**, with 3 minor/medium edge defects documented above (`test_a7_sub_tolerance_score_difference`, `q_b = NaN` error wording, and `{"omega": NaN}` FastAPI `500` handler).
- **Must address before January 24 defense:**
  1. Decide whether to fix **Bugs #1–#3** (fast, ~15 lines total once approved) and document `Z_TOL` cleanly.
  2. Reconcile **live code defaults** (`n_years=1`, `crisp_ahp`, `q=2`, Gurobi) with `Matching_Model_Notes.md` and `Final_Draft.tex` (Chapter 3/6) so the written report matches what the demo runs.
  3. Present the **method sensitivity table (`TOPSIS` vs. `VIKOR` 40% vs. `FUZZY_TOPSIS` 30% overlap)** and **unique-stable `ω` finding** openly alongside the explicit assumption disclosure (`q=2` and `5%` terminated pairs are synthetic assumptions).
  4. Add explicit answers for the methodological limitations (P1–P8) in Chapter 6/7 so examiners see why this is a validated **proof-of-concept DSS** rather than overclaiming empirical contract calibration.
