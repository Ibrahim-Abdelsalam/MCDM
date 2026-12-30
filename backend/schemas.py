"""Pydantic schemas and data models for the MCDM FastAPI backend."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field, model_validator

from app.core.data_generator import DEFAULT_BUYERS, DEFAULT_INDUSTRY, DEFAULT_SUPPLIERS, MAX_BUYERS, MAX_SUPPLIERS, MIN_ENTITIES


# --------------------------------------------------------------------------- #
# General / Health
# --------------------------------------------------------------------------- #

class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str = "1.0.0"
    methods: list[str] = [
        "AHP",
        "FUZZY_AHP",
        "TOPSIS",
        "FUZZY_TOPSIS",
        "VIKOR",
        "DEMATEL",
    ]


class CriterionDef(BaseModel):
    name: str = Field(..., description="Unique criterion name")
    type: Literal["benefit", "cost"] = Field(
        "benefit", description="Criterion direction: 'benefit' (higher is better) or 'cost' (lower is better)"
    )


class AlternativeDef(BaseModel):
    id: str = Field(..., description="Alternative unique ID or name")
    scores: dict[str, float | list[float] | str] = Field(
        ...,
        description="Scores per criterion. Can be a scalar float, a TFN [l, m, u], or a linguistic term ('VH', 'H', 'M', 'L', 'VL')",
    )


# --------------------------------------------------------------------------- #
# 1. Weights Endpoint Schemas (AHP & Fuzzy AHP)
# --------------------------------------------------------------------------- #

class WeightsRequest(BaseModel):
    method: Literal["AHP", "FUZZY_AHP"] = "AHP"
    criteria: list[str] = Field(..., min_length=2, description="List of criteria names (at least 2)")
    matrix: list[list[float]] | None = Field(
        None, description="Square (n x n) crisp pairwise matrix where a_ji = 1 / a_ij and a_ii = 1"
    )
    fuzzy_matrix: list[list[list[float]]] | None = Field(
        None, description="Square (n x n) fuzzy pairwise matrix of TFN triplets [l, m, u]"
    )
    tfn_delta: float = Field(
        1.0, ge=0.0, description="Spread of the TFNs for judgments 2-8 when FUZZY_AHP fuzzifies a crisp matrix"
    )

    @model_validator(mode="after")
    def validate_matrices(self) -> WeightsRequest:
        n = len(self.criteria)
        if self.method == "AHP":
            if self.matrix is None:
                raise ValueError("Crisp 'matrix' must be provided when method is 'AHP'.")
            if len(self.matrix) != n or any(len(row) != n for row in self.matrix):
                raise ValueError(f"Pairwise matrix shape must be square ({n}x{n}) matching criteria count.")
            for i in range(n):
                for j in range(n):
                    val = self.matrix[i][j]
                    if val <= 0:
                        raise ValueError(f"Matrix comparison at [{i}][{j}] must be strictly positive (got {val}).")
        elif self.method == "FUZZY_AHP":
            if self.fuzzy_matrix is None and self.matrix is None:
                raise ValueError("Either 'fuzzy_matrix' or 'matrix' must be provided for FUZZY_AHP.")
            if self.fuzzy_matrix is not None:
                if len(self.fuzzy_matrix) != n or any(len(row) != n for row in self.fuzzy_matrix):
                    raise ValueError(f"Fuzzy pairwise matrix shape must be ({n}x{n}) matching criteria count.")
                for i in range(n):
                    for j in range(n):
                        tfn = self.fuzzy_matrix[i][j]
                        if len(tfn) != 3:
                            raise ValueError(f"Fuzzy cell at [{i}][{j}] must be a TFN [l, m, u] of length 3.")
                        l, m, u = tfn
                        if l <= 0 or m <= 0 or u <= 0:
                            raise ValueError(f"Fuzzy values at [{i}][{j}] must be positive (got {tfn}).")
                        if not (l <= m <= u):
                            raise ValueError(f"Invalid TFN ordering at [{i}][{j}]: expected l <= m <= u (got {tfn}).")
        return self


class ConsistencyMetrics(BaseModel):
    lambda_max: float
    ci: float
    ri: float
    cr: float
    is_consistent: bool
    status_message: str


class WeightsResponse(BaseModel):
    method: str
    criteria: list[str]
    weights: dict[str, float]
    fuzzy_weights: dict[str, list[float]] | None = None
    crisp_weights: dict[str, float] | None = Field(
        None, description="Crisp AHP weights shown next to the final fuzzy weights (FUZZY_AHP from a crisp matrix)"
    )
    crisp_ranks: dict[str, int] | None = Field(
        None, description="Criteria ranked by crisp AHP weight"
    )
    criteria_ranks: dict[str, int] | None = Field(None, description="Criteria ranked by final weight (FUZZY_AHP)")
    geometric_mean_weights: dict[str, float] | None = Field(
        None, description="Normalized plain geometric mean weights (middle TFN component)"
    )
    fuzzy_geometric_means: dict[str, list[float]] | None = Field(
        None, description="Buckley's raw fuzzy geometric mean row triples [r_l, r_m, r_u] before normalization"
    )
    fuzzy_matrix_used: list[list[list[float]]] | None = Field(
        None, description="Full n x n TFN pairwise matrix [l, m, u] used by Fuzzy AHP"
    )
    consistency: ConsistencyMetrics | None = None


class ExpertInfo(BaseModel):
    expert_id: str
    role: str


class ExpertWeightRow(BaseModel):
    criterion: str
    expert_weights: dict[str, float] = Field(..., description="AHP weight each expert gave this criterion")
    avg_ahp_weight: float = Field(..., description="Plain average of the experts' weights")
    expert_count: int


class ExpertWeightScenario(BaseModel):
    company_id: str
    scenario_id: str
    year: int
    industry: str
    experts: list[ExpertInfo]
    rows: list[ExpertWeightRow]


class ExpertAveragesResponse(BaseModel):
    seed: int
    entity_type: Literal["supplier", "buyer"]
    scenarios: list[ExpertWeightScenario]


# --------------------------------------------------------------------------- #
# 2. Solve Endpoint Schemas (TOPSIS, Fuzzy TOPSIS, VIKOR)
# --------------------------------------------------------------------------- #

def _check_scores_cover_criteria(
    criteria: list[CriterionDef], weights: dict[str, Any], alternatives: list[AlternativeDef]
) -> None:
    crit_names = {c.name for c in criteria}
    for w_k in weights:
        if w_k not in crit_names:
            raise ValueError(f"Weight specified for unknown criterion '{w_k}'.")
    for alt in alternatives:
        for c_name in crit_names:
            if c_name not in alt.scores:
                raise ValueError(f"Alternative '{alt.id}' is missing score for criterion '{c_name}'.")


class WorkbookSettings(BaseModel):
    """The settings that identify a generated workbook."""

    seed: int = Field(42, ge=0)
    tfn_delta: float = Field(1.0, ge=0.0, le=8.0)
    n_suppliers: int = Field(DEFAULT_SUPPLIERS, ge=MIN_ENTITIES, le=MAX_SUPPLIERS)
    n_buyers: int = Field(DEFAULT_BUYERS, ge=MIN_ENTITIES, le=MAX_BUYERS)
    market_industry: str = Field(DEFAULT_INDUSTRY, description="Industry of every company, or 'All industries'")

    def workbook(self) -> dict[str, Any]:
        """These settings alone, without the fields of a subclass."""
        return {name: getattr(self, name) for name in WorkbookSettings.model_fields}


class GeneratedScenario(WorkbookSettings):
    """The scenario of a generated workbook that a decision matrix was loaded from.

    Sent with an unchanged matrix, so that Fuzzy TOPSIS uses the ratings its experts gave in Fuzzy_TOPSIS_Ratings.
    """

    entity_type: Literal["supplier", "buyer"]
    year: int = Field(..., ge=2018, le=2023)
    judge_company_id: str | None = Field(None, description="The company whose own experts judge; every company's when omitted")


class JudgmentEdit(BaseModel):
    """One expert's pairwise matrix for one year, used in place of the workbook's."""

    expert_id: str
    year: int = Field(..., ge=2018, le=2023)
    matrix: list[list[float]] = Field(..., description="Full reciprocal matrix, criteria in the order of AHP_ORDER")


JUDGMENT_EDITS_FIELD = Field(default_factory=list, max_length=2000, description="Edited judgments; the workbook itself does not change")


SCENARIO_FIELD = Field(None, description="Where the unchanged matrix comes from; without it, Fuzzy TOPSIS turns each score into its linguistic term")


class SolveRequest(BaseModel):
    method: Literal["TOPSIS", "FUZZY_TOPSIS", "VIKOR"]
    criteria: list[CriterionDef] = Field(..., min_length=1)
    weights: dict[str, float | list[float]] = Field(
        ..., description="Weights mapping criterion name to float or TFN [l, m, u]"
    )
    alternatives: list[AlternativeDef] = Field(..., min_length=1)
    vikor_v: float = Field(0.5, ge=0.0, le=1.0, description="VIKOR compromise parameter v in [0, 1]")
    scenario: GeneratedScenario | None = SCENARIO_FIELD

    @model_validator(mode="after")
    def validate_criteria_and_weights(self) -> SolveRequest:
        _check_scores_cover_criteria(self.criteria, self.weights, self.alternatives)
        return self


class RankedAlternative(BaseModel):
    id: str
    score: float
    rank: int
    raw_scores: dict[str, Any] | None = None
    intermediates: dict[str, Any] | None = None


class SolveResponse(BaseModel):
    method: str
    rankings: list[RankedAlternative]
    intermediates: dict[str, Any] = Field(default_factory=dict)


class DatasetSolveRequest(BaseModel):
    method: Literal["TOPSIS", "FUZZY_TOPSIS", "VIKOR"]
    entity_type: Literal["supplier", "buyer"] = "supplier"
    seed: int = Field(42, ge=0, le=999999)
    tfn_delta: float = Field(1.0, ge=0.1, le=3.0)
    n_suppliers: int = Field(DEFAULT_SUPPLIERS, ge=MIN_ENTITIES, le=MAX_SUPPLIERS)
    n_buyers: int = Field(DEFAULT_BUYERS, ge=MIN_ENTITIES, le=MAX_BUYERS)
    market_industry: str = Field(DEFAULT_INDUSTRY, description="Industry of every company in the dataset, or 'All industries'")
    year: int | None = Field(
        2023,
        description="Single year to rank (2018-2023), or null to evaluate all years independently",
    )
    industry: str | None = Field(
        None,
        description="Single industry filter, or null for all industries",
    )
    scope: Literal["pool_wide", "per_industry"] = Field(
        "pool_wide",
        description="When industry is null: 'pool_wide' ranks all qualified entities of each year in one matrix; 'per_industry' ranks separately within each (year, industry) context.",
    )
    weight_source: Literal["fuzzy_ahp", "crisp_ahp"] = Field(
        "fuzzy_ahp",
        description="Weight source derived from the workbook's expert panel: Fuzzy AHP or Crisp AHP.",
    )
    vikor_v: float = Field(0.5, ge=0.0, le=1.0, description="VIKOR compromise parameter v in [0, 1]")


class DatasetRankedRow(BaseModel):
    id: str
    year: int
    industry: str
    context: str
    country: str | None = None
    company_size: str | None = None
    score: float
    rank: int
    raw_scores: dict[str, float] | None = None
    intermediates: dict[str, Any] | None = None


class SkippedContextInfo(BaseModel):
    year: int
    industry: str
    context: str
    qualified_count: int
    reason: str


class DatasetSolveResponse(BaseModel):
    method: str
    entity_type: str
    seed: int
    year: int | None
    industry: str | None
    scope: str
    weight_source: str
    available_years: list[int]
    available_industries: list[str]
    criteria: list[CriterionDef]
    weights_used: dict[str, float]
    weights_by_context: dict[str, dict[str, float]] = Field(default_factory=dict)
    rankings: list[DatasetRankedRow]
    excluded_unqualified_count: int
    excluded_unqualified_by_year: dict[int, int] = Field(default_factory=dict)
    skipped_contexts: list[SkippedContextInfo] = Field(default_factory=list)
    total_qualified_rows: int
    intermediates: dict[str, Any] = Field(default_factory=dict)


class VikorCompareWeightRow(BaseModel):
    criterion: str
    w_ahp: float
    w_fahp: float
    diff: float = Field(..., description="w_fahp - w_ahp")


class VikorComparisonRow(BaseModel):
    id: str
    year: int | None = None
    industry: str | None = None
    context: str
    country: str | None = None
    company_size: str | None = None
    score_ahp: float
    rank_ahp: int
    s_ahp: float
    r_ahp: float
    q_ahp: float
    score_fahp: float
    rank_fahp: int
    s_fahp: float
    r_fahp: float
    q_fahp: float
    rank_diff: int = Field(..., description="rank_ahp - rank_fahp (positive means Fuzzy AHP ranks higher)")
    score_diff: float = Field(..., description="score_fahp - score_ahp")
    raw_scores: dict[str, float] | None = None


class VikorContextCompareMetric(BaseModel):
    context: str
    m: int
    spearman_rho: float
    kendall_tau: float
    same_top1: bool
    top1_ahp: list[str]
    top1_fahp: list[str]
    top3_overlap: float
    top5_overlap: float
    mean_abs_rank_diff: float
    max_abs_rank_diff: int
    rank_changes_count: int
    compromise_ahp: dict[str, Any] = Field(default_factory=dict)
    compromise_fahp: dict[str, Any] = Field(default_factory=dict)


class VikorCompareSummary(BaseModel):
    mean_spearman_rho: float
    mean_kendall_tau: float
    same_top1_rate: float
    mean_top3_overlap: float
    mean_top5_overlap: float
    rank_changes_count: int
    total_rows: int
    num_contexts: int


class WorkspaceVikorCompareRequest(BaseModel):
    criteria: list[CriterionDef] = Field(..., min_length=2)
    alternatives: list[AlternativeDef] = Field(..., min_length=2)
    vikor_v: float = Field(0.5, ge=0.0, le=1.0, description="VIKOR compromise parameter v in [0, 1]")
    weights_ahp: dict[str, float] | None = Field(
        None, description="Optional explicit Crisp AHP weights"
    )
    weights_fahp: dict[str, float | list[float]] | None = Field(
        None, description="Optional explicit Fuzzy AHP weights"
    )
    pairwise_matrix: list[list[float]] | None = Field(
        None, description="Optional n x n crisp Saaty matrix used to derive Crisp AHP & Fuzzy AHP weights"
    )
    fuzzy_matrix: list[list[list[float]]] | None = Field(
        None, description="Optional n x n x 3 fuzzy pairwise matrix"
    )
    tfn_delta: float = Field(1.0, ge=0.0, le=3.0)

    @model_validator(mode="after")
    def validate_inputs(self) -> WorkspaceVikorCompareRequest:
        crit_names = {c.name for c in self.criteria}
        for alt in self.alternatives:
            for c_name in crit_names:
                if c_name not in alt.scores:
                    raise ValueError(f"Alternative '{alt.id}' is missing score for criterion '{c_name}'.")
        for label, w_map in (("weights_ahp", self.weights_ahp), ("weights_fahp", self.weights_fahp)):
            if w_map is not None:
                for w_k in w_map:
                    if w_k not in crit_names:
                        raise ValueError(f"Unknown criterion '{w_k}' in {label}.")
        n = len(self.criteria)
        if self.pairwise_matrix is not None and len(self.pairwise_matrix) > 0:
            if len(self.pairwise_matrix) != n or any(len(row) != n for row in self.pairwise_matrix):
                raise ValueError(f"pairwise_matrix shape must be ({n}x{n}) matching criteria count.")
        if self.fuzzy_matrix is not None and len(self.fuzzy_matrix) > 0:
            if len(self.fuzzy_matrix) != n or any(len(row) != n for row in self.fuzzy_matrix):
                raise ValueError(f"fuzzy_matrix shape must be ({n}x{n}) matching criteria count.")
        return self


class WorkspaceVikorCompareResponse(BaseModel):
    vikor_v: float
    weight_origin: str
    criteria: list[CriterionDef]
    ahp_rankings: list[RankedAlternative]
    fahp_rankings: list[RankedAlternative]
    ahp_intermediates: dict[str, Any] = Field(default_factory=dict)
    fahp_intermediates: dict[str, Any] = Field(default_factory=dict)
    weights_ahp: dict[str, float]
    weights_fahp: dict[str, float]
    weight_comparison: list[VikorCompareWeightRow]
    comparison_rows: list[VikorComparisonRow]
    context_metrics: list[VikorContextCompareMetric]
    summary: VikorCompareSummary


class WorkspaceTopsisCompareRequest(WorkspaceVikorCompareRequest):
    """The same inputs as the VIKOR comparison; vikor_v is not used by TOPSIS."""

    scenario: GeneratedScenario | None = SCENARIO_FIELD


class TopsisComparisonRow(BaseModel):
    id: str
    context: str
    score_ahp: float
    rank_ahp: int
    d_plus_ahp: float
    d_minus_ahp: float
    score_fahp: float
    rank_fahp: int
    d_plus_fahp: float
    d_minus_fahp: float
    rank_diff: int = Field(..., description="rank_ahp - rank_fahp (positive means Fuzzy AHP ranks higher)")
    score_diff: float = Field(..., description="score_fahp - score_ahp")
    raw_scores: dict[str, float] | None = None


class WorkspaceTopsisCompareResponse(BaseModel):
    weight_origin: str
    criteria: list[CriterionDef]
    ahp_rankings: list[RankedAlternative]
    fahp_rankings: list[RankedAlternative]
    ahp_intermediates: dict[str, Any] = Field(default_factory=dict)
    fahp_intermediates: dict[str, Any] = Field(default_factory=dict)
    weights_ahp: dict[str, float]
    weights_fahp: dict[str, float]
    weight_comparison: list[VikorCompareWeightRow]
    comparison_rows: list[TopsisComparisonRow]
    context_metrics: list[VikorContextCompareMetric]
    summary: VikorCompareSummary


class DatasetVikorCompareRequest(BaseModel):
    entity_type: Literal["supplier", "buyer"] = "supplier"
    seed: int = Field(42, ge=0, le=999999)
    tfn_delta: float = Field(1.0, ge=0.1, le=3.0)
    n_suppliers: int = Field(DEFAULT_SUPPLIERS, ge=MIN_ENTITIES, le=MAX_SUPPLIERS)
    n_buyers: int = Field(DEFAULT_BUYERS, ge=MIN_ENTITIES, le=MAX_BUYERS)
    market_industry: str = Field(DEFAULT_INDUSTRY, description="Industry of every company in the dataset, or 'All industries'")
    year: int | None = Field(
        2023,
        description="Single year to rank (2018-2023), or null to evaluate all years independently",
    )
    industry: str | None = Field(
        None,
        description="Single industry filter, or null for all industries",
    )
    scope: Literal["pool_wide", "per_industry"] = Field(
        "pool_wide",
        description="When industry is null: 'pool_wide' ranks all qualified entities of each year in one matrix; 'per_industry' ranks separately within each (year, industry) context.",
    )
    vikor_v: float = Field(0.5, ge=0.0, le=1.0, description="VIKOR compromise parameter v in [0, 1]")


class DatasetVikorCompareResponse(BaseModel):
    entity_type: str
    seed: int
    year: int | None
    industry: str | None
    scope: str
    vikor_v: float
    available_years: list[int]
    available_industries: list[str]
    criteria: list[CriterionDef]
    ahp_rankings: list[DatasetRankedRow]
    fahp_rankings: list[DatasetRankedRow]
    weights_ahp_used: dict[str, float]
    weights_fahp_used: dict[str, float]
    weights_ahp_by_context: dict[str, dict[str, float]] = Field(default_factory=dict)
    weights_fahp_by_context: dict[str, dict[str, float]] = Field(default_factory=dict)
    weight_comparison: list[VikorCompareWeightRow]
    comparison_rows: list[VikorComparisonRow]
    context_metrics: list[VikorContextCompareMetric]
    summary: VikorCompareSummary
    excluded_unqualified_count: int
    excluded_unqualified_by_year: dict[int, int] = Field(default_factory=dict)
    skipped_contexts: list[SkippedContextInfo] = Field(default_factory=list)
    total_qualified_rows: int
    ahp_intermediates: dict[str, Any] = Field(default_factory=dict)
    fahp_intermediates: dict[str, Any] = Field(default_factory=dict)


# --------------------------------------------------------------------------- #
# 3. DEMATEL Endpoint Schemas
# --------------------------------------------------------------------------- #

class DEMATELRequest(BaseModel):
    criteria: list[str] = Field(..., min_length=2, description="List of criteria names (n >= 2)")
    direct_matrix: list[list[float]] = Field(
        ..., description="Direct relation matrix Z (n x n) with integer influences in {0, 1, 2, 3, 4} and zero diagonal"
    )
    threshold: float | None = Field(
        None, description="Optional influence threshold alpha. Defaults to mean of total relation matrix if omitted"
    )

    @model_validator(mode="after")
    def validate_matrix(self) -> DEMATELRequest:
        n = len(self.criteria)
        if len(self.direct_matrix) != n or any(len(row) != n for row in self.direct_matrix):
            raise ValueError(f"Direct relation matrix must be square ({n}x{n}) matching criteria count.")
        for i in range(n):
            if abs(self.direct_matrix[i][i]) > 1e-9:
                raise ValueError(f"Direct relation matrix must have zero on the diagonal; got {self.direct_matrix[i][i]} at [{i}][{i}].")
            for j in range(n):
                val = self.direct_matrix[i][j]
                if val < 0 or val > 4 or abs(val - round(val)) > 1e-9:
                    raise ValueError(
                        f"Direct influence at [{i}][{j}] must be an integer between 0 and 4 (got {val})."
                    )
        return self


class InfluenceEdge(BaseModel):
    source: str
    target: str
    weight: float


class DEMATELCriterionSummary(BaseModel):
    criterion: str
    d: float
    r: float
    prominence: float  # D + R
    relation: float    # D - R
    causal_type: str   # Cause (Dispatcher) vs Effect (Receiver)
    prominence_weight: float


class DEMATELResponse(BaseModel):
    criteria: list[str]
    scale_factor: float
    normalized_matrix: list[list[float]]
    total_relation_matrix: list[list[float]]
    summary: list[DEMATELCriterionSummary]
    prominence_weights: dict[str, float]
    threshold: float
    edges: list[InfluenceEdge]


# --------------------------------------------------------------------------- #
# 4. Compare Endpoint Schemas
# --------------------------------------------------------------------------- #

class CompareRequest(BaseModel):
    methods: list[Literal["TOPSIS", "FUZZY_TOPSIS", "VIKOR"]] = Field(
        default=["TOPSIS", "VIKOR"], min_length=1
    )
    criteria: list[CriterionDef] = Field(..., min_length=1)
    weights: dict[str, float | list[float]] = Field(...)
    alternatives: list[AlternativeDef] = Field(..., min_length=1)
    vikor_v: float = Field(0.5, ge=0.0, le=1.0)
    scenario: GeneratedScenario | None = SCENARIO_FIELD

    @model_validator(mode="after")
    def validate_criteria_and_weights(self) -> CompareRequest:
        _check_scores_cover_criteria(self.criteria, self.weights, self.alternatives)
        return self


class MethodRankingSummary(BaseModel):
    method: str
    rankings: list[RankedAlternative]


class RankShiftMetric(BaseModel):
    mean_abs_shift: float = Field(..., description="Mean absolute difference in alternative ranks")
    max_shift: int = Field(..., description="Maximum rank change experienced by any alternative")
    rank_reversals: int = Field(..., description="Number of pairwise alternative rank inversions")


class CompareResponse(BaseModel):
    alternatives: list[str]
    method_results: dict[str, list[RankedAlternative]]
    comparison_table: list[dict[str, Any]]
    spearman_correlations: dict[str, float]
    kendall_correlations: dict[str, float] = {}
    rank_shift_metrics: dict[str, RankShiftMetric] = {}


class CompareWeightsRequest(BaseModel):
    criteria: list[CriterionDef] = Field(..., min_length=1)
    alternatives: list[AlternativeDef] = Field(..., min_length=1)
    weights_ahp: dict[str, float] = Field(..., description="Traditional AHP criteria weights")
    weights_fuzzy: dict[str, float] = Field(..., description="Fuzzy AHP criteria weights")


class WeightComparisonRow(BaseModel):
    id: str = Field(..., description="Alternative unique ID")
    score_ahp: float = Field(..., description="TOPSIS Score using Traditional AHP weights")
    rank_ahp: int = Field(..., description="TOPSIS Rank using Traditional AHP weights")
    score_fuzzy: float = Field(..., description="TOPSIS Score using Fuzzy AHP weights")
    rank_fuzzy: int = Field(..., description="TOPSIS Rank using Fuzzy AHP weights")
    rank_diff: int = Field(..., description="Rank shift (rank_ahp - rank_fuzzy)")
    score_diff: float = Field(default=0.0, description="Score shift (score_ahp - score_fuzzy)")


class WeightVectorItem(BaseModel):
    criterion: str
    w_ahp: float
    w_fuzzy: float
    diff: float


class CompareWeightsResponse(BaseModel):
    comparisons: list[WeightComparisonRow]
    weights_comparison: list[WeightVectorItem]
    spearman_rho: float
    kendall_tau: float
    same_top1: bool
    top3_overlap: float
    top5_overlap: float


# --------------------------------------------------------------------------- #
# 5. Entity Criteria, Company & Weight Scheme Schemas
# --------------------------------------------------------------------------- #

class CriteriaResponse(BaseModel):
    entity_type: Literal["supplier", "buyer"]
    criteria: list[CriterionDef]


class CompanyRecord(BaseModel):
    company_name: str = Field(..., min_length=1, description="Company name")
    entity_type: Literal["supplier", "buyer"] = "supplier"
    scores: dict[str, float] = Field(..., description="Scores across criteria (1-10)")


class CompanyListResponse(BaseModel):
    entity_type: Literal["supplier", "buyer"]
    companies: list[CompanyRecord]
    seed_used: int | None = None


class GenerateCompaniesRequest(BaseModel):
    entity_type: Literal["supplier", "buyer"] = "supplier"
    count: int = Field(5, ge=2, le=500, description="Number of companies to generate")
    seed: int | None = Field(42, description="Random seed for reproducibility")
    persist: bool = Field(False, description="Whether to save the generated companies to disk")

