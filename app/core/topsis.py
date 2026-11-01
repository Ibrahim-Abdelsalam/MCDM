"""TOPSIS (Technique for Order Preference by Similarity to Ideal Solution) MCDM solver."""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from .criteria import CriteriaConfig

_EPS = 1e-12


class TOPSISSolver:
    """Solve using TOPSIS method."""

    def __init__(self) -> None:
        """Initialize the TOPSIS solver."""

    def solve(
        self,
        weight_vector: dict[str, float],
        scores_df: pd.DataFrame,
        criteria_types: dict[str, str] | None = None,
    ) -> pd.DataFrame:
        """
        Solve using TOPSIS: distance to ideal and anti-ideal solutions.
        
        Args:
            weight_vector: dict mapping criterion names to normalized weights
            scores_df: DataFrame with ID column and criterion score columns
            criteria_types: optional dict mapping criterion names to "benefit" or "cost"
        
        Returns:
            DataFrame with columns: [ID, TOPSIS_Score, TOPSIS_Rank]
        """
        if "ID" not in scores_df.columns:
            raise ValueError("scores_df must contain an 'ID' column.")
        if scores_df.empty:
            raise ValueError("scores_df must contain at least one alternative.")
        if not weight_vector:
            raise ValueError("weight_vector cannot be empty.")

        # Validate weights
        for name, w in weight_vector.items():
            if not np.isfinite(w) or w < 0:
                raise ValueError(f"Weight for '{name}' must be finite and >= 0 (got {w}).")

        # Select criteria present in scores_df
        criteria_names = [k for k in weight_vector if k in scores_df.columns]
        if not criteria_names:
            raise ValueError("None of the weighted criteria exist in scores_df.")

        ignored = [k for k, w in weight_vector.items() if k not in scores_df.columns and w > 0]
        if ignored:
            warnings.warn(f"Weighted criteria not found in scores_df and ignored: {ignored}")

        weights = np.array([weight_vector[k] for k in criteria_names], dtype=float)
        if weights.sum() <= 0:
            raise ValueError("Weights must have a positive sum.")
        weights = weights / weights.sum()

        criterion_data = scores_df[criteria_names].to_numpy(dtype=float)
        if not np.isfinite(criterion_data).all():
            raise ValueError("scores_df contains NaN or infinite values.")

        # Get all criteria info
        all_criteria = {
            **CriteriaConfig.get_all_criteria("supplier"),
            **CriteriaConfig.get_all_criteria("buyer"),
        }

        # Vector normalization: r_ij = x_ij / sqrt(Σ x_kj²)
        norm_factors = np.sqrt(np.sum(criterion_data**2, axis=0))
        normalized_data = np.zeros_like(criterion_data)
        non_zero = norm_factors > _EPS
        normalized_data[:, non_zero] = criterion_data[:, non_zero] / norm_factors[non_zero]

        # Weighted matrix: v_ij = w_j × r_ij
        weighted_data = normalized_data * weights[np.newaxis, :]

        # Determine ideal and anti-ideal solutions
        ideal = np.zeros(len(criteria_names))
        anti_ideal = np.zeros(len(criteria_names))

        for j, criterion_name in enumerate(criteria_names):
            if criteria_types and criterion_name in criteria_types:
                raw_type = criteria_types[criterion_name]
            else:
                raw_type = all_criteria.get(criterion_name, {}).get("type", "benefit")
            
            ctype = str(raw_type).strip().lower()
            if ctype not in ("benefit", "cost"):
                raise ValueError(f"Criterion '{criterion_name}' has unknown type '{ctype}'.")

            if ctype == "benefit":
                ideal[j] = np.max(weighted_data[:, j])
                anti_ideal[j] = np.min(weighted_data[:, j])
            else:  # cost
                ideal[j] = np.min(weighted_data[:, j])
                anti_ideal[j] = np.max(weighted_data[:, j])

        # Calculate separation measures
        d_plus = np.sqrt(np.sum((weighted_data - ideal)**2, axis=1))
        d_minus = np.sqrt(np.sum((weighted_data - anti_ideal)**2, axis=1))

        # Calculate TOPSIS performance scores P_i = S_i^- / (S_i^+ + S_i^-)
        denom = d_plus + d_minus
        topsis_scores = np.divide(
            d_minus,
            denom,
            out=np.zeros_like(d_minus, dtype=float),
            where=denom > _EPS,
        )

        result = scores_df[["ID"]].copy()
        result["TOPSIS_Score"] = topsis_scores
        result["TOPSIS_Rank"] = (
            pd.Series(np.round(topsis_scores, 12), index=result.index)
            .rank(method="min", ascending=False)
            .astype(int)
        )

        return result.sort_values("TOPSIS_Rank", kind="stable")
