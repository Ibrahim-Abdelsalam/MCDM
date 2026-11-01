"""DEMATEL (Decision Making Trial and Evaluation Laboratory) MCDM structural modeling solver.

Implements Section 1 of the mathematical specification (`Methods.tex`):
1. Direct Relation Matrix construction and group decision averaging:
   Z = (1 / K) * sum_{k=1}^K Z^{(k)}, with z_{ii} = 0 and z_{ij} >= 0.
2. Normalization of Direct Relation Matrix:
   X = s * Z = Z / S_max, where S_max = max(max_i sum_j z_{ij}, max_j sum_i z_{ij})
   (or max_i sum_j z_{ij} when norm_method="max_row").
3. Total Relation Matrix computation:
   T = X * (I - X)^{-1}, with explicit singularity/conditioning checks on (I - X).
4. Row sum (D_i) and column sum (R_j) vectors:
   D_i = sum_{j=1}^n t_{ij}, R_j = sum_{i=1}^n t_{ij}.
5. Prominence (D_i + R_i), Relation (D_i - R_i), causal classification:
   - (D_i - R_i) > 0  -> "Cause (Dispatcher)"
   - (D_i - R_i) < 0  -> "Effect (Receiver)"
   - (D_i - R_i) == 0 -> "Neutral"
   and normalized prominence weights w_i = (D_i + R_i) / sum_k (D_k + R_k)
   for downstream ranking methods (TOPSIS, Fuzzy TOPSIS, VIKOR).
6. Threshold value theta = mean(T) for filtering significant influences.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
import pandas as pd

from .exceptions import DEMATELValidationError, SingularMatrixError

_EPS = 1e-12
_COND_LIMIT = 1.0 / _EPS


@dataclass(frozen=True)
class DEMATELResult:
    """Container for complete DEMATEL structural analysis outputs."""

    criteria_names: list[str]
    direct_matrix: np.ndarray
    scale_factor: float
    normalized_matrix: np.ndarray
    total_relation_matrix: np.ndarray
    d_vector: np.ndarray
    r_vector: np.ndarray
    prominence: np.ndarray
    relation: np.ndarray
    causal_group: list[str]
    weights: dict[str, float]
    threshold: float
    summary_df: pd.DataFrame


def validate_direct_relation_matrix(
    matrix: np.ndarray | pd.DataFrame | Sequence[Sequence[float]],
    criteria_names: Sequence[str] | None = None,
    *,
    strict_scale: bool = False,
    max_scale_value: float = 4.0,
) -> tuple[np.ndarray, list[str]]:
    """
    Validate a DEMATEL direct relation matrix Z.

    Requirements enforced:
    - Non-empty 2D square matrix of shape (n, n) with n >= 2.
    - Numeric, finite entries (no NaN or +/-inf).
    - Non-negative entries (z_{ij} >= 0). If strict_scale=True, enforces 0 <= z_{ij} <= max_scale_value.
    - Zero diagonal (z_{ii} == 0 within numerical tolerance).
    - At least one positive off-diagonal entry so S_max > 0.
    """
    if isinstance(matrix, pd.DataFrame):
        if matrix.empty:
            raise DEMATELValidationError("Direct relation matrix DataFrame cannot be empty.")
        inferred_names = [str(col) for col in matrix.columns]
        try:
            arr = matrix.to_numpy(dtype=float)
        except (ValueError, TypeError) as exc:
            raise DEMATELValidationError(
                "Direct relation matrix must contain only numeric values."
            ) from exc
    else:
        try:
            arr = np.asarray(matrix, dtype=float)
        except (ValueError, TypeError) as exc:
            raise DEMATELValidationError(
                "Direct relation matrix must be convertible to a numeric 2D array."
            ) from exc
        inferred_names = None

    if arr.ndim != 2:
        raise DEMATELValidationError(
            f"Direct relation matrix must be 2-dimensional, got {arr.ndim}D."
        )

    n_rows, n_cols = arr.shape
    if n_rows != n_cols:
        raise DEMATELValidationError(
            f"Direct relation matrix must be square (n x n), got shape ({n_rows}, {n_cols})."
        )
    if n_rows < 2:
        raise DEMATELValidationError(
            f"DEMATEL requires at least 2 criteria, got {n_rows}."
        )

    if not np.isfinite(arr).all():
        raise DEMATELValidationError(
            "Direct relation matrix contains NaN or infinite values."
        )

    if np.any(arr < -_EPS):
        min_val = float(np.min(arr))
        raise DEMATELValidationError(
            f"Direct relation matrix must contain non-negative values (min={min_val:.6g})."
        )
    # Clamp tiny negative floating-point noise to 0.0
    arr = np.where(np.abs(arr) <= _EPS, 0.0, arr)

    if strict_scale and np.any(arr > max_scale_value + _EPS):
        max_val = float(np.max(arr))
        raise DEMATELValidationError(
            f"Direct relation matrix values exceed maximum scale {max_scale_value} (max={max_val:.6g})."
        )

    diag = np.diag(arr)
    if np.any(np.abs(diag) > _EPS):
        raise DEMATELValidationError(
            f"Diagonal elements of the direct relation matrix must be zero (z_ii = 0), got {diag.tolist()}."
        )

    if np.all(arr <= _EPS):
        raise DEMATELValidationError(
            "Direct relation matrix cannot be all zeros; at least one positive influence is required."
        )

    if criteria_names is not None:
        names = [str(name).strip() for name in criteria_names]
        if len(names) != n_rows:
            raise DEMATELValidationError(
                f"Length of criteria_names ({len(names)}) must match matrix dimension ({n_rows})."
            )
        if any(not name for name in names) or len(set(names)) != len(names):
            raise DEMATELValidationError(
                "criteria_names must be non-empty and unique."
            )
    elif inferred_names is not None and len(set(inferred_names)) == n_rows:
        names = inferred_names
    else:
        names = [f"C{i + 1}" for i in range(n_rows)]

    return arr.copy(), names


class DEMATELSolver:
    """Solve structural criteria interdependence and derive weights using DEMATEL."""

    def __init__(self) -> None:
        """Initialize the DEMATEL solver."""

    @staticmethod
    def aggregate_direct_relation_matrices(
        expert_matrices: Sequence[np.ndarray | pd.DataFrame | Sequence[Sequence[float]]],
        criteria_names: Sequence[str] | None = None,
        *,
        strict_scale: bool = False,
    ) -> tuple[np.ndarray, list[str]]:
        """
        Step 1 (Group Decision Averaging): Combine K expert direct relation matrices.

        Formula (Methods.tex Section 1.3 Step 1):
            z_{ij} = (1 / K) * sum_{k=1}^K z_{ijk}
        """
        if not expert_matrices or len(expert_matrices) == 0:
            raise DEMATELValidationError(
                "At least one expert direct relation matrix must be provided."
            )

        validated_matrices: list[np.ndarray] = []
        resolved_names: list[str] | None = None

        for idx, mat in enumerate(expert_matrices):
            try:
                arr, names = validate_direct_relation_matrix(
                    mat,
                    criteria_names=criteria_names,
                    strict_scale=strict_scale,
                )
            except DEMATELValidationError as exc:
                raise DEMATELValidationError(
                    f"Invalid expert matrix at index {idx}: {exc}"
                ) from exc

            if resolved_names is None:
                resolved_names = names
            elif arr.shape[0] != len(resolved_names):
                raise DEMATELValidationError(
                    f"Expert matrix at index {idx} has dimension {arr.shape[0]}, "
                    f"expected {len(resolved_names)}."
                )
            validated_matrices.append(arr)

        group_matrix = np.mean(np.stack(validated_matrices, axis=0), axis=0)
        assert resolved_names is not None
        return group_matrix, resolved_names

    @staticmethod
    def normalize_matrix(
        direct_matrix: np.ndarray,
        norm_method: str = "max_row_or_col",
    ) -> tuple[np.ndarray, float]:
        """
        Step 2: Normalize the Direct Relation Matrix (X = s * Z = Z / S_max).

        Mathematical Specification Note (Methods.tex Section 1.3 Eq. 148 vs. Section 1.4 line 204):
        - Eq. 148 defines s = min(1 / max_i sum_j z_{ij}, 1 / max_j sum_i z_{ij}), i.e.,
          S_max = max(max_i sum_j z_{ij}, max_j sum_i z_{ij}) (`norm_method="max_row_or_col"`, default).
        - Section 1.4 line 204 also mentions dividing by the maximum row sum
          S_max = max_i sum_j z_{ij} (`norm_method="max_row"`).
        Both options are supported; in the worked example (Table 1), max row sum = 9 and
        max column sum = 9, so both yield S_max = 9.
        """
        row_sums = np.sum(direct_matrix, axis=1)
        col_sums = np.sum(direct_matrix, axis=0)

        method = norm_method.strip().lower()
        if method == "max_row_or_col":
            s_max = float(max(np.max(row_sums), np.max(col_sums)))
        elif method == "max_row":
            s_max = float(np.max(row_sums))
        else:
            raise DEMATELValidationError(
                f"Unknown norm_method '{norm_method}'. Expected 'max_row_or_col' or 'max_row'."
            )

        if s_max <= _EPS:
            raise DEMATELValidationError(
                "Normalization factor S_max is zero; direct relation matrix has no positive entries."
            )

        normalized = direct_matrix / s_max
        return normalized, s_max

    @staticmethod
    def compute_total_relation_matrix(normalized_matrix: np.ndarray) -> np.ndarray:
        """
        Step 3: Compute the Total Relation Matrix T = X * (I - X)^{-1}.

        Detects singular or ill-conditioned (I - X) matrices (e.g., when spectral radius >= 1
        because a row/column sum of X equals 1 on a closed cycle) and raises SingularMatrixError.
        """
        n = normalized_matrix.shape[0]
        identity = np.eye(n, dtype=float)
        i_minus_x = identity - normalized_matrix

        det_val = float(np.linalg.det(i_minus_x))
        if not np.isfinite(det_val) or abs(det_val) <= _EPS:
            raise SingularMatrixError(
                f"Matrix (I - X) is singular or non-invertible (det(I - X) = {det_val:.3e}). "
                "Ensure the normalized direct relation matrix X has spectral radius strictly < 1."
            )

        cond_val = float(np.linalg.cond(i_minus_x))
        if not np.isfinite(cond_val) or cond_val > _COND_LIMIT:
            raise SingularMatrixError(
                f"Matrix (I - X) is ill-conditioned (cond(I - X) = {cond_val:.3e}, det = {det_val:.3e})."
            )

        try:
            inv_i_minus_x = np.linalg.inv(i_minus_x)
        except np.linalg.LinAlgError as exc:
            raise SingularMatrixError(
                f"Failed to invert (I - X) during DEMATEL computation: {exc}"
            ) from exc

        total_matrix = normalized_matrix @ inv_i_minus_x
        if not np.isfinite(total_matrix).all():
            raise SingularMatrixError(
                "Total relation matrix T contains non-finite values due to near-singular (I - X)."
            )

        return total_matrix

    @staticmethod
    def compute_prominence_and_relation(
        total_relation_matrix: np.ndarray,
        criteria_names: Sequence[str] | None = None,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, list[str], dict[str, float], float, pd.DataFrame]:
        """
        Steps 4, 5 & 6: Compute D, R, Prominence (D + R), Relation (D - R), causal groups,
        derived prominence weights, threshold theta, and summary DataFrame from T.
        """
        arr = np.asarray(total_relation_matrix, dtype=float)
        if arr.ndim != 2 or arr.shape[0] != arr.shape[1] or arr.shape[0] < 2:
            raise DEMATELValidationError(
                "Total relation matrix T must be a 2D square matrix with n >= 2."
            )
        if not np.isfinite(arr).all():
            raise DEMATELValidationError(
                "Total relation matrix T contains NaN or infinite values."
            )

        n = arr.shape[0]
        if criteria_names is not None:
            names = [str(c) for c in criteria_names]
            if len(names) != n:
                raise DEMATELValidationError(
                    f"criteria_names length ({len(names)}) must match T dimension ({n})."
                )
        else:
            names = [f"C{i + 1}" for i in range(n)]

        # Step 4: D_i = sum_j t_{ij} (row sum), R_j = sum_i t_{ij} (column sum)
        d_vector = np.sum(arr, axis=1)
        r_vector = np.sum(arr, axis=0)

        # Step 5: Prominence (D + R) and Relation (D - R)
        prominence = d_vector + r_vector
        relation = d_vector - r_vector

        causal_group: list[str] = []
        for rel_val in relation:
            if rel_val > _EPS:
                causal_group.append("Cause (Dispatcher)")
            elif rel_val < -_EPS:
                causal_group.append("Effect (Receiver)")
            else:
                causal_group.append("Neutral")

        # Assumption (explicitly documented): Standard DEMATEL-to-MCDM weight derivation
        # normalizes Prominence (D_i + R_i) so weights are non-negative and sum to 1.0.
        prominence_sum = float(np.sum(prominence))
        if prominence_sum > _EPS:
            norm_weights = prominence / prominence_sum
        else:
            norm_weights = np.full(n, 1.0 / n, dtype=float)

        weights_dict = {name: float(w) for name, w in zip(names, norm_weights)}

        # Step 6: Threshold theta = mean of all entries in T
        threshold = float(np.mean(arr))

        ranks = (
            pd.Series(np.round(prominence, 12))
            .rank(method="min", ascending=False)
            .astype(int)
            .to_numpy()
        )

        summary_df = pd.DataFrame(
            {
                "Criterion": names,
                "D": d_vector,
                "R": r_vector,
                "D_plus_R": prominence,
                "D_minus_R": relation,
                "Rank": ranks,
                "Causal_Group": causal_group,
                "Weight": norm_weights,
            }
        )

        return (
            d_vector,
            r_vector,
            prominence,
            relation,
            causal_group,
            weights_dict,
            threshold,
            summary_df,
        )

    def analyze(
        self,
        direct_matrix: np.ndarray | pd.DataFrame | Sequence[Sequence[float]] | Sequence[np.ndarray | pd.DataFrame],
        criteria_names: Sequence[str] | None = None,
        *,
        is_group: bool = False,
        norm_method: str = "max_row_or_col",
        strict_scale: bool = False,
    ) -> DEMATELResult:
        """
        Execute the full DEMATEL pipeline from direct relation matrix (or K expert matrices).

        Args:
            direct_matrix: A single (n x n) matrix Z, or a sequence of K expert matrices if is_group=True.
            criteria_names: Optional ordered list of criterion names.
            is_group: If True, treats direct_matrix as a collection of K expert matrices and averages them.
            norm_method: "max_row_or_col" (Eq. 148, default) or "max_row" (line 204).
            strict_scale: If True, enforces 0 <= z_{ij} <= 4.

        Returns:
            DEMATELResult with X, T, D, R, D+R, D-R, causal classifications, weights, and summary_df.
        """
        if is_group:
            z_matrix, names = self.aggregate_direct_relation_matrices(
                direct_matrix,  # type: ignore[arg-type]
                criteria_names=criteria_names,
                strict_scale=strict_scale,
            )
        else:
            z_matrix, names = validate_direct_relation_matrix(
                direct_matrix,  # type: ignore[arg-type]
                criteria_names=criteria_names,
                strict_scale=strict_scale,
            )

        x_matrix, s_max = self.normalize_matrix(z_matrix, norm_method=norm_method)
        t_matrix = self.compute_total_relation_matrix(x_matrix)
        (
            d_vec,
            r_vec,
            prominence,
            relation,
            causal_group,
            weights,
            threshold,
            summary_df,
        ) = self.compute_prominence_and_relation(t_matrix, criteria_names=names)

        return DEMATELResult(
            criteria_names=names,
            direct_matrix=z_matrix,
            scale_factor=s_max,
            normalized_matrix=x_matrix,
            total_relation_matrix=t_matrix,
            d_vector=d_vec,
            r_vector=r_vec,
            prominence=prominence,
            relation=relation,
            causal_group=causal_group,
            weights=weights,
            threshold=threshold,
            summary_df=summary_df,
        )

    def derive_weights(
        self,
        direct_matrix: np.ndarray | pd.DataFrame | Sequence[Sequence[float]],
        criteria_names: Sequence[str] | None = None,
        *,
        norm_method: str = "max_row_or_col",
    ) -> dict[str, float]:
        """Convenience method returning normalized prominence weights {criterion: w_i}."""
        return self.analyze(
            direct_matrix,
            criteria_names=criteria_names,
            norm_method=norm_method,
        ).weights
