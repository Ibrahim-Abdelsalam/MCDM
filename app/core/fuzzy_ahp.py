"""Fuzzy AHP (FAHP) MCDM solver using Buckley's Geometric Mean method."""

from __future__ import annotations

import warnings
from typing import Any, Mapping, Sequence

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

AHP_NORMALIZATION_WARNING = (
    "AHP Alternative Normalization Note: In classical Saaty AHP, alternative scores under each "
    "criterion are normalized by dividing by the column sum for benefit criteria (p_ij = x_ij / sum_k(x_kj)), "
    "or by using reciprocal transformation for cost criteria (p_ij = (1/x_ij) / sum_k(1/x_kj)), guaranteeing that "
    "alternative priorities sum to 1. In contrast, min-max normalization scales criteria into [0, 1] relative to "
    "the observed sample extremes ((x - x_min) / (x_max - x_min)). These two normalization options can produce "
    "different ranking behaviors and sensitivity to alternative introduction/removal. More theoretical and empirical "
    "study is needed to evaluate the robustness and rank-reversal implications of this methodological design choice."
)

# The normalization note is raised once per run, and only for min-max normalization
_normalization_note_shown = False


def _get_criterion_type(criterion_name: str, criteria_types: dict[str, str] | None = None) -> str:
    if criteria_types and criterion_name in criteria_types:
        return str(criteria_types[criterion_name]).strip().lower()
    all_criteria = {
        **CriteriaConfig.get_all_criteria("supplier"),
        **CriteriaConfig.get_all_criteria("buyer"),
    }
    return str(all_criteria.get(criterion_name, {}).get("type", "benefit")).strip().lower()


