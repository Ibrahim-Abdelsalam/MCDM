# UI Pages & Components

## Current
- Pages: `WeightsPage`, `RankingPage`, `CriteriaPage`, `ComparePage`, `DematelPage`, `GeneratorPage`, `MatchingPage`, `MatchingGraphPage`, `MatchingHistoryPage` (sidebar tabs `matching`, `graph`, `history`).
- Components: `PageHeader`, `Sidebar`, `Navbar`, `FuzzyTopsisExpertPairwiseCard`, `FuzzyTopsisStepsCard`, `MatrixManager`, `VikorCompareSection`, `ExpertAverageWeights`, `DataSourceBadge`, `MathSym`.
- Matching components (`components/matching/`): `MethodPanel`, `SatisfactionInput` (5-step satisfaction provenance flow + `u`/`v` heatmaps in Section 2), `MatchResults`, `MatchingGraph`, `CompanyPlaces`, `TerminatedPairsEditor`, `JudgmentEditor`, `SolverHistory`, `shared`.
- Matching state: `MatchingWorkspaceContext.tsx` shares scoring/solve/selected result between the Matching table and Graph pages.
- State: `context/MCDMContext.tsx` holds one active role at a time (supplier **or** buyer).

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
