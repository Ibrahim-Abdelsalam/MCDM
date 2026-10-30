"""AHP (Analytic Hierarchy Process) MCDM solver."""

from __future__ import annotations

import warnings
from typing import Sequence

import numpy as np
import pandas as pd

from .criteria import CriteriaConfig
from .fuzzy_ahp import SAATY_RI_TABLE, FuzzyAHPSolver
from .normalizer import Normalizer

_EPS = 1e-12

AHP_NORMALIZATION_WARNING = (
    "AHP Alternative Normalization Note: In classical Saaty AHP, alternative scores under each "
    "criterion are normalized by dividing by the column sum for benefit criteria (p_ij = x_ij / sum_k(x_kj)), "
    "or by using reciprocal transformation for cost criteria (p_ij = (1/x_ij) / sum_k(1/x_kj)), guaranteeing that "
    "alternative priorities sum to 1. In contrast, min-max normalization scales criteria into [0, 1] relative to "
    "the observed sample extremes ((x - x_min) / (x_max - x_min)). These two normalization options can produce "
    "different ranking behaviors and sensitivity to alternative introduction/removal. More theoretical and empirical "
    "study is needed to evaluate the robustness and rank-reversal implications of this methodological design choice."
)


def _get_criterion_type(criterion_name: str, criteria_types: dict[str, str] | None = None) -> str:
    if criteria_types and criterion_name in criteria_types:
        return str(criteria_types[criterion_name]).strip().lower()
    all_criteria = {
        **CriteriaConfig.get_all_criteria("supplier"),
        **CriteriaConfig.get_all_criteria("buyer"),
    }
    return str(all_criteria.get(criterion_name, {}).get("type", "benefit")).strip().lower()


