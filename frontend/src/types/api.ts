export type CriterionType = "benefit" | "cost";

export interface CriterionDef {
  name: string;
  type: CriterionType;
}

export interface AlternativeDef {
  id: string;
  scores: Record<string, number | number[] | string>;
}

export interface ConsistencyMetrics {
  lambda_max: number;
  ci: number;
  ri: number;
  cr: number;
  is_consistent: boolean;
  status_message: string;
}

export interface WeightsRequest {
  method: "AHP" | "FUZZY_AHP";
  criteria: string[];
  matrix?: number[][];
  fuzzy_matrix?: number[][][];
  tfn_delta?: number;
}

export interface WeightsResponse {
  method: string;
  criteria: string[];
  weights: Record<string, number>;
  crisp_weights?: Record<string, number>;
  crisp_ranks?: Record<string, number>;
  criteria_ranks?: Record<string, number>;
  geometric_mean_weights?: Record<string, number>;
  fuzzy_geometric_means?: Record<string, number[]>;
  fuzzy_matrix_used?: number[][][];
  fuzzy_weights?: Record<string, number[]>;
  consistency?: ConsistencyMetrics;
}

export interface ExpertWeightRow {
  criterion: string;
  expert_weights: Record<string, number>;
  avg_ahp_weight: number;
  expert_count: number;
}

// One company and year: the weights its own 5 experts give the other side
export interface ExpertWeightScenario {
  company_id: string;
  scenario_id: string;
  year: number;
  industry: string;
  experts: Array<{ expert_id: string; role: string }>;
  rows: ExpertWeightRow[];
}

export interface ExpertAveragesResponse {
  seed: number;
  entity_type: "supplier" | "buyer";
  scenarios: ExpertWeightScenario[];
}

export interface RankedAlternative {
  id: string;
  score: number;
  rank: number;
  raw_scores?: Record<string, any>;
  intermediates?: Record<string, any>;
}

// The settings that identify a generated workbook
export interface WorkbookSettings {
  seed: number;
  tfn_delta: number;
  n_suppliers: number;
  n_buyers: number;
  market_industry: string;
}

// The generated scenario an unchanged decision matrix was loaded from. Sent back with it, so that Fuzzy TOPSIS uses the
// ratings the workbook's experts gave
export interface GeneratedScenario extends WorkbookSettings {
  entity_type: EntityRole;
  year: number;
  // The company whose own experts judge; null for the experts of every company on the other side
  judge_company_id: string | null;
}

export interface SolveRequest {
  method: "TOPSIS" | "FUZZY_TOPSIS" | "VIKOR";
  criteria: CriterionDef[];
  weights: Record<string, number | number[]>;
  alternatives: AlternativeDef[];
  vikor_v?: number;
  scenario?: GeneratedScenario;
}

export interface SolveResponse {
  method: string;
  rankings: RankedAlternative[];
  intermediates: Record<string, any>;
}

export type DatasetScope = "pool_wide" | "per_industry";
export type DatasetWeightSource = "fuzzy_ahp" | "crisp_ahp";

export interface DatasetSolveRequest {
  method: "TOPSIS" | "FUZZY_TOPSIS" | "VIKOR";
  entity_type: "supplier" | "buyer";
  seed: number;
  tfn_delta: number;
  n_suppliers: number;
  n_buyers: number;
  market_industry?: string;
  year: number | null;
  industry: string | null;
  scope: DatasetScope;
  weight_source: DatasetWeightSource;
  vikor_v?: number;
}

export interface DatasetRankedRow {
  id: string;
  year: number;
  industry: string;
  context: string;
  country?: string | null;
  company_size?: string | null;
  score: number;
  rank: number;
  raw_scores?: Record<string, number> | null;
  intermediates?: Record<string, any> | null;
}

export interface SkippedContextInfo {
  year: number;
  industry: string;
  context: string;
  qualified_count: number;
  reason: string;
}

