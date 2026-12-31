# Quirks & Code-Edits Checklist (13 Items)

Source PDF: [[quirks_checklist.pdf]] (`07_Plans_And_Quirks/quirks_checklist.pdf`).
Repo check performed 2026-12-30.

## A. Still Matters

- [ ] **1. Three supplier starting scores > 10.0** — `data_generator.py`: Automotive Quality = 10.5, Pharmaceutical Compliance & Quality = 11.0. Max allowed score 10.0 → stuck at 10.0 (~4.9% rows), creates ties. **Still present.** Fix (lower to ≤10.0) or document + ensure GS tie-breaking.
- [ ] **2. Excel formula fixed cell `Config!$B$2`** — tfn delta must stay in `Config!B2`, seed in B3. **Still present.** Put new matching settings below row 3.
- [ ] **3. Matching inputs missing** — add `STREAMS["matching"] = 11`, capacities (`q_b,q_s`), acceptable/blocked pairs, pair scores (`u_bs,v_bs`), `MatchingInstance`. **Still missing.**
- [ ] **4. Deleting columns shifts RNG for same seed** — `generate_entities()` draw order; check `tests/test_api.py` seed-42 assertion (1 qualified Consumer Goods buyer in 2023). **Test still present; keep in mind for any generator edit.**
- [ ] **5. Backend reads `country` & `company_size`** — `solve.py` + `schemas.py`; currently intentionally kept in generator. Keep in sync if removing.
- [ ] **6. Excel column width letters shift** — `COLUMN_WIDTHS` keyed A..I; 5 sheets missing widths for last 1–2 cols. Cosmetic.
- [ ] **7. Validator checks deleted sheets** — `scripts/validate_data.py` cost-direction check; cleanup plan says update to rely on Fuzzy TOPSIS Ratings + raw value. Verify current state.
- [ ] **8. UI handles one side at a time** — `MCDMContext.tsx`, `Sidebar.tsx`, `App.tsx`; add Matching page wired to `POST /api/matching/solve` + `GET /api/matching/status`.

## B. Only If Old ML Sheets Kept (skip — sheets already removed)

- [x] ~~9. Buyer revenue picks min/max of tier (`rng.choice`)~~ — N/A (sheet removed)
- [x] ~~10. Buyer revenue doesn't compound year over year~~ — N/A (sheet removed)
- [x] ~~11. Failed/Terminated merged into one status (`"Terminated"`)~~ — N/A (sheet removed)

## C. Cleanup Reminders

- [ ] **12. Update old sheet counts & labels across repo** — `backend/routers/generator.py`, `frontend/src/types/api.ts`, `GeneratorPage.tsx`, `tests/test_data_generator.py`, `README.md`. Mostly synced to 17 sheets; verify when touching generator.
- [ ] **13. Decide 4 matching rules before coding** (same as Matching_Model_Notes open decisions):
  - (a) pair-specific `(u_bs, v_bs)` formula vs. 1-D scores
  - (b) how to block bad pairs now that `Relationships` is gone
  - (c) default `q_b, q_s` per company size + same- vs. cross-industry scope
  - (d) store matching inputs in Excel (17→19 sheets) or memory only