class AHPSolver:
    """Classical Analytic Hierarchy Process (AHP) MCDM solver."""

    def __init__(self) -> None:
        """Initialize the AHP solver."""

    def solve(
        self,
        weight_vector: dict[str, float],
        scores_df: pd.DataFrame,
        criteria_types: dict[str, str] | None = None,
        normalization: str = "minmax",
    ) -> pd.DataFrame:
        """
        Solve using AHP weighted aggregation across normalized scores.

        Args:
            weight_vector: dict mapping criterion names to normalized weights.
            scores_df: DataFrame with ID column and criterion score columns.
            criteria_types: optional dict mapping criterion names to "benefit" or "cost".
            normalization: "minmax" (rescales into [0, 1]) or "sum" (Saaty priority normalization).

        Returns:
            DataFrame with columns: [ID, AHP_Score, AHP_Rank]
        """
        # Always trigger the methodological design note explaining the normalization divergence
        warnings.warn(AHP_NORMALIZATION_WARNING, UserWarning, stacklevel=2)

        if "ID" not in scores_df.columns:
            raise ValueError("scores_df must contain an 'ID' column.")
        if scores_df.empty:
            raise ValueError("scores_df must contain at least one alternative.")
        if not weight_vector:
            raise ValueError("weight_vector cannot be empty.")

        norm_mode = normalization.lower().strip()
        if norm_mode not in ("minmax", "sum"):
            raise ValueError(f"Unknown normalization mode '{normalization}'. Supported options: 'minmax', 'sum'.")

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
            warnings.warn(f"Weighted criteria not found in scores_df and ignored: {ignored}", UserWarning, stacklevel=2)

        weights = np.array([weight_vector[k] for k in criteria_names], dtype=float)
        if weights.sum() <= 0:
            raise ValueError("Weights must have a positive sum.")
        weights = weights / weights.sum()

        raw_data = scores_df[criteria_names].to_numpy(dtype=float)
        if not np.isfinite(raw_data).all():
            raise ValueError("scores_df contains NaN or infinite values.")

        # Normalize score columns according to selected mode
        if norm_mode == "minmax":
            normalized_scores_df = Normalizer.minmax_normalize(
                scores_df, CriteriaConfig, criteria_types=criteria_types
            )
            criterion_vals = normalized_scores_df[criteria_names].to_numpy(dtype=float)
        else:
            # Classical Saaty sum-normalization
            criterion_vals = np.zeros_like(raw_data, dtype=float)
            for j, crit in enumerate(criteria_names):
                c_type = _get_criterion_type(crit, criteria_types)

                col = raw_data[:, j]
                if c_type == "cost":
                    if (col <= 0).any():
                        raise ValueError(
                            f"Cost criterion '{crit}' requires strictly positive values for Saaty reciprocal normalization."
                        )
                    inv_col = 1.0 / col
                    col_sum = float(np.sum(inv_col))
                    if col_sum <= _EPS:
                        raise ValueError(f"Sum of reciprocals for cost criterion '{crit}' must be strictly positive.")
                    criterion_vals[:, j] = inv_col / col_sum
                else:
                    if (col < 0).any():
                        raise ValueError(
                            f"Benefit criterion '{crit}' requires non-negative values for Saaty sum normalization."
                        )
                    col_sum = float(np.sum(col))
                    if col_sum <= _EPS:
                        raise ValueError(f"Sum of values for benefit criterion '{crit}' must be strictly positive.")
                    criterion_vals[:, j] = col / col_sum

        ahp_scores = criterion_vals @ weights

        result = scores_df[["ID"]].copy()
        result["AHP_Score"] = ahp_scores
        result["AHP_Rank"] = (
            pd.Series(np.round(ahp_scores, 12), index=result.index)
            .rank(method="min", ascending=False)
            .astype(int)
        )

        return result.sort_values("AHP_Rank", kind="stable")

    def derive_weights(
        self,
        pairwise_input: pd.DataFrame | np.ndarray,
        criteria_names: Sequence[str] | None = None,
        method: str = "geometric_mean",
    ) -> dict[str, float]:
        """
        Derive criteria weights from pairwise comparisons.
        If pairwise_input contains TFN columns, delegates to FuzzyAHPSolver.
        Otherwise computes crisp weights using geometric mean (default) or Saaty's principal eigenvector.

        Args:
            pairwise_input: Square matrix (numpy array or DataFrame) OR long-format DataFrame
                with columns [criterion_i, criterion_j, comparison_value] (or TFN columns).
            criteria_names: Optional criteria names when passing a raw 2D numpy array.
            method: "geometric_mean" (classical Logarithmic Least Squares) or "eigenvector".

        Returns:
            dict mapping criterion name to normalized crisp weight.
        """
        if isinstance(pairwise_input, pd.DataFrame):
            if pairwise_input.empty:
                raise ValueError("pairwise_df cannot be empty.")

            is_long = "criterion_i" in pairwise_input.columns and "criterion_j" in pairwise_input.columns
            is_square = (
                not is_long
                and pairwise_input.shape[0] >= 2
                and pairwise_input.shape[0] == pairwise_input.shape[1]
                and pd.api.types.is_numeric_dtype(pairwise_input.dtypes.iloc[0])
            )

            if not is_long and not is_square:
                raise ValueError("pairwise_df must contain 'criterion_i' and 'criterion_j' columns.")

            l_col = "l" if "l" in pairwise_input.columns else "lower"
            m_col = "m" if "m" in pairwise_input.columns else "middle"
            u_col = "u" if "u" in pairwise_input.columns else "upper"
            has_tfn = l_col in pairwise_input.columns and m_col in pairwise_input.columns and u_col in pairwise_input.columns

            if has_tfn:
                # Delegate to Fuzzy AHP solver for fuzzy judgments
                return FuzzyAHPSolver().derive_weights(pairwise_input)

            if is_long:
                if "comparison_value" not in pairwise_input.columns:
                    raise ValueError("pairwise_df must contain TFN columns (l, m, u) or 'comparison_value'.")

                crits = list(pd.concat([pairwise_input["criterion_i"], pairwise_input["criterion_j"]]).unique())
                n = len(crits)
                if n < 2:
                    raise ValueError(f"AHP requires at least 2 criteria, found {n}.")
                c_idx = {c: i for i, c in enumerate(crits)}

                mat = np.ones((n, n), dtype=float)
                provided_pairs = set(zip(pairwise_input["criterion_i"], pairwise_input["criterion_j"]))

                for _, row in pairwise_input.iterrows():
                    i, j = c_idx[row["criterion_i"]], c_idx[row["criterion_j"]]
                    comp = float(row["comparison_value"])
                    if not np.isfinite(comp) or comp <= 0:
                        raise ValueError(f"Pairwise comparison at ({row['criterion_i']}, {row['criterion_j']}) must be finite and > 0.")
                    mat[i, j] = comp
                    if i != j:
                        mat[j, i] = 1.0 / comp

                weights = self._weights_from_crisp_matrix(mat, method=method)
                return {c: float(weights[i]) for i, c in enumerate(crits)}

            # Square DataFrame
            mat = pairwise_input.to_numpy(dtype=float)
            crits = list(pairwise_input.columns)
            weights = self._weights_from_crisp_matrix(mat, method=method)
            return {c: float(weights[i]) for i, c in enumerate(crits)}

        # Raw numpy array
        mat = np.asarray(pairwise_input, dtype=float)
        n = mat.shape[0]
        crits = list(criteria_names) if criteria_names is not None else [f"C{i+1}" for i in range(n)]
        weights = self._weights_from_crisp_matrix(mat, method=method)
        return {c: float(weights[i]) for i, c in enumerate(crits)}

    def _weights_from_crisp_matrix(self, mat: np.ndarray, method: str = "geometric_mean") -> np.ndarray:
        """Derive normalized weights from a square positive reciprocal matrix via geometric mean or principal eigenvector."""
        if mat.ndim != 2 or mat.shape[0] != mat.shape[1]:
            raise ValueError(f"Pairwise matrix must be square 2D, got shape {mat.shape}.")
        n = mat.shape[0]
        if n < 2:
            raise ValueError(f"AHP requires at least 2 criteria, found {n}.")
        if not np.isfinite(mat).all() or (mat <= 0).any():
            raise ValueError("Pairwise matrix must contain finite, strictly positive values.")

        if method == "geometric_mean":
            gm = np.prod(mat, axis=1) ** (1.0 / n)
            w_sum = float(np.sum(gm))
            if w_sum <= _EPS:
                raise ValueError("Computed geometric mean has non-positive sum.")
            return gm / w_sum

        eigenvalues, eigenvectors = np.linalg.eig(mat)
        max_idx = int(np.argmax(np.real(eigenvalues)))
        principal_ev = np.real(eigenvectors[:, max_idx])

        if np.sum(principal_ev) < 0:
            principal_ev = -principal_ev

        w_sum = float(np.sum(principal_ev))
        if w_sum <= _EPS:
            raise ValueError("Computed eigenvector has non-positive sum.")

        return principal_ev / w_sum

    def compute_consistency(
        self,
        pairwise_matrix: np.ndarray | pd.DataFrame,
    ) -> dict[str, float | bool]:
        """
        Calculate Saaty's Consistency Index (CI) and Consistency Ratio (CR) for a crisp pairwise matrix.

        Args:
            pairwise_matrix: Square 2D array or DataFrame of pairwise comparisons.

        Returns:
            dict containing:
                - lambda_max: float (principal eigenvalue)
                - CI: float (Consistency Index)
                - RI: float (Random Index)
                - CR: float (Consistency Ratio)
                - is_consistent: bool (True if CR < 0.10)
        """
        if isinstance(pairwise_matrix, pd.DataFrame):
            mat = pairwise_matrix.to_numpy(dtype=float)
        else:
            mat = np.asarray(pairwise_matrix, dtype=float)

        if mat.ndim != 2 or mat.shape[0] != mat.shape[1]:
            raise ValueError(f"pairwise_matrix must be square 2D, got shape {mat.shape}.")
        n = mat.shape[0]
        if n < 1:
            raise ValueError("pairwise_matrix cannot be empty.")
        if not np.isfinite(mat).all() or (mat <= 0).any():
            raise ValueError("pairwise_matrix must contain finite, strictly positive values.")

        if n <= 2:
            return {
                "lambda_max": float(n),
                "CI": 0.0,
                "RI": 0.0,
                "CR": 0.0,
                "is_consistent": True,
            }

        eigenvalues = np.linalg.eigvals(mat)
        lambda_max = float(np.max(np.real(eigenvalues)))
        ci = (lambda_max - n) / (n - 1)
        ri = SAATY_RI_TABLE.get(n, 1.49 if n > 10 else 1.45)
        cr = (ci / ri) if ri > 0 else 0.0

        return {
            "lambda_max": lambda_max,
            "CI": ci,
            "RI": ri,
            "CR": cr,
            "is_consistent": bool(cr < 0.10),
        }


__all__ = ["AHPSolver", "FuzzyAHPSolver", "SAATY_RI_TABLE", "AHP_NORMALIZATION_WARNING"]