export interface DatasetSolveResponse {
  method: string;
  entity_type: "supplier" | "buyer";
  seed: number;
  year: number | null;
  industry: string | null;
  scope: string;
  weight_source: string;
  available_years: number[];
  available_industries: string[];
  criteria: CriterionDef[];
  weights_used: Record<string, number>;
  weights_by_context: Record<string, Record<string, number>>;
  rankings: DatasetRankedRow[];
  excluded_unqualified_count: number;
  excluded_unqualified_by_year: Record<number, number>;
  skipped_contexts: SkippedContextInfo[];
  total_qualified_rows: number;
  intermediates: Record<string, any>;
}

export interface VikorCompareWeightRow {
  criterion: string;
  w_ahp: number;
  w_fahp: number;
  diff: number;
}

export interface VikorComparisonRow {
  id: string;
  year?: number | null;
  industry?: string | null;
  context: string;
  country?: string | null;
  company_size?: string | null;
  score_ahp: number;
  rank_ahp: number;
  s_ahp: number;
  r_ahp: number;
  q_ahp: number;
  score_fahp: number;
  rank_fahp: number;
  s_fahp: number;
  r_fahp: number;
  q_fahp: number;
  rank_diff: number;
  score_diff: number;
  raw_scores?: Record<string, number> | null;
}

export interface VikorContextCompareMetric {
  context: string;
  m: number;
  spearman_rho: number;
  kendall_tau: number;
  same_top1: boolean;
  top1_ahp: string[];
  top1_fahp: string[];
  top3_overlap: number;
  top5_overlap: number;
  mean_abs_rank_diff: number;
  max_abs_rank_diff: number;
  rank_changes_count: number;
  compromise_ahp: Record<string, any>;
  compromise_fahp: Record<string, any>;
}

export interface VikorCompareSummary {
  mean_spearman_rho: number;
  mean_kendall_tau: number;
  same_top1_rate: number;
  mean_top3_overlap: number;
  mean_top5_overlap: number;
  rank_changes_count: number;
  total_rows: number;
  num_contexts: number;
}

export interface WorkspaceVikorCompareRequest {
  criteria: CriterionDef[];
  alternatives: AlternativeDef[];
  vikor_v?: number;
  weights_ahp?: Record<string, number>;
  weights_fahp?: Record<string, number | number[]>;
  pairwise_matrix?: number[][];
  fuzzy_matrix?: number[][][];
  tfn_delta?: number;
}

export interface WorkspaceVikorCompareResponse {
  vikor_v: number;
  weight_origin: string;
  criteria: CriterionDef[];
  ahp_rankings: RankedAlternative[];
  fahp_rankings: RankedAlternative[];
  ahp_intermediates: Record<string, any>;
  fahp_intermediates: Record<string, any>;
  weights_ahp: Record<string, number>;
  weights_fahp: Record<string, number>;
  weight_comparison: VikorCompareWeightRow[];
  comparison_rows: VikorComparisonRow[];
  context_metrics: VikorContextCompareMetric[];
  summary: VikorCompareSummary;
}

// TOPSIS under Crisp AHP and Fuzzy AHP weights, in the same shape as the VIKOR comparison
export interface TopsisComparisonRow {
  id: string;
  context: string;
  score_ahp: number;
  rank_ahp: number;
  d_plus_ahp: number;
  d_minus_ahp: number;
  score_fahp: number;
  rank_fahp: number;
  d_plus_fahp: number;
  d_minus_fahp: number;
  rank_diff: number;
  score_diff: number;
  raw_scores?: Record<string, number> | null;
}

export interface WorkspaceTopsisCompareResponse {
  weight_origin: string;
  criteria: CriterionDef[];
  ahp_rankings: RankedAlternative[];
  fahp_rankings: RankedAlternative[];
  ahp_intermediates?: Record<string, any>;
  fahp_intermediates?: Record<string, any>;
  weights_ahp: Record<string, number>;
  weights_fahp: Record<string, number>;
  weight_comparison: VikorCompareWeightRow[];
  comparison_rows: TopsisComparisonRow[];
  context_metrics: VikorContextCompareMetric[];
  summary: VikorCompareSummary;
}

