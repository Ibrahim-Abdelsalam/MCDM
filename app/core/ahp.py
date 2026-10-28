"""AHP (Analytic Hierarchy Process) and Fuzzy AHP (FAHP) MCDM solver."""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from .criteria import CriteriaConfig
from .normalizer import Normalizer

_EPS = 1e-12

SAATY_RI_TABLE: dict[int, float] = {
    1: 0.00,
    2: 0.00,
    3: 0.58,
    4: 0.90,
    5: 1.12,
    6: 1.24,
    7: 1.32,
    8: 1.41,
    9: 1.45,
    10: 1.49,
}


class AHPSolver:
    """Solve using AHP method: weighted sum of normalized scores and Buckley FAHP weight derivation."""

    def __init__(self) -> None:
        """Initialize the AHP solver."""

    def solve(
        self,
        weight_vector: dict[str, float],
        scores_df: pd.DataFrame,
        criteria_types: dict[str, str] | None = None,
    ) -> pd.DataFrame:
        """
        Solve using AHP: weighted average of normalized scores.
        
        Args:
            weight_vector: dict mapping criterion names to normalized weights
            scores_df: DataFrame with ID column and criterion score columns
            criteria_types: optional dict mapping criterion names to "benefit" or "cost"
        
        Returns:
            DataFrame with columns: [ID, AHP_Score, AHP_Rank]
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

        raw_data = scores_df[criteria_names].to_numpy(dtype=float)
        if not np.isfinite(raw_data).all():
            raise ValueError("scores_df contains NaN or infinite values.")

        # Normalize the score columns before weighting
        normalized_scores_df = Normalizer.minmax_normalize(
            scores_df, CriteriaConfig, criteria_types=criteria_types
        )

        criterion_vals = normalized_scores_df[criteria_names].to_numpy(dtype=float)
        ahp_scores = criterion_vals @ weights

        result = scores_df[["ID"]].copy()
        result["AHP_Score"] = ahp_scores
        result["AHP_Rank"] = (
            pd.Series(np.round(ahp_scores, 12), index=result.index)
            .rank(method="min", ascending=False)
            .astype(int)
        )
        
        return result.sort_values("AHP_Rank", kind="stable")

    def derive_weights(self, pairwise_df: pd.DataFrame) -> dict[str, float]:
        """
        Derive criteria weights using Buckley's geometric mean method.
        
        Args:
            pairwise_df: DataFrame containing a pairwise matrix in long format.
                         Columns: criterion_i, criterion_j, lower/middle/upper (or l/m/u)
                         or comparison_value for crisp judgments.
                         Can be full matrix or upper-triangle only.
                         
        Returns:
            dict mapping criterion name to normalized crisp weight.
        """
        if pairwise_df is None or pairwise_df.empty:
            raise ValueError("pairwise_df cannot be empty.")
        if "criterion_i" not in pairwise_df.columns or "criterion_j" not in pairwise_df.columns:
            raise ValueError("pairwise_df must contain 'criterion_i' and 'criterion_j' columns.")

        l_col = "l" if "l" in pairwise_df.columns else "lower"
        m_col = "m" if "m" in pairwise_df.columns else "middle"
        u_col = "u" if "u" in pairwise_df.columns else "upper"
        has_tfn = l_col in pairwise_df.columns and m_col in pairwise_df.columns and u_col in pairwise_df.columns
        if not has_tfn and "comparison_value" not in pairwise_df.columns:
            raise ValueError("pairwise_df must contain TFN columns (l, m, u) or 'comparison_value'.")

        crits = list(pd.concat([pairwise_df["criterion_i"], pairwise_df["criterion_j"]]).unique())
        n = len(crits)
        if n < 2:
            raise ValueError(f"AHP requires at least 2 criteria, found {n}.")
        c_idx = {c: i for i, c in enumerate(crits)}

        # Track explicitly provided pairs to prevent full matrices from overwriting opposite triangle
        provided_pairs = set(zip(pairwise_df["criterion_i"], pairwise_df["criterion_j"]))

        A_l = np.ones((n, n), dtype=float)
        A_m = np.ones((n, n), dtype=float)
        A_u = np.ones((n, n), dtype=float)

        for _, row in pairwise_df.iterrows():
            i, j = c_idx[row["criterion_i"]], c_idx[row["criterion_j"]]
            if has_tfn:
                l_val, m_val, u_val = float(row[l_col]), float(row[m_col]), float(row[u_col])
            else:
                comp = float(row["comparison_value"])
                l_val, m_val, u_val = comp, comp, comp

            if not (np.isfinite(l_val) and np.isfinite(m_val) and np.isfinite(u_val)):
                raise ValueError(f"Pairwise comparison at ({row['criterion_i']}, {row['criterion_j']}) contains non-finite values.")
            if l_val <= 0 or m_val <= 0 or u_val <= 0:
                raise ValueError(f"Pairwise comparisons must be strictly positive (got l={l_val}, m={m_val}, u={u_val}).")
            if l_val > m_val + _EPS or m_val > u_val + _EPS:
                raise ValueError(f"Invalid TFN ordering at ({row['criterion_i']}, {row['criterion_j']}): expected l <= m <= u (got {l_val}, {m_val}, {u_val}).")

            A_l[i, j] = l_val
            A_m[i, j] = m_val
            A_u[i, j] = u_val

            # Only reconstruct reciprocal if the symmetric pair (j, i) was not provided in pairwise_df
            if i != j and (row["criterion_j"], row["criterion_i"]) not in provided_pairs:
                A_l[j, i] = 1.0 / u_val
                A_m[j, i] = 1.0 / m_val
                A_u[j, i] = 1.0 / l_val

        # Step 2: Buckley's fuzzy geometric mean r~_i = (prod a_ij)^(1/n)
        r_l = np.prod(A_l, axis=1) ** (1.0 / n)
        r_m = np.prod(A_m, axis=1) ** (1.0 / n)
        r_u = np.prod(A_u, axis=1) ** (1.0 / n)

        # Step 3: Sum of geometric means and reciprocal
        R_l, R_m, R_u = float(np.sum(r_l)), float(np.sum(r_m)), float(np.sum(r_u))
        if R_l <= _EPS or R_m <= _EPS or R_u <= _EPS:
            raise ValueError("Sum of fuzzy geometric means must be strictly positive.")

        R_inv_l, R_inv_m, R_inv_u = 1.0 / R_u, 1.0 / R_m, 1.0 / R_l

        # Step 4: Fuzzy weights w~_i = r~_i (x) (sum r~_k)^(-1)
        w_l = r_l * R_inv_l
        w_m = r_m * R_inv_m
        w_u = r_u * R_inv_u

        # Step 5: Defuzzify using Center of Area (COA) M_i = (l + m + u) / 3
        w_crisp = (w_l + w_m + w_u) / 3.0

        # Step 6: Normalize crisp weights
        w_sum = float(np.sum(w_crisp))
        w_norm = w_crisp / w_sum if w_sum > _EPS else np.full(n, 1.0 / n)

        return {c: float(w_norm[i]) for i, c in enumerate(crits)}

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
