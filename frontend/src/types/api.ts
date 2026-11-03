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
  criteria_ranks?: Record<string, number>;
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

