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

export interface ExpertWeightScenario {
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

export interface SolveRequest {
  method: "TOPSIS" | "FUZZY_TOPSIS" | "VIKOR";
  criteria: CriterionDef[];
  weights: Record<string, number | number[]>;
  alternatives: AlternativeDef[];
  vikor_v?: number;
}

export interface SolveResponse {
  method: string;
  rankings: RankedAlternative[];
  intermediates: Record<string, any>;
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

export interface WeightSchemeRecord {
  scheme_name: string;
  entity_type: EntityRole;
  weights: Record<string, number>;
  normalized_weights?: Record<string, number>;
}

export interface WeightSchemeListResponse {
  entity_type: EntityRole;
  schemes: WeightSchemeRecord[];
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
  };
  expert_count: number;
  relationship_count: number;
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
  entity_type: EntityRole;
  year: number;
  count?: number;
  qualified_only: boolean;
  persist_companies?: boolean;
}

export interface LoadIntoPipelineResponse {
  seed: number;
  tfn_delta: number;
  n_suppliers: number;
  n_buyers: number;
  entity_type: EntityRole;
  year: number;
  criteria: CriterionDef[];
  alternatives: AlternativeDef[];
  weights: Record<string, number>;
  crisp_weights: Record<string, number>;
  pairwise_matrix: number[][];
  fuzzy_pairwise_matrix: number[][][];
  dematel_direct_matrix: number[][];
  summary: {
    experts_aggregated: number;
    individual_cr_mean: number;
    individual_cr_max: number;
    group_cr: number;
    group_lambda_max: number;
    loaded_alternatives: number;
    total_qualified_in_year: number;
    excluded_unqualified_ids: string[];
  };
}


