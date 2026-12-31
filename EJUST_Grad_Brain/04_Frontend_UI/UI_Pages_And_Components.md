# UI Pages & Components

## Current (updated 2026-12-31, pushed as `34bebe5` on `MCDM-MATCH`)
- Pages: `WeightsPage`, `RankingPage`, `CriteriaPage`, `ComparePage`, `DematelPage`, `GeneratorPage`, `MatchingPage` (labeled **Partner Rankings** in sidebar).
- Components: `PageHeader`, `Sidebar`, `Navbar`, `JudgeSelector`, `FuzzyTopsisExpertPairwiseCard`, `FuzzyTopsisStepsCard`, `MatrixManager`, `PairwiseMatrixInput`, `VikorCompareSection`, `DataSourceBadge`, `MathSym`. (`ExpertAverageWeights` removed — 1 expert per organization.)
- `WeightsPage`: both Crisp AHP and Fuzzy AHP panels include `MatrixOrganizationSelector` (`Judged by Buyer` / `Judged by Supplier` dropdown following the sidebar's Target Evaluation Pool, with explicit `"Weighting Supplier/Buyer criteria to evaluate Suppliers/Buyers"` subtitle) directly above the pairwise matrix, followed by that selected organization's output criteria weights table.
- Matching components (`components/matching/`): `shared` (solver/graph/history/agreement UI removed).
- Sidebar (`Sidebar.tsx`, `86d0a2e`): navigation grouped into **Data Setup**, **MCDM Analysis**, and **Two-Sided Matching** (Partner Rankings); **Quick Scenarios** demo buttons removed.
- State: `context/MCDMContext.tsx` holds one active role at a time (supplier **or** buyer); `switchRole` reloads the generated workbook scenario for that side (falling back to demo data).

## Planned Matching Page (from matching_implementation_plan)
- Add `"matching"` to `NavTab` in `Sidebar.tsx`, mount `MatchingPage` in `App.tsx`.
- Controls: algorithm selector (`IP STABLE` active; `GALE SHAPLEY BUYER` / `GALE SHAPLEY SUPPLIER` coming soon), year (2018–2023), industry scope, MCDM method (TOPSIS / Fuzzy TOPSIS / VIKOR), weight source (fuzzy AHP / crisp AHP), balance slider `ω ∈ [0,1]` default 0.5, capacity mode toggle (size-based quotas vs. custom `q_b,q_s` overrides), collapsible solver settings (time limit, MIP gap).
- Posts to `POST /api/matching/solve`; health via `GET /api/matching/status`.
- Results: KPI strip (objective Z, matched pairs, capacity utilization %, blocking pairs = 0, runtime, solver status badge), sortable/filterable matched-pair table (`u_bs, v_bs, w_bs`, ranks, unmatched tab, CSV export), bipartite/Sankey graph + utilization chart, error/diagnostics banner for `OptimizationSolverError`, gap, concise logs.
- Keep **Free** (interactive controls) vs. **Locked** (validation/fixed thesis benchmark params) clearly separated.

## Related Notes
- [[PROJECT_BRAIN_OBSIDIAN]]
- [[Local_Repo_Catalog]]
- [[System_Overview]]
- [[Matching_Model_Notes]]
