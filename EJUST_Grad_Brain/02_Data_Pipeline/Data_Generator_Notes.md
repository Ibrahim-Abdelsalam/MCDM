# Data Generator Notes

Source PDF: [[data_generator_cleanup_plan]] (also archived at `02_Data_Pipeline/data_generator_cleanup_plan.pdf`).

## Cleanup Decisions Applied Locally
- **Tier 1 (removed):** `Supplier_Business_Vars`, `Buyer_Business_Vars`, `Relationships` — ML-era sheets and their constants/streams (`business`, `relationships`).
- **Tier 2:** Most unused columns removed; **`country` and `organization_type` were restored** in latest commit (kept as metadata). `strategic_segment`, `risk_segment`, `creation_year`, `years_of_experience` remain removed.
- **Tier 3 (kept):** `Events_Log` + shock logic; `active_status`/`deactivation_year` with 3% supplier attrition; `company_size` + `SIZE_ADJUSTMENTS`.

## Risks to Watch
1. Removing/adding entity columns shifts `STREAMS["entities"]` draws → seed-42 test in `tests/test_api.py` (Consumer Goods buyer count).
2. `backend/routers/solve.py` & `backend/schemas.py` read `country` and `company_size` — keep in sync.
3. `COLUMN_WIDTHS` is indexed by Excel column letters — re-index when columns change.
4. `scripts/validate_data.py` coupling to removed sheets — already updated; keep aligned.
5. Frozen fixtures in `tests/` must never be regenerated or mutated.
6. Keep `tfn_delta` at `Config!$B$2`; new matching settings go below row 3.

## Current Sheet Order (17)
`Criteria`, `Suppliers`, `Buyers`, `Supplier_Ratings`, `Buyer_Ratings`, `Qualification`, `Events_Log`, `Experts`, `AHP_Pairwise`, `AHP_Pairwise_Fuzzy`, `AHP_Weights`, `AHP_Weights_Avg`, `AHP_Consistency`, `Config`, `DEMATEL_Direct`, `Fuzzy_TOPSIS_Scale`, `Fuzzy_TOPSIS_Ratings`.

## Current Streams (7)
`entities=1, events=2, raw=3, ahp=5, dematel=6, ratings=7, matrix=10`. Planned addition: `matching=11`.
