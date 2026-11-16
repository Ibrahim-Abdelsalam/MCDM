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

from .ahp import (
    AHPResult,
    AHPSolver,
    are_reciprocal,
    is_on_saaty_scale,
    validate_pairwise_matrix,
)

_EPS = 1e-12

DEFAULT_TFN_DELTA = 1.0

_SCALE_K = np.arange(1.0, 10.0)

_DEFUZZIFIERS = {
    "graded_mean": lambda l, m, u: (l + 4.0 * m + u) / 6.0,
    "triangular_mean": lambda l, m, u: (l + 2.0 * m + u) / 4.0,
    "modal": lambda l, m, u: m,
}


def fuzzify_judgment(value: float, tfn_delta: float = DEFAULT_TFN_DELTA) -> tuple[float, float, float]:
    """
    Fuzzify a Saaty judgment into a triangular fuzzy number (l, m, u).

    - k = 1 (equal importance): (1, 1, 1).
    - k = 2..8: (k - tfn_delta, k, k + tfn_delta), limited to 1-9.
    - k = 9 (extreme importance): (9, 9, 9).
    - k between two scale values (a combined judgment): l and u are interpolated linearly.
    - k < 1 (a reciprocal judgment): (1/u, 1/m, 1/l) of the fuzzified 1/k.
    """
    val = float(value)
    if not np.isfinite(val) or val <= 0:
        raise ValueError(f"Pairwise judgment must be finite and > 0 (got {value}).")
    if not np.isfinite(tfn_delta) or tfn_delta < 0:
        raise ValueError(f"tfn_delta must be finite and >= 0 (got {tfn_delta}).")
    if not is_on_saaty_scale(val):
        raise ValueError(f"Pairwise judgment must be on Saaty's scale from 1/9 to 9 (got {value}).")
    if val < 1.0:
        l, m, u = fuzzify_judgment(1.0 / val, tfn_delta)
        return (1.0 / u, 1.0 / m, 1.0 / l)

    scale_l = [k if k in (1.0, 9.0) else max(1.0, k - tfn_delta) for k in _SCALE_K]
    scale_u = [k if k in (1.0, 9.0) else min(9.0, k + tfn_delta) for k in _SCALE_K]
    # Stored reciprocals are rounded, so 1/0.1111 lands just above 9: keep l <= m <= u
    lower = min(val, float(np.interp(val, _SCALE_K, scale_l)))
    upper = max(val, float(np.interp(val, _SCALE_K, scale_u)))
    return (lower, val, upper)