export interface DatasetVikorCompareRequest {
  entity_type: "supplier" | "buyer";
  seed: number;
  tfn_delta: number;
  n_suppliers: number;
  n_buyers: number;
  market_industry?: string;
  year: number | null;
  industry: string | null;
  scope: DatasetScope;
  vikor_v?: number;
}

export interface DatasetVikorCompareResponse {
  entity_type: "supplier" | "buyer";
  seed: number;
  year: number | null;
  industry: string | null;
  scope: string;
  vikor_v: number;
  available_years: number[];
  available_industries: string[];
  criteria: CriterionDef[];
  ahp_rankings: DatasetRankedRow[];
  fahp_rankings: DatasetRankedRow[];
  weights_ahp_used: Record<string, number>;
  weights_fahp_used: Record<string, number>;
  weights_ahp_by_context: Record<string, Record<string, number>>;
  weights_fahp_by_context: Record<string, Record<string, number>>;
  weight_comparison: VikorCompareWeightRow[];
  comparison_rows: VikorComparisonRow[];
  context_metrics: VikorContextCompareMetric[];
  summary: VikorCompareSummary;
  excluded_unqualified_count: number;
  excluded_unqualified_by_year: Record<number, number>;
  skipped_contexts: SkippedContextInfo[];
  total_qualified_rows: number;
  ahp_intermediates: Record<string, any>;
  fahp_intermediates: Record<string, any>;
}

export interface InfluenceEdge {
  source: string;
  target: string;
  weight: number;
}

export interface DEMATELCriterionSummary {
  criterion: string;
  d: number;
  r: number;
  prominence: number;
  relation: number;
  causal_type: string;
  prominence_weight: number;
}

export interface DEMATELRequest {
  criteria: string[];
  direct_matrix: number[][];
  threshold?: number | null;
}

export interface DEMATELResponse {
  criteria: string[];
  scale_factor: number;
  normalized_matrix: number[][];
  total_relation_matrix: number[][];
  summary: DEMATELCriterionSummary[];
  prominence_weights: Record<string, number>;
  threshold: number;
  edges: InfluenceEdge[];
}

export interface CompareRequest {
  methods: Array<"TOPSIS" | "FUZZY_TOPSIS" | "VIKOR">;
  criteria: CriterionDef[];
  weights: Record<string, number | number[]>;
  alternatives: AlternativeDef[];
  vikor_v?: number;
  scenario?: GeneratedScenario;
}

export interface RankShiftMetric {
  mean_abs_shift: number;
  max_shift: number;
  rank_reversals: number;
}

export interface CompareResponse {
  alternatives: string[];
  method_results: Record<string, RankedAlternative[]>;
  comparison_table: Array<Record<string, any>>;
  spearman_correlations: Record<string, number>;
  kendall_correlations?: Record<string, number>;
  rank_shift_metrics?: Record<string, RankShiftMetric>;
}

export interface CompareWeightsRequest {
  criteria: CriterionDef[];
  alternatives: AlternativeDef[];
  weights_ahp: Record<string, number>;
  weights_fuzzy: Record<string, number>;
}

export interface WeightComparisonRow {
  id: string;
  score_ahp: number;
  rank_ahp: number;
  score_fuzzy: number;
  rank_fuzzy: number;
  rank_diff: number;
  score_diff?: number;
}

export interface WeightVectorItem {
  criterion: string;
  w_ahp: number;
  w_fuzzy: number;
  diff: number;
}

export interface CompareWeightsResponse {
  comparisons: WeightComparisonRow[];
  weights_comparison: WeightVectorItem[];
  spearman_rho: number;
  kendall_tau: number;
  same_top1: boolean;
  top3_overlap: number;
  top5_overlap: number;
}

export type EntityRole = "supplier" | "buyer";

export interface CriteriaResponse {
  entity_type: EntityRole;
  criteria: CriterionDef[];
}

export interface CompanyRecord {
  company_name: string;
  entity_type: EntityRole;
  scores: Record<string, number>;
}