class FuzzyAHPSolver:
    """Fuzzy Analytic Hierarchy Process solver using Buckley's geometric mean method."""

    def __init__(self) -> None:
        """Initialize Fuzzy AHP solver."""

    def solve(
        self,
        weight_vector: Mapping[str, float | Sequence[float]],
        scores_df: pd.DataFrame,
        criteria_types: dict[str, str] | None = None,
        normalization: str = "minmax",
    ) -> pd.DataFrame:
        """
        Solve alternative ranking using Fuzzy AHP weighted aggregation.

        Args:
            weight_vector: dict mapping criterion names to normalized crisp weights or
                triangular fuzzy numbers (l, m, u).
            scores_df: DataFrame with 'ID' column and criterion score columns.
            criteria_types: optional dict mapping criterion names to "benefit" or "cost".
            normalization: "minmax" (rescales into [0, 1]) or "sum" (Saaty priority normalization).

        Returns:
            DataFrame with columns: [ID, Fuzzy_AHP_Score, Fuzzy_AHP_Rank]
        """
        if "ID" not in scores_df.columns:
            raise ValueError("scores_df must contain an 'ID' column.")
        if scores_df.empty:
            raise ValueError("scores_df must contain at least one alternative.")
        if not weight_vector:
            raise ValueError("weight_vector cannot be empty.")

        norm_mode = normalization.lower().strip()
        if norm_mode not in ("minmax", "sum"):
            raise ValueError(f"Unknown normalization mode '{normalization}'. Supported options: 'minmax', 'sum'.")

        # Methodological design note for the non-classical min-max option, once per run
        global _normalization_note_shown
        if norm_mode == "minmax" and not _normalization_note_shown:
            warnings.warn(AHP_NORMALIZATION_WARNING, UserWarning, stacklevel=2)
            _normalization_note_shown = True

        # Select criteria present in scores_df
        criteria_names = [k for k in weight_vector if k in scores_df.columns]
        if not criteria_names:
            raise ValueError("None of the weighted criteria exist in scores_df.")

        ignored = [k for k in weight_vector if k not in scores_df.columns]
        if ignored:
            warnings.warn(f"Weighted criteria not found in scores_df and ignored: {ignored}", UserWarning, stacklevel=2)

        # Parse weights: can be scalar float or TFN (l, m, u)
        is_fuzzy_weights = False
        parsed_weights: list[float | tuple[float, float, float]] = []
        for crit in criteria_names:
            val = weight_vector[crit]
            if isinstance(val, (tuple, list, np.ndarray)) and len(val) == 3:
                is_fuzzy_weights = True
                l_w, m_w, u_w = float(val[0]), float(val[1]), float(val[2])
                if not (np.isfinite(l_w) and np.isfinite(m_w) and np.isfinite(u_w)):
                    raise ValueError(f"Fuzzy weight for '{crit}' must be finite.")
                if l_w < 0 or m_w < 0 or u_w < 0:
                    raise ValueError(f"Fuzzy weight for '{crit}' must be non-negative.")
                parsed_weights.append((l_w, m_w, u_w))
            else:
                w_scalar = float(val)
                if not np.isfinite(w_scalar) or w_scalar < 0:
                    raise ValueError(f"Weight for '{crit}' must be finite and >= 0 (got {w_scalar}).")
                parsed_weights.append(w_scalar)

        raw_data = scores_df[criteria_names].to_numpy(dtype=float)
        if not np.isfinite(raw_data).all():
            raise ValueError("scores_df contains NaN or infinite values.")

        # Normalize score columns according to selected mode
        if norm_mode == "minmax":
            normalized_scores_df = Normalizer.minmax_normalize(
                scores_df, CriteriaConfig, criteria_types=criteria_types
            )
            norm_matrix = normalized_scores_df[criteria_names].to_numpy(dtype=float)
        else:
            # Classical Saaty sum-normalization
            norm_matrix = np.zeros_like(raw_data, dtype=float)
            for j, crit in enumerate(criteria_names):
                c_type = _get_criterion_type(crit, criteria_types)

                col = raw_data[:, j]
                if c_type == "cost":
                    if (col <= 0).any():
                        raise ValueError(
                            f"Cost criterion '{crit}' requires strictly positive values for Saaty reciprocal normalization."
                        )
                    inv_col = 1.0 / col
                    s_sum = float(np.sum(inv_col))
                    if s_sum <= _EPS:
                        raise ValueError(f"Sum of reciprocals for cost criterion '{crit}' must be strictly positive.")
                    norm_matrix[:, j] = inv_col / s_sum
                else:
                    if (col < 0).any():
                        raise ValueError(
                            f"Benefit criterion '{crit}' requires non-negative values for Saaty sum normalization."
                        )
                    s_sum = float(np.sum(col))
                    if s_sum <= _EPS:
                        raise ValueError(f"Sum of values for benefit criterion '{crit}' must be strictly positive.")
                    norm_matrix[:, j] = col / s_sum

        if is_fuzzy_weights:
            # Fuzzy weighting: S~_i = sum_j w~_j * r_ij
            n_alt = len(scores_df)
            s_l = np.zeros(n_alt, dtype=float)
            s_m = np.zeros(n_alt, dtype=float)
            s_u = np.zeros(n_alt, dtype=float)
            centroid_sum = 0.0
            for j in range(len(criteria_names)):
                w_item = parsed_weights[j]
                if isinstance(w_item, tuple):
                    wl, wm, wu = w_item
                else:
                    wl = wm = wu = float(w_item)
                r_col = norm_matrix[:, j]
                s_l += wl * r_col
                s_m += wm * r_col
                s_u += wu * r_col
                centroid_sum += (wl + wm + wu) / 3.0
            if centroid_sum <= _EPS:
                raise ValueError("Weights must have a positive sum.")
            # Defuzzify using Center of Area (COA), divided by the sum of the weight centroids
            # so scores are on the same scale as with crisp weights (l, m, u keep their shape)
            fahp_scores = (s_l + s_m + s_u) / 3.0 / centroid_sum
        else:
            weights_arr = np.array(parsed_weights, dtype=float)
            w_sum = float(np.sum(weights_arr))
            if w_sum <= _EPS:
                raise ValueError("Weights must have a positive sum.")
            weights_arr = weights_arr / w_sum
            fahp_scores = norm_matrix @ weights_arr

        result = scores_df[["ID"]].copy()
        result["Fuzzy_AHP_Score"] = fahp_scores
        result["Fuzzy_AHP_Rank"] = (
            pd.Series(np.round(fahp_scores, 12), index=result.index)
            .rank(method="min", ascending=False)
            .astype(int)
        )

        return result.sort_values("Fuzzy_AHP_Rank", kind="stable")

    def derive_weights(self, pairwise_df: pd.DataFrame) -> dict[str, float]:
        """
        Derive normalized crisp criteria weights using Buckley's fuzzy geometric mean method.

        Args:
            pairwise_df: DataFrame containing a pairwise matrix in long format.
                         Columns: criterion_i, criterion_j, lower/middle/upper (or l/m/u)
                         or comparison_value for crisp judgments.

        Returns:
            dict mapping criterion name to normalized crisp weight.
        """
        w_fuzzy, crits = self._compute_buckley_fuzzy_weights(pairwise_df)
        w_l, w_m, w_u = w_fuzzy

        # Defuzzify using Center of Area (COA): M_i = (l + m + u) / 3
        w_crisp = (w_l + w_m + w_u) / 3.0

        # Normalize crisp weights
        w_sum = float(np.sum(w_crisp))
        n = len(crits)
        w_norm = w_crisp / w_sum if w_sum > _EPS else np.full(n, 1.0 / n)

        return {c: float(w_norm[i]) for i, c in enumerate(crits)}

    def derive_fuzzy_weights(self, pairwise_df: pd.DataFrame) -> dict[str, tuple[float, float, float]]:
        """
        Derive non-defuzzified fuzzy TFN weights (w_l, w_m, w_u) for each criterion.

        Args:
            pairwise_df: DataFrame containing pairwise comparisons.

        Returns:
            dict mapping criterion name to TFN tuple (w_l, w_m, w_u).
        """
        w_fuzzy, crits = self._compute_buckley_fuzzy_weights(pairwise_df)
        w_l, w_m, w_u = w_fuzzy
        return {c: (float(w_l[i]), float(w_m[i]), float(w_u[i])) for i, c in enumerate(crits)}

    def _compute_buckley_fuzzy_weights(
        self, pairwise_df: pd.DataFrame
    ) -> tuple[tuple[np.ndarray, np.ndarray, np.ndarray], list[str]]:
        """Core mathematical implementation of Buckley's fuzzy geometric mean algorithm."""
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
            raise ValueError(f"Fuzzy AHP requires at least 2 criteria, found {n}.")
        c_idx = {c: i for i, c in enumerate(crits)}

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
                raise ValueError(
                    f"Pairwise comparison at ({row['criterion_i']}, {row['criterion_j']}) contains non-finite values."
                )
            if l_val <= 0 or m_val <= 0 or u_val <= 0:
                raise ValueError(
                    f"Pairwise comparisons must be strictly positive (got l={l_val}, m={m_val}, u={u_val})."
                )
            if l_val > m_val + _EPS or m_val > u_val + _EPS:
                raise ValueError(
                    f"Invalid TFN ordering at ({row['criterion_i']}, {row['criterion_j']}): expected l <= m <= u (got {l_val}, {m_val}, {u_val})."
                )

            A_l[i, j] = l_val
            A_m[i, j] = m_val
            A_u[i, j] = u_val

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

        return (w_l, w_m, w_u), crits

    def compute_consistency(
        self,
        pairwise_df: pd.DataFrame,
        defuzz_method: str = "graded_mean",
    ) -> dict[str, float | bool]:
        """
        Calculate Saaty's Consistency Index (CI) and Consistency Ratio (CR) on a defuzzified matrix.

        Defuzzification methods for fuzzy judgments:
            - "graded_mean": (l + 4m + u) / 6 (Chen & Hsieh)
            - "triangular_mean": (l + 2m + u) / 4
            - "modal": m (middle/crisp modal value)

        Args:
            pairwise_df: DataFrame of pairwise comparisons.
            defuzz_method: "graded_mean", "triangular_mean", or "modal".

        Returns:
            dict containing lambda_max, CI, RI, CR, and is_consistent.
        """
        if pairwise_df is None or pairwise_df.empty:
            raise ValueError("pairwise_df cannot be empty.")

        crits = list(pd.concat([pairwise_df["criterion_i"], pairwise_df["criterion_j"]]).unique())
        n = len(crits)
        if n < 1:
            raise ValueError("pairwise_df cannot be empty.")
        if n <= 2:
            return {
                "lambda_max": float(n),
                "CI": 0.0,
                "RI": 0.0,
                "CR": 0.0,
                "is_consistent": True,
            }

        c_idx = {c: i for i, c in enumerate(crits)}
        mat = np.ones((n, n), dtype=float)

        l_col = "l" if "l" in pairwise_df.columns else "lower"
        m_col = "m" if "m" in pairwise_df.columns else "middle"
        u_col = "u" if "u" in pairwise_df.columns else "upper"
        has_tfn = l_col in pairwise_df.columns and m_col in pairwise_df.columns and u_col in pairwise_df.columns

        provided_pairs = set(zip(pairwise_df["criterion_i"], pairwise_df["criterion_j"]))

        for _, row in pairwise_df.iterrows():
            i, j = c_idx[row["criterion_i"]], c_idx[row["criterion_j"]]
            if has_tfn:
                l, m, u = float(row[l_col]), float(row[m_col]), float(row[u_col])
                if defuzz_method == "graded_mean":
                    crisp_val = (l + 4.0 * m + u) / 6.0
                elif defuzz_method == "triangular_mean":
                    crisp_val = (l + 2.0 * m + u) / 4.0
                elif defuzz_method == "modal":
                    crisp_val = m
                else:
                    raise ValueError(f"Unknown defuzz_method '{defuzz_method}'.")
            else:
                crisp_val = float(row["comparison_value"])

            mat[i, j] = crisp_val
            if i != j and (row["criterion_j"], row["criterion_i"]) not in provided_pairs:
                mat[j, i] = 1.0 / crisp_val

        eigenvalues = np.linalg.eigvals(mat)
        lambda_max = float(np.max(np.real(eigenvalues)))
        # Clipped at zero: lambda_max >= n in exact arithmetic, eig can return n - 2e-16
        ci = max(0.0, (lambda_max - n) / (n - 1))
        ri = SAATY_RI_TABLE.get(n, 1.49 if n > 10 else 1.45)
        cr = max(0.0, ci / ri) if ri > 0 else 0.0

        return {
            "lambda_max": lambda_max,
            "CI": ci,
            "RI": ri,
            "CR": cr,
            "is_consistent": bool(cr <= 0.10),
        }
