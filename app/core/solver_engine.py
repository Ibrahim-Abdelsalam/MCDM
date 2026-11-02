"""MCDM solver orchestrator that manages analysis workflow."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence
import warnings

import numpy as np
import pandas as pd

from .ahp import CR_THRESHOLD, AHPResult, AHPSolver
from .dematel import DEMATELResult, DEMATELSolver
from .fuzzy_ahp import DEFAULT_TFN_DELTA, FuzzyAHPResult, FuzzyAHPSolver
from .fuzzy_topsis import FuzzyTOPSISSolver
from .topsis import TOPSISSolver
from .vikor import VIKORSolver
from .weight_manager import WeightSchemeManager


@dataclass(frozen=True)
class PipelineResult:
    """Outputs of AHP -> Fuzzy AHP -> TOPSIS and VIKOR on one pairwise matrix."""

    ahp: AHPResult
    fuzzy_ahp: FuzzyAHPResult
    final_weights: dict[str, float]
    topsis: pd.DataFrame
    vikor: pd.DataFrame


class MCDMSolverEngine:
    """Orchestrate MCDM analysis: data loading, normalization, and method execution."""

    def __init__(self) -> None:
        """Initialize the solver engine."""
        self.weight_manager = WeightSchemeManager()
        self.ahp_solver = AHPSolver()
        self.fuzzy_ahp_solver = FuzzyAHPSolver()
        self.dematel_solver = DEMATELSolver()
        self.topsis_solver = TOPSISSolver()
        self.fuzzy_topsis_solver = FuzzyTOPSISSolver()
        self.vikor_solver = VIKORSolver()

    def run_dematel(
        self,
        direct_matrix: np.ndarray | pd.DataFrame | Sequence[Sequence[float]] | Sequence[np.ndarray | pd.DataFrame],
        criteria_names: Sequence[str] | None = None,
        *,
        entity_type: str | None = None,
        save_as_scheme: str | None = None,
        is_group: bool = False,
        norm_method: str = "max_row_or_col",
    ) -> DEMATELResult:
        """
        Execute DEMATEL structural analysis and optionally persist derived prominence weights.

        Args:
            direct_matrix: Direct relation matrix Z (or sequence of K expert matrices if is_group=True).
            criteria_names: Explicit criteria names; if omitted and entity_type is provided,
                uses registered criteria for that entity_type.
            entity_type: Optional "supplier" or "buyer" for criteria lookup and scheme saving.
            save_as_scheme: Optional weight scheme name; if provided with entity_type, saves
                the DEMATEL-derived prominence weights via WeightSchemeManager.
            is_group: Whether direct_matrix is a list of K expert matrices.
            norm_method: "max_row_or_col" (default) or "max_row".

        Returns:
            DEMATELResult containing total relation matrix T, D, R, D+R, D-R, causal classification,
            and derived weights.
        """
        if criteria_names is None and entity_type is not None:
            criteria_names = self.weight_manager._criteria_names(entity_type)

        result = self.dematel_solver.analyze(
            direct_matrix,
            criteria_names=criteria_names,
            is_group=is_group,
            norm_method=norm_method,
        )

        if save_as_scheme is not None:
            if entity_type is None:
                raise ValueError("entity_type must be specified when save_as_scheme is provided.")
            self.weight_manager.save_scheme(entity_type, save_as_scheme, result.weights)

        return result

    def run_pipeline(
        self,
        pairwise_input: np.ndarray | pd.DataFrame,
        scores_df: pd.DataFrame,
        criteria_names: Sequence[str] | None = None,
        *,
        criteria_types: dict[str, str] | None = None,
        v: float = 0.5,
        tfn_delta: float = DEFAULT_TFN_DELTA,
    ) -> PipelineResult:
        """
        Run the weighting and ranking pipeline in order:
        AHP (eigenvector weights + consistency check) -> Fuzzy AHP (uncertainty-adjusted weights)
        -> TOPSIS and VIKOR (rank alternatives using the final weights).

        Args:
            pairwise_input: Crisp pairwise matrix accepted by AHPSolver.analyze.
            scores_df: DataFrame with ID column and criterion score columns.
            criteria_names: Optional criteria names when passing a raw 2D numpy array.
            criteria_types: Optional {criterion: "benefit" | "cost"} override for TOPSIS and VIKOR.
            v: VIKOR v parameter (0.0-1.0, default 0.5).
            tfn_delta: Spread of the Fuzzy AHP TFNs for judgments 2-8 (default 1).

        Returns:
            PipelineResult. A matrix with CR > 0.10 raises a UserWarning and is flagged through
            ahp.is_consistent = False; the pipeline still completes.
        """
        ahp_result = self.ahp_solver.analyze(pairwise_input, criteria_names)
        return self._finish_pipeline(ahp_result, scores_df, criteria_types, v, tfn_delta)

    def run_group_pipeline(
        self,
        expert_matrices: Sequence[np.ndarray],
        scores_df: pd.DataFrame,
        criteria_names: Sequence[str],
        *,
        criteria_types: dict[str, str] | None = None,
        v: float = 0.5,
        tfn_delta: float = DEFAULT_TFN_DELTA,
    ) -> PipelineResult:
        """
        Run the same pipeline for several experts: AHP on the geometric mean of their judgments,
        then Fuzzy AHP on the geometric mean of their TFNs, then TOPSIS and VIKOR.

        Args:
            expert_matrices: One crisp pairwise matrix per expert, in the same criteria order.
            scores_df: DataFrame with ID column and criterion score columns.
            criteria_names: Criteria names in the order of the matrices.
            criteria_types: Optional {criterion: "benefit" | "cost"} override for TOPSIS and VIKOR.
            v: VIKOR v parameter (0.0-1.0, default 0.5).
            tfn_delta: Spread of the Fuzzy AHP TFNs for judgments 2-8 (default 1).

        Returns:
            PipelineResult, with the same CR handling as run_pipeline.
        """
        combined = AHPSolver.aggregate_expert_matrices(expert_matrices)
        ahp_result = self.ahp_solver.analyze(combined, criteria_names)
        return self._finish_pipeline(ahp_result, scores_df, criteria_types, v, tfn_delta, expert_matrices)

    def _finish_pipeline(
        self,
        ahp_result: AHPResult,
        scores_df: pd.DataFrame,
        criteria_types: dict[str, str] | None,
        v: float,
        tfn_delta: float,
        expert_matrices: Sequence[np.ndarray] | None = None,
    ) -> PipelineResult:
        """Flag an inconsistent AHP result, then run Fuzzy AHP, TOPSIS and VIKOR."""
        if not ahp_result.is_consistent:
            warnings.warn(
                f"Pairwise matrix is inconsistent: CR = {ahp_result.cr:.4f} > {CR_THRESHOLD:.2f}. "
                "Re-evaluation of the judgments is recommended.",
                UserWarning,
                stacklevel=3,
            )

        fuzzy_result = self.fuzzy_ahp_solver.analyze(ahp_result, tfn_delta, expert_matrices)
        final_weights = fuzzy_result.weights

        return PipelineResult(
            ahp=ahp_result,
            fuzzy_ahp=fuzzy_result,
            final_weights=final_weights,
            topsis=self.topsis_solver.solve(final_weights, scores_df, criteria_types=criteria_types),
            vikor=self.vikor_solver.solve(final_weights, scores_df, v=v, criteria_types=criteria_types),
        )

    def run_analysis(
        self,
        entity_type: str,
        scores_df: pd.DataFrame,
        weight_scheme_names: list[str],
        methods: list[str],
        v: float = 0.5,
        custom_weights: Mapping[str, Mapping[str, Any]] | None = None,
    ) -> pd.DataFrame:
        """
        Run complete MCDM analysis across one or more weight schemes and methods.
        
        Args:
            entity_type: "supplier" or "buyer"
            scores_df: DataFrame with ID column and criterion score columns
            weight_scheme_names: list of weight scheme names to apply
            methods: list of ranking method names: "TOPSIS", "FUZZY_TOPSIS", "VIKOR"
            v: VIKOR v parameter (0.0–1.0, default 0.5)
            custom_weights: optional mapping {scheme_name: weight_dict} (e.g., AHP, Fuzzy AHP or
                DEMATEL-derived weights) that can be used directly without disk lookup

        Returns:
            Merged DataFrame with columns: [ID, {METHOD}_{SCHEME}_Score, {METHOD}_{SCHEME}_Rank, ...]
        """
        if not weight_scheme_names:
            raise ValueError("At least one weight scheme must be selected.")
        if not methods:
            raise ValueError("At least one method must be selected.")
        
        valid_methods = {"TOPSIS", "FUZZY_TOPSIS", "Fuzzy_TOPSIS", "VIKOR"}
        invalid_methods = set(methods) - valid_methods
        if invalid_methods:
            raise ValueError(f"Unknown methods: {invalid_methods}")
        
        normalized_methods = {m.upper() for m in methods}
        merged_results = scores_df[["ID"]].copy()
        
        for scheme_name in weight_scheme_names:
            # Load weight scheme from custom_weights (e.g., DEMATEL output) or WeightSchemeManager
            if custom_weights is not None and scheme_name in custom_weights:
                weight_vector = dict(custom_weights[scheme_name])
            else:
                weight_vector = self.weight_manager.load_scheme(entity_type, scheme_name)
            
            # Sanitize scheme name for column naming
            safe_scheme_name = scheme_name.replace(" ", "_").replace("-", "_")[:20].lower()
            
            # Run requested methods
            if "TOPSIS" in normalized_methods:
                topsis_result = self.topsis_solver.solve(weight_vector, scores_df)
                merged_results[f"TOPSIS_{safe_scheme_name}_Score"] = topsis_result["TOPSIS_Score"]
                merged_results[f"TOPSIS_{safe_scheme_name}_Rank"] = topsis_result["TOPSIS_Rank"]

            if "FUZZY_TOPSIS" in normalized_methods:
                ftopsis_result = self.fuzzy_topsis_solver.solve(weight_vector, scores_df)
                merged_results[f"Fuzzy_TOPSIS_{safe_scheme_name}_Score"] = ftopsis_result["Fuzzy_TOPSIS_Score"]
                merged_results[f"Fuzzy_TOPSIS_{safe_scheme_name}_Rank"] = ftopsis_result["Fuzzy_TOPSIS_Rank"]
            
            if "VIKOR" in normalized_methods:
                vikor_result = self.vikor_solver.solve(weight_vector, scores_df, v=v)
                merged_results[f"VIKOR_{safe_scheme_name}_Score"] = vikor_result["VIKOR_Score"]
                merged_results[f"VIKOR_{safe_scheme_name}_Rank"] = vikor_result["VIKOR_Rank"]
        
        return merged_results
