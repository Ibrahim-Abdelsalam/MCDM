"""AHP (Analytic Hierarchy Process) criteria weighting with Saaty's principal eigenvector method.

AHP only weights criteria here: A w = lambda_max w, with w normalized to sum to 1, plus the
consistency check CI = (lambda_max - n) / (n - 1) and CR = CI / RI. Alternatives are ranked
downstream by TOPSIS and VIKOR using the final weights.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
import pandas as pd

_EPS = 1e-12

CR_THRESHOLD = 0.10

SAATY_MAX = 9.0

# Allowance for rounded reciprocals: 0.3333 * 3 and 0.111 * 9 pass, 0.14 * 7 does not
RECIPROCAL_TOLERANCE = 0.01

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
    11: 1.51,
    12: 1.48,
    13: 1.56,
    14: 1.57,
    15: 1.59,
}


def random_index(n: int) -> float:
    """Saaty's Random Index for n criteria."""
    if n not in SAATY_RI_TABLE:
        raise ValueError(f"No Random Index is published for {n} criteria; the table covers up to {max(SAATY_RI_TABLE)}.")
    return SAATY_RI_TABLE[n]


def is_on_saaty_scale(value: float) -> bool:
    """True from 1/9 to 9, which includes rounded reciprocals and non-integer combined judgments."""
    return max(value, 1.0 / value) <= SAATY_MAX * (1.0 + RECIPROCAL_TOLERANCE)


def are_reciprocal(a: float, b: float) -> bool:
    """True when b is 1/a, allowing for a rounded reciprocal."""
    return abs(a * b - 1.0) <= RECIPROCAL_TOLERANCE + _EPS


def round_to_saaty_scale(matrix: np.ndarray | Sequence[Sequence[float]]) -> np.ndarray:
    """
    Snap each judgment above the diagonal to the nearest crisp Saaty value: a whole number 1-9,
    or 1/2 to 1/9 below 1 (by rounding 1/a_ij, so a_ij and a_ji round to each other's reciprocal).
    Halves round up. The lower triangle becomes the exact reciprocal and the diagonal 1.
    """
    mat = np.asarray(matrix, dtype=float)
    if mat.ndim != 2 or mat.shape[0] != mat.shape[1]:
        raise ValueError(f"Pairwise matrix must be square 2D, got shape {mat.shape}.")
    if not np.isfinite(mat).all() or (mat <= 0).any():
        raise ValueError("Pairwise matrix must contain finite, strictly positive values.")
    n = mat.shape[0]
    rounded = np.ones((n, n), dtype=float)
    for i in range(n):
        for j in range(i + 1, n):
            value = mat[i, j]
            k = int(np.clip(np.floor(max(value, 1.0 / value) + 0.5), 1, SAATY_MAX))
            rounded[i, j] = float(k) if value >= 1.0 else 1.0 / k
            rounded[j, i] = 1.0 / rounded[i, j]
    return rounded


def validate_pairwise_matrix(matrix: np.ndarray, criteria: Sequence[str]) -> None:
    """Reject a matrix that is not a reciprocal set of judgments on Saaty's scale."""
    if len(set(criteria)) != len(criteria):
        raise ValueError(f"Criteria names must be unique, got {list(criteria)}.")
    if not np.isfinite(matrix).all() or (matrix <= 0).any():
        raise ValueError("Pairwise matrix must contain finite, strictly positive values.")

    n = matrix.shape[0]
    for i in range(n):
        if abs(matrix[i, i] - 1.0) > 1e-9:
            raise ValueError(f"The diagonal must be 1, got {matrix[i, i]} at {criteria[i]}.")
        for j in range(n):
            if i != j and not is_on_saaty_scale(matrix[i, j]):
                raise ValueError(f"Judgment at ({criteria[i]}, {criteria[j]}) must be on Saaty's scale from 1/9 to 9 (got {matrix[i, j]}).")
        for j in range(i + 1, n):
            if not are_reciprocal(matrix[i, j], matrix[j, i]):
                raise ValueError(
                    f"Judgments at ({criteria[i]}, {criteria[j]}) and ({criteria[j]}, {criteria[i]}) must be reciprocal "
                    f"(got {matrix[i, j]} and {matrix[j, i]})."
                )


@dataclass(frozen=True)
class AHPResult:
    """Criteria weights and consistency metrics of one pairwise comparison matrix."""

    criteria_names: list[str]
    pairwise_matrix: np.ndarray
    weights: dict[str, float]
    lambda_max: float
    ci: float
    ri: float
    cr: float
    is_consistent: bool


