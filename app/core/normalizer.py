"""Data normalization utilities for MCDM analysis."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .criteria import CriteriaConfig

_EPS = 1e-12


class Normalizer:
    """Normalize scores using various normalization strategies."""

    @staticmethod
    def vector_normalize(
        df: pd.DataFrame,
        criteria_config: CriteriaConfig | None = None,
    ) -> pd.DataFrame:
        """Normalize scores using vector normalization (Euclidean norm)."""
        result = df.copy()
        registered = set(CriteriaConfig.get_all_criteria("supplier").keys()) | set(
            CriteriaConfig.get_all_criteria("buyer").keys()
        )
        target_columns = [
            c for c in result.columns if c != "ID" and (c in registered or pd.api.types.is_numeric_dtype(result[c]))
        ]

        for criterion_name in target_columns:
            try:
                col_values = result[criterion_name].to_numpy(dtype=float)
            except (ValueError, TypeError):
                continue
            col_norm = np.sqrt(np.sum(col_values**2))
            if col_norm > _EPS:
                result[criterion_name] = col_values / col_norm
            else:
                result[criterion_name] = 0.0
        return result

    @staticmethod
    def minmax_normalize(
        df: pd.DataFrame,
        criteria_config: CriteriaConfig | None = None,
        criteria_types: dict[str, str] | None = None,
    ) -> pd.DataFrame:
        """Normalize scores using min-max normalization, respecting benefit/cost types."""
        result = df.copy()
        all_criteria = {
            **CriteriaConfig.get_all_criteria("supplier"),
            **CriteriaConfig.get_all_criteria("buyer"),
        }

        target_columns = [
            c for c in result.columns if c != "ID" and (c in all_criteria or pd.api.types.is_numeric_dtype(result[c]))
        ]

        for criterion_name in target_columns:
            try:
                col_values = result[criterion_name].to_numpy(dtype=float)
            except (ValueError, TypeError):
                continue

            col_min = float(np.min(col_values))
            col_max = float(np.max(col_values))

            if criteria_types and criterion_name in criteria_types:
                raw_type = criteria_types[criterion_name]
            else:
                raw_type = all_criteria.get(criterion_name, {}).get("type", "benefit")

            criterion_type = str(raw_type).strip().lower()

            if abs(col_max - col_min) <= _EPS:
                result[criterion_name] = 0.5
            elif criterion_type == "cost":
                result[criterion_name] = (col_max - col_values) / (col_max - col_min)
            else:
                result[criterion_name] = (col_values - col_min) / (col_max - col_min)

        return result