export interface CompanyListResponse {
  entity_type: EntityRole;
  companies: CompanyRecord[];
  seed_used?: number | null;
}

export interface GenerateCompaniesRequest {
  entity_type: EntityRole;
  count: number;
  seed?: number;
  persist?: boolean;
}

export interface WorkbookOverview {
  seed: number;
  tfn_delta: number;
  total_sheets: number;
  total_rows: number;
  years: number[];
  supplier_count: number;
  buyer_count: number;
  size_limits: {
    min: number;
    max_suppliers: number;
    max_buyers: number;
    default_suppliers: number;
    default_buyers: number;
    default_industry: string;
  };
  // Industry of every company, or "All industries", and the values it can take
  market_industry: string;
  market_industries: string[];
  // Industries with both suppliers and buyers: the scenarios that can be loaded
  expert_industries: string[];
  expert_count: number;
  event_count: number;
  mean_expert_cr: number;
  max_expert_cr: number;
  qualified_suppliers_2023: number;
  total_active_suppliers_2023: number;
  qualified_buyers_2023: number;
  total_active_buyers_2023: number;
}

export interface SheetSummary {
  name: string;
  category: string;
  description: string;
  row_count: number;
  col_count: number;
  columns: string[];
}

export interface ColumnStat {
  type: "numeric" | "categorical" | "boolean";
  non_null: number;
  min?: number | null;
  max?: number | null;
  mean?: number | null;
  distinct?: number;
  true_count?: number;
  false_count?: number;
}

export interface SheetPreviewResponse {
  sheet_name: string;
  category: string;
  description: string;
  seed: number;
  tfn_delta: number;
  total_rows: number;
  filtered_rows: number;
  page: number;
  page_size: number;
  total_pages: number;
  columns: string[];
  column_stats: Record<string, ColumnStat>;
  filter_options: Record<string, any[]>;
  rows: Array<Record<string, any>>;
}

export interface WorkbookOverviewResponse {
  overview: WorkbookOverview;
  sheets: SheetSummary[];
  initial_preview: SheetPreviewResponse;
}

export interface LoadIntoPipelineRequest {
  seed: number;
  tfn_delta: number;
  n_suppliers?: number;
  n_buyers?: number;
  market_industry?: string;
  entity_type: EntityRole;
  year: number;
  industry?: string;
  count?: number;
  qualified_only: boolean;
  persist_companies?: boolean;
  judge_company_id?: string;
  judgment_edits?: JudgmentEdit[];
}

// One expert who judges a scenario, with their own crisp judgments as in AHP_Pairwise
export interface PanelExpert {
  expert_id: string;
  // The company the expert works for; the demo data has none
  company_id?: string;
  role: string;
  pairwise_matrix: number[][];
  ahp_weights: Record<string, number>;
  fuzzy_weights: Record<string, number>;
  cr: number;
}

export interface LoadIntoPipelineResponse {
  seed: number;
  tfn_delta: number;
  n_suppliers: number;
  n_buyers: number;
  market_industry: string;
  entity_type: EntityRole;
  year: number;
  industry: string;
  scenario_id: string;
  scenario: GeneratedScenario;
  // Companies whose experts judge this side in this year
  judges: string[];
  criteria: CriterionDef[];
  alternatives: AlternativeDef[];
  // Average of the loaded experts' Fuzzy AHP weights (the final weights) and of their AHP weights
  weights: Record<string, number>;
  crisp_weights: Record<string, number>;
  // The first expert's matrix; every expert's own matrix is in expert_panel
  pairwise_matrix: number[][];
  expert_panel: PanelExpert[];
  dematel_direct_matrix: number[][];
  summary: {
    experts_in_panel: number;
    individual_cr_mean: number;
    individual_cr_max: number;
    loaded_alternatives: number;
    total_qualified_in_year: number;
    excluded_unqualified_ids: string[];
  };
}

export type RankingMethod = "TOPSIS" | "VIKOR" | "FUZZY_TOPSIS";
export type MatchingSolver = "highs" | "gurobi";