def fuzzify_matrix(
    matrix: np.ndarray,
    criteria_names: Sequence[str],
    tfn_delta: float = DEFAULT_TFN_DELTA,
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
    validate_pairwise_matrix(mat, criteria_names)

    rows = []
    for i in range(n):
        for j in range(i + 1, n):
            l, m, u = fuzzify_judgment(mat[i, j], tfn_delta)
            rows.append({"criterion_i": criteria_names[i], "criterion_j": criteria_names[j], "l": l, "m": m, "u": u})
    return pd.DataFrame(rows)


def aggregate_expert_tfns(
    matrices: Sequence[np.ndarray],
    criteria_names: Sequence[str],
    tfn_delta: float = DEFAULT_TFN_DELTA,
) -> pd.DataFrame:
    """
    Fuzzify each expert's judgments and combine them with the geometric mean of their TFNs:
    (prod l^(k))^(1/K), (prod m^(k))^(1/K), (prod u^(k))^(1/K), one row per pair (i < j).
    """
    if len(matrices) == 0:
        raise ValueError("At least one expert matrix must be provided.")

    expert_rows = [fuzzify_matrix(matrix, criteria_names, tfn_delta) for matrix in matrices]
    combined = expert_rows[0][["criterion_i", "criterion_j"]].copy()
    for column in ("l", "m", "u"):
        values = np.stack([rows[column].to_numpy(dtype=float) for rows in expert_rows])
        combined[column] = np.exp(np.mean(np.log(values), axis=0))
    return combined


def _tfn_matrices(pairwise_df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[str]]:
    """Build the l, m and u matrices from long-format TFNs, rejecting incomplete or contradictory judgments."""
    if pairwise_df is None or pairwise_df.empty:
        raise ValueError("pairwise_df cannot be empty.")
    if "criterion_i" not in pairwise_df.columns or "criterion_j" not in pairwise_df.columns:
        raise ValueError("pairwise_df must contain 'criterion_i' and 'criterion_j' columns.")

    l_col, m_col, u_col = _tfn_columns(pairwise_df)

    repeated = pairwise_df[pairwise_df.duplicated(["criterion_i", "criterion_j"])]
    if not repeated.empty:
        first = repeated.iloc[0]
        raise ValueError(f"Duplicate judgment for ({first['criterion_i']}, {first['criterion_j']}).")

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
        if i == j:
            if not np.allclose([l_val, m_val, u_val], 1.0):
                raise ValueError(f"The diagonal must be (1, 1, 1), got ({l_val}, {m_val}, {u_val}) at {row['criterion_i']}.")
            continue
        if not (is_on_saaty_scale(l_val) and is_on_saaty_scale(u_val)):
            raise ValueError(
                f"Judgment at ({row['criterion_i']}, {row['criterion_j']}) must be on Saaty's scale from 1/9 to 9 (got {l_val}, {m_val}, {u_val})."
            )

        A_l[i, j] = l_val
        A_m[i, j] = m_val
        A_u[i, j] = u_val

        if (row["criterion_j"], row["criterion_i"]) not in provided_pairs:
            A_l[j, i] = 1.0 / u_val
            A_m[j, i] = 1.0 / m_val
            A_u[j, i] = 1.0 / l_val

    for i, a in enumerate(crits):
        for j in range(i + 1, n):
            b = crits[j]
            if (a, b) not in provided_pairs and (b, a) not in provided_pairs:
                raise ValueError(f"Pairwise judgment for ({a}, {b}) is missing.")
            if not (are_reciprocal(A_l[i, j], A_u[j, i]) and are_reciprocal(A_m[i, j], A_m[j, i]) and are_reciprocal(A_u[i, j], A_l[j, i])):
                raise ValueError(
                    f"Judgments at ({a}, {b}) and ({b}, {a}) must be reciprocal: (l, m, u) and (1/u, 1/m, 1/l)."
                )

    return A_l, A_m, A_u, crits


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

    def analyze(
        self,
        ahp_result: AHPResult,
        tfn_delta: float = DEFAULT_TFN_DELTA,
        expert_matrices: Sequence[np.ndarray] | None = None,
    ) -> FuzzyAHPResult:
        """
        Fuzzify the judgments of a crisp AHP run and derive the final criteria weights.

        Args:
            ahp_result: Output of AHPSolver.analyze; its stored matrix is the one fuzzified.
            tfn_delta: Spread of the TFNs for judgments 2-8 (default 1, the Methods.tex scale).
            expert_matrices: When ahp_result combines several experts, their own matrices in the
                same criteria order. Each is fuzzified and the TFNs are combined by geometric mean.

        Returns:
            FuzzyAHPResult with TFN weights, final (defuzzified, normalized) weights, the criteria
            ranked by final weight, and comparison_df showing the shift from the crisp AHP weights:
            Method_Shift (eigenvector to geometric mean) + Fuzzy_Shift (geometric mean to fuzzy) = Shift.
        """
        crits = list(ahp_result.criteria_names)
        if expert_matrices is None:
            fuzzy_pairwise = fuzzify_matrix(ahp_result.pairwise_matrix, crits, tfn_delta)
        else:
            fuzzy_pairwise = aggregate_expert_tfns(expert_matrices, crits, tfn_delta)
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
        # The middle fuzzy weight is the plain geometric mean of the judgments, which splits the shift in two
        comparison_df["GM_Weight"] = comparison_df["Fuzzy_M"]
        comparison_df["Method_Shift"] = comparison_df["GM_Weight"] - comparison_df["AHP_Weight"]
        comparison_df["Fuzzy_Shift"] = comparison_df["Fuzzy_Weight"] - comparison_df["GM_Weight"]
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
        A_l, A_m, A_u, crits = _tfn_matrices(pairwise_df)
        n = len(crits)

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
        defuzz_method: str = "modal",
    ) -> dict[str, float | bool]:
        """
        Calculate Saaty's Consistency Index (CI) and Consistency Ratio (CR) on a defuzzified matrix.

        Each pair is defuzzified once, in the direction with m >= 1, and its reciprocal follows,
        so the result does not depend on how a pair is stored.

        Defuzzification methods for fuzzy judgments:
            - "modal": m, which gives the CR of the crisp judgments (default)
            - "graded_mean": (l + 4m + u) / 6 (Chen & Hsieh)
            - "triangular_mean": (l + 2m + u) / 4

        Args:
            pairwise_df: DataFrame of fuzzy pairwise comparisons.
            defuzz_method: "modal", "graded_mean", or "triangular_mean".

        Returns:
            dict containing lambda_max, CI, RI, CR, and is_consistent.
        """
        if defuzz_method not in _DEFUZZIFIERS:
            raise ValueError(f"Unknown defuzz_method '{defuzz_method}'.")
        defuzzify = _DEFUZZIFIERS[defuzz_method]

        A_l, A_m, A_u, crits = _tfn_matrices(pairwise_df)
        n = len(crits)

        mat = np.ones((n, n), dtype=float)
        for i in range(n):
            for j in range(i + 1, n):
                a, b = (i, j) if A_m[i, j] >= 1.0 else (j, i)
                crisp_val = defuzzify(A_l[a, b], A_m[a, b], A_u[a, b])
                mat[a, b] = crisp_val
                mat[b, a] = 1.0 / crisp_val

        lambda_max = float(np.max(np.real(np.linalg.eigvals(mat))))
        return AHPSolver._consistency_metrics(lambda_max, n)