class AHPSolver:
    """Derive criteria weights and Saaty consistency metrics from pairwise comparisons."""

    def __init__(self) -> None:
        """Initialize the AHP solver."""

    def analyze(
        self,
        pairwise_input: pd.DataFrame | np.ndarray,
        criteria_names: Sequence[str] | None = None,
    ) -> AHPResult:
        """
        Compute principal eigenvector weights and the consistency check for a pairwise matrix.

        Args:
            pairwise_input: Square matrix (numpy array or DataFrame) OR long-format DataFrame
                with columns [criterion_i, criterion_j, comparison_value].
            criteria_names: Optional criteria names when passing a raw 2D numpy array.

        Returns:
            AHPResult with weights, lambda_max, CI, RI, CR and is_consistent (False when CR > 0.10).
        """
        mat, crits = self._resolve_matrix(pairwise_input, criteria_names)
        weights, lambda_max = self._principal_eigenvector(mat)
        consistency = self._consistency_metrics(lambda_max, mat.shape[0])
        return AHPResult(
            criteria_names=crits,
            pairwise_matrix=mat,
            weights={c: float(weights[i]) for i, c in enumerate(crits)},
            lambda_max=consistency["lambda_max"],
            ci=consistency["CI"],
            ri=consistency["RI"],
            cr=consistency["CR"],
            is_consistent=consistency["is_consistent"],
        )

    def derive_weights(
        self,
        pairwise_input: pd.DataFrame | np.ndarray,
        criteria_names: Sequence[str] | None = None,
    ) -> dict[str, float]:
        """Return the principal eigenvector weights {criterion: w_i}, normalized to sum to 1."""
        return self.analyze(pairwise_input, criteria_names).weights

    def compute_consistency(
        self,
        pairwise_input: pd.DataFrame | np.ndarray,
    ) -> dict[str, float | bool]:
        """
        Calculate Saaty's Consistency Index (CI) and Consistency Ratio (CR).

        Returns:
            dict containing:
                - lambda_max: float (principal eigenvalue)
                - CI: float (Consistency Index, clipped at 0)
                - RI: float (Random Index)
                - CR: float (Consistency Ratio, clipped at 0)
                - is_consistent: bool (True if CR <= 0.10)
        """
        mat, _ = self._resolve_matrix(pairwise_input, None)
        _, lambda_max = self._principal_eigenvector(mat)
        return self._consistency_metrics(lambda_max, mat.shape[0])

    @staticmethod
    def aggregate_expert_matrices(matrices: Sequence[np.ndarray]) -> np.ndarray:
        """
        Combine K experts' judgments into one reciprocal matrix (aggregation of individual
        judgments): a_ij = (prod_k a_ij^(k))^(1/K) for i < j, and a_ji = 1 / a_ij.

        This only combines experts; the weights of the result still come from the eigenvector.
        """
        if len(matrices) == 0:
            raise ValueError("At least one expert matrix must be provided.")
        stack = np.stack([np.asarray(m, dtype=float) for m in matrices], axis=0)
        if stack.ndim != 3 or stack.shape[1] != stack.shape[2]:
            raise ValueError(f"Expert matrices must be square and of equal size, got shape {stack.shape}.")
        if not np.isfinite(stack).all() or (stack <= 0).any():
            raise ValueError("Expert matrices must contain finite, strictly positive values.")

        n = stack.shape[1]
        for matrix in stack:
            validate_pairwise_matrix(matrix, [f"C{i + 1}" for i in range(n)])

        aggregated = np.exp(np.mean(np.log(stack), axis=0))
        for i in range(n):
            aggregated[i, i] = 1.0
            for j in range(i + 1, n):
                aggregated[j, i] = 1.0 / aggregated[i, j]
        return aggregated

    @staticmethod
    def _resolve_matrix(
        pairwise_input: pd.DataFrame | np.ndarray,
        criteria_names: Sequence[str] | None,
    ) -> tuple[np.ndarray, list[str]]:
        """Build the square matrix and criteria names from any supported input format."""
        if isinstance(pairwise_input, pd.DataFrame):
            if pairwise_input.empty:
                raise ValueError("pairwise_df cannot be empty.")

            is_long = "criterion_i" in pairwise_input.columns and "criterion_j" in pairwise_input.columns
            if is_long:
                if "comparison_value" not in pairwise_input.columns:
                    raise ValueError("pairwise_df must contain 'comparison_value'; use FuzzyAHPSolver for fuzzy judgments.")

                repeated = pairwise_input[pairwise_input.duplicated(["criterion_i", "criterion_j"])]
                if not repeated.empty:
                    first = repeated.iloc[0]
                    raise ValueError(f"Duplicate judgment for ({first['criterion_i']}, {first['criterion_j']}).")

                crits = list(pd.concat([pairwise_input["criterion_i"], pairwise_input["criterion_j"]]).unique())
                c_idx = {c: i for i, c in enumerate(crits)}
                provided_pairs = set(zip(pairwise_input["criterion_i"], pairwise_input["criterion_j"]))

                missing = [
                    (a, b)
                    for i, a in enumerate(crits)
                    for b in crits[i + 1:]
                    if (a, b) not in provided_pairs and (b, a) not in provided_pairs
                ]
                if missing:
                    raise ValueError(f"{len(missing)} pairwise judgment(s) are missing, for example {missing[0]}.")

                mat = np.ones((len(crits), len(crits)), dtype=float)
                for _, row in pairwise_input.iterrows():
                    i, j = c_idx[row["criterion_i"]], c_idx[row["criterion_j"]]
                    comp = float(row["comparison_value"])
                    if not np.isfinite(comp) or comp <= 0:
                        raise ValueError(f"Pairwise comparison at ({row['criterion_i']}, {row['criterion_j']}) must be finite and > 0.")
                    mat[i, j] = comp
                    if i != j and (row["criterion_j"], row["criterion_i"]) not in provided_pairs:
                        mat[j, i] = 1.0 / comp
            else:
                if pairwise_input.shape[0] != pairwise_input.shape[1] or not pd.api.types.is_numeric_dtype(pairwise_input.dtypes.iloc[0]):
                    raise ValueError("pairwise_df must contain 'criterion_i' and 'criterion_j' columns or be a square matrix.")
                crits = list(pairwise_input.columns)
                rows = pairwise_input
                if not isinstance(pairwise_input.index, pd.RangeIndex):
                    # Named rows may be in another order than the columns
                    if sorted(map(str, pairwise_input.index)) != sorted(map(str, crits)):
                        raise ValueError("The row labels of a square pairwise_df must match its column names.")
                    if len(set(crits)) != len(crits):
                        raise ValueError(f"Criteria names must be unique, got {crits}.")
                    rows = pairwise_input.loc[crits]
                mat = rows.to_numpy(dtype=float)
        else:
            mat = np.asarray(pairwise_input, dtype=float)
            if mat.ndim != 2:
                raise ValueError(f"Pairwise matrix must be square 2D, got shape {mat.shape}.")
            crits = list(criteria_names) if criteria_names is not None else [f"C{i+1}" for i in range(mat.shape[0])]

        if mat.ndim != 2 or mat.shape[0] != mat.shape[1]:
            raise ValueError(f"Pairwise matrix must be square 2D, got shape {mat.shape}.")
        if mat.shape[0] < 2:
            raise ValueError(f"AHP requires at least 2 criteria, found {mat.shape[0]}.")
        if len(crits) != mat.shape[0]:
            raise ValueError(f"criteria_names length ({len(crits)}) must match matrix dimension ({mat.shape[0]}).")
        validate_pairwise_matrix(mat, crits)
        return mat, crits

    @staticmethod
    def _principal_eigenvector(mat: np.ndarray) -> tuple[np.ndarray, float]:
        """Solve A w = lambda_max w and normalize the principal eigenvector to sum to 1."""
        eigenvalues, eigenvectors = np.linalg.eig(mat)
        max_idx = int(np.argmax(np.real(eigenvalues)))
        principal_ev = np.real(eigenvectors[:, max_idx])

        if np.sum(principal_ev) < 0:
            principal_ev = -principal_ev

        w_sum = float(np.sum(principal_ev))
        if w_sum <= _EPS:
            raise ValueError("Computed eigenvector has non-positive sum.")

        return principal_ev / w_sum, float(np.real(eigenvalues[max_idx]))

    @staticmethod
    def _consistency_metrics(lambda_max: float, n: int) -> dict[str, float | bool]:
        """CI and CR for a principal eigenvalue; both clipped at zero against eig round-off."""
        if n <= 2:
            return {
                "lambda_max": float(n),
                "CI": 0.0,
                "RI": 0.0,
                "CR": 0.0,
                "is_consistent": True,
            }

        ci = max(0.0, (lambda_max - n) / (n - 1))
        ri = random_index(n)
        cr = max(0.0, ci / ri) if ri > 0 else 0.0

        return {
            "lambda_max": lambda_max,
            "CI": ci,
            "RI": ri,
            "CR": cr,
            "is_consistent": bool(cr <= CR_THRESHOLD),
        }


__all__ = [
    "AHPResult",
    "AHPSolver",
    "CR_THRESHOLD",
    "RECIPROCAL_TOLERANCE",
    "SAATY_MAX",
    "SAATY_RI_TABLE",
    "are_reciprocal",
    "is_on_saaty_scale",
    "random_index",
    "round_to_saaty_scale",
    "validate_pairwise_matrix",
]
