# Attrition Research Notes

## Current State
- `app/core/data_generator.py` uses a **fixed 3% annual supplier attrition** (restored in commit `f5f6af1` (rewritten history; formerly `6897091`)). Buyers never deactivate.
- `active_status` / `deactivation_year` gate supplier rows in `Qualification` and truncate `Supplier_Ratings` after deactivation year.
- Repo keeps `Events_Log` + shock logic and `company_size` + `SIZE_ADJUSTMENTS`.

## Open Task
- [ ] Research literature-backed real-world supplier attrition rates (range by industry/size) and replace fixed 3% with a dynamic range.
- [ ] Cite evidence in thesis.
- [ ] Sync `tests/test_data_generator.py`, sensitivity analysis notes, and report Data Generation section.

## Constraints
- Changes to `data_generator.py` alter RNG draw order on the `entities` stream; check `tests/test_api.py` seed-42 assertion (1 qualified Consumer Goods buyer in 2023).
- Do not touch frozen Excel fixtures in `tests/`.

## Related Notes
- [[PROJECT_BRAIN_OBSIDIAN]]
- [[Data_Generator_Notes]]
- [[Agenda_And_Status]]
- [[Graduation_Folder_Catalog]]