@dataclass(frozen=True)
class ExpertPanelWeights:
    """Each expert's own AHP and Fuzzy AHP run on their own matrix, and the plain average of their weights."""

    criteria_names: list[str]
    experts: list[tuple[AHPResult, FuzzyAHPResult]]
    crisp_average: dict[str, float]
    fuzzy_average: dict[str, float]


def average_expert_weights(
    matrices: Sequence[np.ndarray],
    criteria_names: Sequence[str],
    tfn_delta: float = DEFAULT_TFN_DELTA,
) -> ExpertPanelWeights:
    """
    Calculate the weights of every expert from their own pairwise matrix, then average them:
    w_c = (1/K) * sum_k w_c^(k), for the crisp AHP weights and for the final Fuzzy AHP weights.

    The judgments are never merged into one matrix, so every expert keeps their own CR. Each
    expert's weights sum to 1, so their average does too.
    """
    if len(matrices) == 0:
        raise ValueError("At least one expert matrix must be provided.")
    crits = list(criteria_names)
    ahp_solver, fuzzy_solver = AHPSolver(), FuzzyAHPSolver()
    experts = []
    for matrix in matrices:
        ahp_result = ahp_solver.analyze(np.asarray(matrix, dtype=float), crits)
        experts.append((ahp_result, fuzzy_solver.analyze(ahp_result, tfn_delta)))
    return ExpertPanelWeights(
        criteria_names=crits,
        experts=experts,
        crisp_average={c: float(np.mean([a.weights[c] for a, _ in experts])) for c in crits},
        fuzzy_average={c: float(np.mean([f.weights[c] for _, f in experts])) for c in crits},
    )
