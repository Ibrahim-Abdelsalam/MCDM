"""Fuzzy AHP (FAHP) criteria weighting using Buckley's Geometric Mean method.

Runs after crisp AHP: the same pairwise matrix is fuzzified into triangular fuzzy numbers to
account for uncertainty in the judgments, and the fuzzy weights are defuzzified (centroid) and
normalized into the final criteria weights. Alternatives are ranked downstream by TOPSIS and VIKOR.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
import pandas as pd

from .ahp import CR_THRESHOLD, SAATY_RI_TABLE, AHPResult

_EPS = 1e-12

SAATY_MAX = 9.0


def fuzzify_judgment(value: float, spread: float = 1.0) -> tuple[float, float, float]:
    """
    Fuzzify a Saaty judgment into a triangular fuzzy number (l, m, u).

    - k >= 1 + spread: (k - spread, k, k + spread), with u limited to 9.
    - k = 1 (equal importance): (1 / (1 + spread), 1, 1 + spread), which is its own reciprocal.
    - 1 < k < 1 + spread: l moves linearly from 1 / (1 + spread) up to 1.
    - k < 1 (a reciprocal judgment): (1/u, 1/m, 1/l) of the fuzzified 1/k.

    A spread of 0 returns the crisp judgment (k, k, k).
    """
    val = float(value)
    if not np.isfinite(val) or val <= 0:
        raise ValueError(f"Pairwise judgment must be finite and > 0 (got {value}).")
    if not np.isfinite(spread) or spread < 0:
        raise ValueError(f"Fuzzification spread must be finite and >= 0 (got {spread}).")
    if spread == 0:
        return (val, val, val)
    if val < 1.0:
        l, m, u = fuzzify_judgment(1.0 / val, spread)
        return (1.0 / u, 1.0 / m, 1.0 / l)

    equal_lower = 1.0 / (1.0 + spread)
    if val < 1.0 + spread:
        lower = equal_lower + (1.0 - equal_lower) * (val - 1.0) / spread
    else:
        lower = val - spread
    upper = max(val, min(SAATY_MAX, val + spread))
    return (lower, val, upper)


def fuzzify_matrix(
    matrix: np.ndarray,
    criteria_names: Sequence[str],
    spread: float = 1.0,
) -> pd.DataFrame:
    """
    Fuzzify a crisp pairwise matrix into long-format TFN rows (one row per pair, i < j).

    Reciprocals (1/u, 1/m, 1/l) for the lower triangle follow from these rows in Buckley's method.
    """
    mat = np.asarray(matrix, dtype=float)
    if mat.ndim != 2 or mat.shape[0] != mat.shape[1]:
        raise ValueError(f"Pairwise matrix must be square 2D, got shape {mat.shape}.")
    n = mat.shape[0]
    if len(criteria_names) != n:
        raise ValueError(f"criteria_names length ({len(criteria_names)}) must match matrix dimension ({n}).")

    rows = []
    for i in range(n):
        for j in range(i + 1, n):
            l, m, u = fuzzify_judgment(mat[i, j], spread)
            rows.append({"criterion_i": criteria_names[i], "criterion_j": criteria_names[j], "l": l, "m": m, "u": u})
    return pd.DataFrame(rows)


def _tfn_columns(pairwise_df: pd.DataFrame) -> tuple[str, str, str]:
    """Return the (l, m, u) column names, or raise when the frame has no fuzzy judgments."""
    l_col = "l" if "l" in pairwise_df.columns else "lower"
    m_col = "m" if "m" in pairwise_df.columns else "middle"
    u_col = "u" if "u" in pairwise_df.columns else "upper"
    if not all(col in pairwise_df.columns for col in (l_col, m_col, u_col)):
        raise ValueError("pairwise_df must contain TFN columns (l, m, u); fuzzify crisp judgments with fuzzify_matrix.")
    return l_col, m_col, u_col


@dataclass(frozen=True)
class FuzzyAHPResult:
    """Uncertainty-adjusted criteria weights, reported next to the crisp AHP weights."""

    criteria_names: list[str]
    fuzzy_pairwise: pd.DataFrame
    fuzzy_weights: dict[str, tuple[float, float, float]]
    weights: dict[str, float]
    criteria_ranks: dict[str, int]
    ahp_weights: dict[str, float]
    comparison_df: pd.DataFrame


class FuzzyAHPSolver:
    """Fuzzy Analytic Hierarchy Process solver using Buckley's geometric mean method."""

    def __init__(self) -> None:
        """Initialize Fuzzy AHP solver."""

    def analyze(self, ahp_result: AHPResult, spread: float = 1.0) -> FuzzyAHPResult:
        """
        Fuzzify the matrix of a crisp AHP run and derive the final criteria weights.

        Args:
            ahp_result: Output of AHPSolver.analyze; its stored matrix is the one fuzzified.
            spread: Half-width of the fuzzy judgments on the Saaty scale (default 1.0).

        Returns:
            FuzzyAHPResult with TFN weights, final (defuzzified, normalized) weights, the criteria
            ranked by final weight, and comparison_df showing the shift from the crisp AHP weights.
        """
        crits = list(ahp_result.criteria_names)
        fuzzy_pairwise = fuzzify_matrix(ahp_result.pairwise_matrix, crits, spread)
        fuzzy_weights = self.derive_fuzzy_weights(fuzzy_pairwise)
        final_weights = self.derive_weights(fuzzy_pairwise)

        comparison_df = pd.DataFrame(
            {
                "Criterion": crits,
                "AHP_Weight": [ahp_result.weights[c] for c in crits],
                "Fuzzy_L": [fuzzy_weights[c][0] for c in crits],
                "Fuzzy_M": [fuzzy_weights[c][1] for c in crits],
                "Fuzzy_U": [fuzzy_weights[c][2] for c in crits],
                "Fuzzy_Weight": [final_weights[c] for c in crits],
            }
        )
        comparison_df["Shift"] = comparison_df["Fuzzy_Weight"] - comparison_df["AHP_Weight"]
        comparison_df["Rank"] = (
            comparison_df["Fuzzy_Weight"].round(12).rank(method="min", ascending=False).astype(int)
        )
        comparison_df = comparison_df.sort_values("Rank", kind="stable").reset_index(drop=True)

        return FuzzyAHPResult(
            criteria_names=crits,
            fuzzy_pairwise=fuzzy_pairwise,
            fuzzy_weights=fuzzy_weights,
            weights=final_weights,
            criteria_ranks={r.Criterion: int(r.Rank) for r in comparison_df.itertuples()},
            ahp_weights=dict(ahp_result.weights),
            comparison_df=comparison_df,
        )

    def derive_weights(self, pairwise_df: pd.DataFrame) -> dict[str, float]:
        """
        Derive normalized crisp criteria weights using Buckley's fuzzy geometric mean method.

        Args:
            pairwise_df: DataFrame containing a pairwise matrix in long format.
                         Columns: criterion_i, criterion_j, lower/middle/upper (or l/m/u).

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

        l_col, m_col, u_col = _tfn_columns(pairwise_df)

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
            l_val, m_val, u_val = float(row[l_col]), float(row[m_col]), float(row[u_col])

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
            pairwise_df: DataFrame of fuzzy pairwise comparisons.
            defuzz_method: "graded_mean", "triangular_mean", or "modal".

        Returns:
            dict containing lambda_max, CI, RI, CR, and is_consistent.
        """
        if pairwise_df is None or pairwise_df.empty:
            raise ValueError("pairwise_df cannot be empty.")

        l_col, m_col, u_col = _tfn_columns(pairwise_df)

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

        provided_pairs = set(zip(pairwise_df["criterion_i"], pairwise_df["criterion_j"]))

        for _, row in pairwise_df.iterrows():
            i, j = c_idx[row["criterion_i"]], c_idx[row["criterion_j"]]
            l, m, u = float(row[l_col]), float(row[m_col]), float(row[u_col])
            if defuzz_method == "graded_mean":
                crisp_val = (l + 4.0 * m + u) / 6.0
            elif defuzz_method == "triangular_mean":
                crisp_val = (l + 2.0 * m + u) / 4.0
            elif defuzz_method == "modal":
                crisp_val = m
            else:
                raise ValueError(f"Unknown defuzz_method '{defuzz_method}'.")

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
            "is_consistent": bool(cr <= CR_THRESHOLD),
        }
