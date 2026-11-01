"""MCDM solver orchestrator that manages analysis workflow."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

from .ahp import AHPSolver
from .dematel import DEMATELResult, DEMATELSolver
from .fuzzy_ahp import FuzzyAHPSolver
from .fuzzy_topsis import FuzzyTOPSISSolver
from .topsis import TOPSISSolver
from .vikor import VIKORSolver
from .weight_manager import WeightSchemeManager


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

    def run_analysis(
        self,
        entity_type: str,
        scores_df: pd.DataFrame,
        weight_scheme_names: list[str],
        methods: list[str],
        v: float = 0.5,
        custom_weights: Mapping[str, Mapping[str, Any]] | None = None,
        ahp_normalization: str = "minmax",
    ) -> pd.DataFrame:
        """
        Run complete MCDM analysis across one or more weight schemes and methods.
        
        Args:
            entity_type: "supplier" or "buyer"
            scores_df: DataFrame with ID column and criterion score columns
            weight_scheme_names: list of weight scheme names to apply
            methods: list of method names: "AHP", "FUZZY_AHP", "TOPSIS", "FUZZY_TOPSIS", "VIKOR"
            v: VIKOR v parameter (0.0–1.0, default 0.5)
            custom_weights: optional mapping {scheme_name: weight_dict} (e.g., DEMATEL-derived
                or fuzzy weights) that can be used directly without disk lookup
            ahp_normalization: "minmax" (rescales into [0, 1]) or "sum" (Saaty priority normalization)
        
        Returns:
            Merged DataFrame with columns: [ID, {METHOD}_{SCHEME}_Score, {METHOD}_{SCHEME}_Rank, ...]
        """
        if not weight_scheme_names:
            raise ValueError("At least one weight scheme must be selected.")
        if not methods:
            raise ValueError("At least one method must be selected.")
        
        valid_methods = {"AHP", "FUZZY_AHP", "Fuzzy_AHP", "TOPSIS", "FUZZY_TOPSIS", "Fuzzy_TOPSIS", "VIKOR"}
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
            if "AHP" in normalized_methods:
                ahp_result = self.ahp_solver.solve(
                    weight_vector, scores_df, normalization=ahp_normalization
                )
                merged_results[f"AHP_{safe_scheme_name}_Score"] = ahp_result["AHP_Score"]
                merged_results[f"AHP_{safe_scheme_name}_Rank"] = ahp_result["AHP_Rank"]

            if "FUZZY_AHP" in normalized_methods:
                fahp_result = self.fuzzy_ahp_solver.solve(
                    weight_vector, scores_df, normalization=ahp_normalization
                )
                merged_results[f"Fuzzy_AHP_{safe_scheme_name}_Score"] = fahp_result["Fuzzy_AHP_Score"]
                merged_results[f"Fuzzy_AHP_{safe_scheme_name}_Rank"] = fahp_result["Fuzzy_AHP_Rank"]
            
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