// One expert's pairwise matrix for one year, used in place of the workbook's
export interface JudgmentEdit {
  expert_id: string;
  company_id: string;
  year: number;
  matrix: number[][];
}

export interface TerminatedPair {
  buyer_id: string;
  supplier_id: string;
  end_year: number;
}

export interface MatchingMarketRequest extends WorkbookSettings {
  year: number;
  industry?: string;
  weight_source: "fuzzy_ahp" | "crisp_ahp";
  // Oldest year first
  year_weights: number[];
  judgment_edits: JudgmentEdit[];
}

export interface MatchingIndustry {
  industry: string;
  // Qualified companies in the matching year
  buyers: number;
  suppliers: number;
  // False when a side has fewer than 2 qualified companies in one of the scored years
  can_match: boolean;
}

export interface MarketCompany {
  id: string;
  company_size: string;
  country: string;
  // Scored years in which it failed a qualification gate; they count as 0
  failed_years: number[];
}

// Matrices have one row per buyer and one column per supplier
export interface MatchingScoresResponse {
  year: number;
  years: number[];
  industry: string;
  buyers: MarketCompany[];
  suppliers: MarketCompany[];
  excluded: Array<{ id: string; entity_type: EntityRole; reason: string }>;
  // u: how buyers score suppliers; v: how suppliers score buyers
  scores: Record<RankingMethod, { u: number[][]; v: number[][] }>;
  // Average Spearman correlation of the companies' orders; null when there is none
  agreement: Array<{ method_1: RankingMethod; method_2: RankingMethod; buyers: number | null; suppliers: number | null }>;
  // The workbook's Terminated_Pairs, of every industry
  terminated_pairs: TerminatedPair[];
}

export interface MatchingSolveRequest extends MatchingMarketRequest {
  method: RankingMethod;
  buyer_places: number;
  supplier_places: number;
  company_places: Record<string, number>;
  omega: number;
  solver?: MatchingSolver;
  terminated_pairs: TerminatedPair[] | null;
}

export type MatchingResultKey = "model" | "gs_buyers" | "gs_suppliers" | "no_stability";

export interface MatchedPair {
  buyer_id: string;
  supplier_id: string;
  u: number;
  v: number;
  weight: number;
  // 1 = the buyer's first choice among the suppliers it can be matched with, and the reverse
  buyer_choice: number;
  supplier_choice: number;
}

export interface MatchingResult {
  key: MatchingResultKey;
  pairs: MatchedPair[];
  buyer_total: number;
  supplier_total: number;
  objective: number;
  blocking_pairs: Array<{ buyer_id: string; supplier_id: string }>;
}

export interface MatchingSolveResponse {
  method: RankingMethod;
  year: number;
  years: number[];
  industry: string;
  solver?: MatchingSolver;
  buyers: Array<{ id: string; places: number }>;
  suppliers: Array<{ id: string; places: number }>;
  total_pairs: number;
  acceptable_pairs: number;
  refused_pairs: Array<{ buyer_id: string; supplier_id: string }>;
  results: MatchingResult[];
  only_one_stable: boolean;
  // Set when the stable 0-1 model did not finish; the other results are still there
  model_error: string | null;
  // Set when the 0-1 model without stability did not finish; the other results are still there
  no_stability_error: string | null;
}

export type MatchingHistoryStatus = "solved" | "partial" | "unsolved";

export interface MatchingHistoryEntry {
  id: string;
  timestamp: string;
  status: MatchingHistoryStatus;
  duration_ms: number;
  request: MatchingSolveRequest;
  response: MatchingSolveResponse;
  errors: { model: string | null; no_stability: string | null };
  metadata: Record<string, unknown>;
}

export interface CompanyJudgmentsResponse {
  company_id: string;
  year: number;
  // The side this company's experts judge
  judges: EntityRole;
  criteria: string[];
  experts: Array<{ expert_id: string; role: string; matrix: number[][]; cr: number }>;
}
