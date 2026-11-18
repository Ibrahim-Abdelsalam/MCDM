"""Fuzzy TOPSIS (Fuzzy Technique for Order of Preference by Similarity to Ideal Solution) solver.

This module implements the Fuzzy TOPSIS methodology for multi-criteria decision making
with group decision making, linguistic variables, and Chen's Vertex Distance method,
as formulated by Chen (2000) and explained in Manoj Mathew's tutorial.

Mathematical Pipeline:
----------------------
1. 5-Point Linguistic Scale & Group Decision Making Aggregation:
   Linguistic terms are converted to Triangular Fuzzy Numbers (TFN) (a, b, c):
     - Very Low  (VL): (1, 1, 3)
     - Low       (L) : (1, 3, 5)
     - Average   (A) : (3, 5, 7)
     - High      (H) : (5, 7, 9)
     - Very High (VH): (7, 9, 9)

   When K decision-makers (evaluators / interviewers) assess alternative i on criterion j:
     a_ij = min_k (a_ijk)
     b_ij = (1 / K) * sum_{k=1}^K (b_ijk)
     c_ij = max_k (c_ijk)

   Similarly, for criteria weights across K decision-makers:
     w_j1 = min_k (w_jk1)
     w_j2 = (1 / K) * sum_{k=1}^K (w_jk2)
     w_j3 = max_k (w_jk3)

2. Linear Fuzzy Normalization:
   Given aggregated decision matrix X~ = [x~_ij] = [(a_ij, b_ij, c_ij)]:
     - Beneficial criteria (B):
         c_j^* = max_i (c_ij)
         r~_ij = ( a_ij / c_j^*,  b_ij / c_j^*,  c_ij / c_j^* )
     - Non-beneficial / Cost criteria (C):
         a_j^- = min_i (a_ij)
         r~_ij = ( a_j^- / c_ij,  a_j^- / b_ij,  a_j^- / a_ij )
       (Note: the c-component appears first in the denominator and the a-component
        appears last to preserve monotonic ordering r_ij1 <= r_ij2 <= r_ij3).

3. Weighted Normalized Fuzzy Decision Matrix:
   Given criteria fuzzy weights w~_j = (w_j1, w_j2, w_j3):
     v~_ij = r~_ij (x) w~_j = ( r_ij1 * w_j1,  r_ij2 * w_j2,  r_ij3 * w_j3 )

4. Fuzzy Positive Ideal Solution (FPIS, A*) and Fuzzy Negative Ideal Solution (FNIS, A-):
   For each criterion j:
     - FPIS (v~_j^*): Best weighted fuzzy rating, chosen by maximizing the c-component
       v_ij3 (tie-breaking by maximizing v_ij2, then v_ij1).
     - FNIS (v~_j^-): Worst weighted fuzzy rating, chosen by minimizing the a-component
       v_ij1 (tie-breaking by minimizing v_ij2, then v_ij3).

5. Distance Measurement (Chen's Vertex Method):
   The distance between two TFNs A~ = (a1, b1, c1) and B~ = (a2, b2, c2) is:
     d(A~, B~) = sqrt( (1 / 3) * [ (a1 - a2)^2 + (b1 - b2)^2 + (c1 - c2)^2 ] )

   For each alternative i:
     d_i^* = sum_{j=1}^n d(v~_ij, v~_j^*)  (Distance to FPIS)
     d_i^- = sum_{j=1}^n d(v~_ij, v~_j^-)  (Distance to FNIS)

6. Closeness Coefficient (CC_i) and Final Ranking:
     CC_i = d_i^- / (d_i^* + d_i^-)
   Alternatives are ranked in descending order of CC_i (highest CC_i = Rank 1).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence
import warnings

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from .criteria import CriteriaConfig
from .exceptions import FuzzyTOPSISValidationError

_EPS = 1e-12

# Standard 5-Point Linguistic Scale and Corresponding Triangular Fuzzy Numbers (a, b, c)
LINGUISTIC_SCALE_5PT: dict[str, tuple[float, float, float]] = {
    "VL": (1.0, 1.0, 3.0),
    "VERY LOW": (1.0, 1.0, 3.0),
    "VERY_LOW": (1.0, 1.0, 3.0),
    "L": (1.0, 3.0, 5.0),
    "LOW": (1.0, 3.0, 5.0),
    "A": (3.0, 5.0, 7.0),
    "AVG": (3.0, 5.0, 7.0),
    "AVERAGE": (3.0, 5.0, 7.0),
    "M": (3.0, 5.0, 7.0),
    "MEDIUM": (3.0, 5.0, 7.0),
    "H": (5.0, 7.0, 9.0),
    "HIGH": (5.0, 7.0, 9.0),
    "VH": (7.0, 9.0, 9.0),
    "VERY HIGH": (7.0, 9.0, 9.0),
    "VERY_HIGH": (7.0, 9.0, 9.0),
}


def map_score_to_standard_linguistic(score: float) -> tuple[float, float, float]:
    """
    Map a numerical performance score (e.g. 1-10 scale) to the 5-point linguistic TFN:
    - [1.0, 3.0)  -> Very Low  (VL): (1.0, 1.0, 3.0)
    - [3.0, 5.0)  -> Low       (L) : (1.0, 3.0, 5.0)
    - [5.0, 7.0)  -> Average   (A) : (3.0, 5.0, 7.0)
    - [7.0, 8.5)  -> High      (H) : (5.0, 7.0, 9.0)
    - [8.5, 10.0] -> Very High (VH): (7.0, 9.0, 9.0)
    """
    val = float(score)
    if val < 3.0:
        return LINGUISTIC_SCALE_5PT["VL"]
    if val < 5.0:
        return LINGUISTIC_SCALE_5PT["L"]
    if val < 7.0:
        return LINGUISTIC_SCALE_5PT["A"]
    if val < 8.5:
        return LINGUISTIC_SCALE_5PT["H"]
    return LINGUISTIC_SCALE_5PT["VH"]


@dataclass(frozen=True)
class FuzzyTOPSISResult:
    """Container holding all intermediate and final calculation matrices for Fuzzy TOPSIS."""

    alternative_ids: list[Any]
    criteria_names: list[str]
    fuzzy_decision_matrix: np.ndarray        # Shape (m, n, d)
    fuzzy_weights: np.ndarray                # Shape (n, d)
    normalized_fuzzy_matrix: np.ndarray      # Shape (m, n, d)
    weighted_normalized_matrix: np.ndarray   # Shape (m, n, d)
    fpis: np.ndarray                         # Shape (n, d)
    fnis: np.ndarray                         # Shape (n, d)
    distance_to_fpis_matrix: np.ndarray      # Shape (m, n)
    distance_to_fnis_matrix: np.ndarray      # Shape (m, n)
    d_plus: np.ndarray                       # Shape (m,)
    d_minus: np.ndarray                      # Shape (m,)
    closeness_coefficients: np.ndarray       # Shape (m,)
    ranks: np.ndarray                        # Shape (m,)
    result_df: pd.DataFrame                  # Complete summary DataFrame


def parse_fuzzy_number(
    value: Any,
    *,
    allow_negative: bool = False,
    context: str = "fuzzy value",
) -> tuple[float, ...]:
    """
    Parse and validate a fuzzy number from:
    - A linguistic string (e.g. "H", "VH", "Average"),
    - A crisp numerical scalar x -> (x, x, x),
    - A sequence/tuple of numbers representing a TFN (a, b, c) or TrFN (a, b, c, d).

    Validates:
    - Finite, numerical values.
    - Non-negativity (unless allow_negative is True).
    - Monotonic ordering: a <= b <= c (or a <= b <= c <= d).
    """
    if isinstance(value, str):
        key = value.strip().upper()
        if key in LINGUISTIC_SCALE_5PT:
            return LINGUISTIC_SCALE_5PT[key]
        raise FuzzyTOPSISValidationError(
            f"Unknown linguistic term '{value}' for {context}. "
            f"Valid terms: {sorted({k for k in LINGUISTIC_SCALE_5PT if len(k) <= 2})}."
        )

    if isinstance(value, (int, float, np.number)) and not isinstance(value, bool):
        scalar = float(value)
        if not np.isfinite(scalar):
            raise FuzzyTOPSISValidationError(
                f"Non-finite scalar value {value} in {context}."
            )
        if not allow_negative and scalar < -_EPS:
            raise FuzzyTOPSISValidationError(
                f"Negative value ({scalar}) is not allowed for {context}."
            )
        scalar = 0.0 if abs(scalar) <= _EPS else scalar
        return (scalar, scalar, scalar)

    if isinstance(value, (tuple, list, np.ndarray)):
        arr = np.asarray(value, dtype=object)
        if arr.ndim != 1 or len(arr) not in (3, 4):
            raise FuzzyTOPSISValidationError(
                f"Fuzzy number for {context} must have 3 (TFN) or 4 (TrFN) components, got {value!r}."
            )
        try:
            coords = tuple(float(x) for x in value)
        except (ValueError, TypeError) as exc:
            raise FuzzyTOPSISValidationError(
                f"Fuzzy number components for {context} must be numeric, got {value!r}."
            ) from exc

        if not all(np.isfinite(c) for c in coords):
            raise FuzzyTOPSISValidationError(
                f"Fuzzy number for {context} contains NaN or infinite values: {coords}."
            )

        if not allow_negative and any(c < -_EPS for c in coords):
            raise FuzzyTOPSISValidationError(
                f"Fuzzy number for {context} must be non-negative, got {coords}."
            )

        coords = tuple(0.0 if abs(c) <= _EPS else c for c in coords)

        # Enforce monotonic ordering: a <= b <= c (<= d)
        for idx in range(len(coords) - 1):
            if coords[idx] > coords[idx + 1] + _EPS:
                raise FuzzyTOPSISValidationError(
                    f"Invalid fuzzy number ordering in {context}: expected "
                    f"component[{idx}] <= component[{idx + 1}], got {coords}."
                )
        return coords

    raise FuzzyTOPSISValidationError(
        f"Unsupported type {type(value).__name__} for {context}: {value!r}."
    )


def aggregate_fuzzy_group(
    dm_values: Sequence[Any],
    *,
    context: str = "group fuzzy value",
) -> tuple[float, ...]:
    """
    Aggregate ratings or weights across K decision-makers (Manoj Mathew / Chen 2000):
      a = min_k a_k
      b = (1 / K) * sum_k b_k
      c = max_k c_k
    (For trapezoidal numbers: min_k a_k, mean_k b_k, mean_k c_k, max_k d_k).
    """
    if not dm_values or len(dm_values) == 0:
        raise FuzzyTOPSISValidationError(
            f"Cannot aggregate empty decision-maker list for {context}."
        )

    parsed = [parse_fuzzy_number(v, context=context) for v in dm_values]
    lengths = {len(p) for p in parsed}
    if len(lengths) != 1:
        raise FuzzyTOPSISValidationError(
            f"All fuzzy numbers in {context} must have matching tuple length (3 or 4), got {lengths}."
        )

    dim = lengths.pop()
    mat = np.asarray(parsed, dtype=float)
    if dim == 3:
        return (
            float(np.min(mat[:, 0])),
            float(np.mean(mat[:, 1])),
            float(np.max(mat[:, 2])),
        )
    return (
        float(np.min(mat[:, 0])),
        float(np.mean(mat[:, 1])),
        float(np.mean(mat[:, 2])),
        float(np.max(mat[:, 3])),
    )


def parse_cell_or_group_fuzzy(
    cell: Any,
    *,
    context: str = "cell",
) -> tuple[float, ...]:
    """
    Parse a table cell that may be:
    - A linguistic term string ("H", "VH"),
    - A crisp scalar (e.g. 7.5 -> (7.5, 7.5, 7.5)),
    - A single TFN/TrFN tuple (e.g. (3.0, 5.0, 7.0)),
    - A sequence of K decision-maker ratings (e.g. ["A", "H", "A"]).
    """
    if isinstance(cell, (list, tuple, np.ndarray)):
        if len(cell) == 0:
            raise FuzzyTOPSISValidationError(f"Empty sequence in {context}.")
        first = cell[0]
        # Sequence of multiple decision-maker ratings
        if isinstance(first, (str, list, tuple, np.ndarray)):
            return aggregate_fuzzy_group(cell, context=context)
        # Single numerical tuple
        return parse_fuzzy_number(cell, context=context)

    return parse_fuzzy_number(cell, context=context)


class FuzzyTOPSISSolver:
    """Complete, step-by-step Fuzzy TOPSIS Solver using Chen's Vertex Method."""

    def __init__(self) -> None:
        """Initialize the Fuzzy TOPSIS solver."""

    @staticmethod
    def aggregate_group_ratings(
        dm_ratings: Sequence[Sequence[Sequence[Any]]],
    ) -> np.ndarray:
        """
        Step 1: Aggregate ratings from K decision-makers into a single fuzzy decision matrix X~.

        Supports:
        - 4D array of shape (K, m, n, d) where K is decision-makers,
        - 2D grid of shape (m, n) where each cell is a sequence of K ratings.

        Returns:
            3D numpy array of shape (m, n, d) with d in {3, 4}.
        """
        if dm_ratings is None or len(dm_ratings) == 0:
            raise FuzzyTOPSISValidationError("dm_ratings cannot be empty.")

        arr_obj = np.asarray(dm_ratings, dtype=object)
        if arr_obj.ndim == 4 and arr_obj.shape[-1] in (3, 4):
            try:
                arr_num = np.asarray(dm_ratings, dtype=float)
            except (ValueError, TypeError) as exc:
                raise FuzzyTOPSISValidationError(
                    "4D dm_ratings array must contain numeric fuzzy components."
                ) from exc
            k_count, m, n, d = arr_num.shape
            if k_count < 1 or m < 1 or n < 1:
                raise FuzzyTOPSISValidationError("dm_ratings dimensions must be >= 1.")
            for k in range(k_count):
                for i in range(m):
                    for j in range(n):
                        parse_fuzzy_number(
                            arr_num[k, i, j],
                            context=f"DM[{k}] rating at ({i}, {j})",
                        )
            out = np.zeros((m, n, d), dtype=float)
            out[:, :, 0] = np.min(arr_num[:, :, :, 0], axis=0)
            out[:, :, -1] = np.max(arr_num[:, :, :, -1], axis=0)
            for mid_idx in range(1, d - 1):
                out[:, :, mid_idx] = np.mean(arr_num[:, :, :, mid_idx], axis=0)
            return out

        m = len(dm_ratings)
        if m < 1 or not isinstance(dm_ratings[0], (list, tuple, np.ndarray)) or len(dm_ratings[0]) < 1:
            raise FuzzyTOPSISValidationError(
                "dm_ratings must be a non-empty 2D grid of alternatives x criteria."
            )
        n = len(dm_ratings[0])

        parsed_grid: list[list[tuple[float, ...]]] = []
        dims: set[int] = set()
        for i in range(m):
            if len(dm_ratings[i]) != n:
                raise FuzzyTOPSISValidationError(
                    f"Row {i} in dm_ratings has {len(dm_ratings[i])} criteria, expected {n}."
                )
            row_list: list[tuple[float, ...]] = []
            for j in range(n):
                tfn = parse_cell_or_group_fuzzy(
                    dm_ratings[i][j],
                    context=f"rating({i}, {j})",
                )
                dims.add(len(tfn))
                row_list.append(tfn)
            parsed_grid.append(row_list)

        if len(dims) != 1:
            raise FuzzyTOPSISValidationError(
                f"Inconsistent fuzzy number dimensions across matrix: {dims}."
            )

        return np.asarray(parsed_grid, dtype=float)

    @staticmethod
    def normalize_fuzzy_matrix(
        fuzzy_matrix: np.ndarray,
        is_benefit: Sequence[bool],
    ) -> np.ndarray:
        """
        Step 2: Linear Fuzzy Normalization.

        - Beneficial criteria (is_benefit[j] == True):
            c_j^* = max_i c_ij
            r~_ij = ( a_ij / c_j^*,  b_ij / c_j^*,  c_ij / c_j^* )

        - Non-beneficial / Cost criteria (is_benefit[j] == False):
            a_j^- = min_i a_ij
            r~_ij = ( a_j^- / c_ij,  a_j^- / b_ij,  a_j^- / a_ij )
            (Note: c_ij is in the first denominator; a_ij is in the last).
        """
        if fuzzy_matrix.ndim != 3 or fuzzy_matrix.shape[2] not in (3, 4):
            raise FuzzyTOPSISValidationError(
                f"fuzzy_matrix must have shape (m, n, 3) or (m, n, 4), got {fuzzy_matrix.shape}."
            )
        m, n, d = fuzzy_matrix.shape
        if len(is_benefit) != n:
            raise FuzzyTOPSISValidationError(
                f"is_benefit length ({len(is_benefit)}) must match number of criteria ({n})."
            )

        normalized = np.zeros_like(fuzzy_matrix, dtype=float)
        for j in range(n):
            col = fuzzy_matrix[:, j, :]
            if is_benefit[j]:
                c_star = float(np.max(col[:, -1]))
                if c_star <= _EPS:
                    raise FuzzyTOPSISValidationError(
                        f"Beneficial criterion at column {j} has max upper bound c_j^* = {c_star} <= 0; "
                        "cannot normalize by zero."
                    )
                normalized[:, j, :] = col / c_star
            else:
                min_lower = float(np.min(col[:, 0]))
                if np.any(col <= _EPS):
                    bad_val = float(np.min(col))
                    raise FuzzyTOPSISValidationError(
                        f"Cost criterion at column {j} contains non-positive fuzzy component ({bad_val}); "
                        "cost normalization a_j^- / x_ij requires strictly positive fuzzy components."
                    )
                for comp_idx in range(d):
                    rev_idx = d - 1 - comp_idx
                    normalized[:, j, comp_idx] = min_lower / col[:, rev_idx]

        return normalized

    @staticmethod
    def compute_weighted_matrix(
        normalized_matrix: np.ndarray,
        fuzzy_weights: np.ndarray,
    ) -> np.ndarray:
        """
        Step 3: Compute Weighted Normalized Fuzzy Decision Matrix V~ = [v~_ij].

        Component-wise fuzzy multiplication:
          v~_ij = r~_ij (x) w~_j = ( r_ij1 * w_j1,  r_ij2 * w_j2,  r_ij3 * w_j3 )
        """
        if normalized_matrix.ndim != 3:
            raise FuzzyTOPSISValidationError("normalized_matrix must be 3D.")
        m, n, d = normalized_matrix.shape
        if fuzzy_weights.shape != (n, d):
            raise FuzzyTOPSISValidationError(
                f"fuzzy_weights shape {fuzzy_weights.shape} must match ({n}, {d})."
            )
        return normalized_matrix * fuzzy_weights[np.newaxis, :, :]

    @staticmethod
    def determine_ideal_solutions(
        weighted_matrix: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray]:
        """
        Step 4: Determine FPIS (A*) and FNIS (A-).

        Per Chen (2000) and Manoj Mathew's tutorial:
        - FPIS v~_j^* is the best weighted fuzzy rating in column j, maximizing
          the c-component v_ij3 (tie-breaking on v_ij2, then v_ij1).
        - FNIS v~_j^- is the worst weighted fuzzy rating in column j, minimizing
          the a-component v_ij1 (tie-breaking on v_ij2, then v_ij3).
        """
        m, n, d = weighted_matrix.shape
        fpis = np.zeros((n, d), dtype=float)
        fnis = np.zeros((n, d), dtype=float)

        for j in range(n):
            col = weighted_matrix[:, j, :]
            # FPIS: prioritize maximizing c-component, then b, then a
            best_idx = max(
                range(m),
                key=lambda i: tuple(float(col[i, k]) for k in range(d - 1, -1, -1)),
            )
            # FNIS: prioritize minimizing a-component, then b, then c
            worst_idx = min(
                range(m),
                key=lambda i: tuple(float(col[i, k]) for k in range(d)),
            )
            fpis[j] = col[best_idx]
            fnis[j] = col[worst_idx]

        return fpis, fnis

    @staticmethod
    def vertex_distance(
        fuzzy_a: np.ndarray | Sequence[float],
        fuzzy_b: np.ndarray | Sequence[float],
    ) -> float:
        """
        Chen's Vertex Method distance between two triangular fuzzy numbers A~ and B~:
          d(A~, B~) = sqrt( (1 / 3) * [ (a1 - a2)^2 + (b1 - b2)^2 + (c1 - c2)^2 ] )
        """
        a_arr = np.asarray(fuzzy_a, dtype=float)
        b_arr = np.asarray(fuzzy_b, dtype=float)
        if a_arr.shape != b_arr.shape or a_arr.ndim != 1 or a_arr.shape[0] not in (3, 4):
            raise FuzzyTOPSISValidationError(
                f"vertex_distance requires 1D fuzzy numbers of matching length (3 or 4), "
                f"got shapes {a_arr.shape} and {b_arr.shape}."
            )
        return float(np.sqrt(np.mean((a_arr - b_arr) ** 2)))

    @staticmethod
    def compute_distances_and_closeness(
        weighted_matrix: np.ndarray,
        fpis: np.ndarray,
        fnis: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """
        Steps 5 & 6: Compute distance matrices to FPIS and FNIS, row sums d_i^* and d_i^-,
        and Closeness Coefficients CC_i = d_i^- / (d_i^* + d_i^-).
        """
        d_plus_matrix = np.sqrt(
            np.mean((weighted_matrix - fpis[np.newaxis, :, :]) ** 2, axis=2)
        )
        d_minus_matrix = np.sqrt(
            np.mean((weighted_matrix - fnis[np.newaxis, :, :]) ** 2, axis=2)
        )

        d_plus = np.sum(d_plus_matrix, axis=1)
        d_minus = np.sum(d_minus_matrix, axis=1)

        denom = d_plus + d_minus
        cc = np.divide(
            d_minus,
            denom,
            out=np.zeros_like(d_minus, dtype=float),
            where=denom > _EPS,
        )
        return d_plus_matrix, d_minus_matrix, d_plus, d_minus, cc

    def analyze(
        self,
        fuzzy_matrix: np.ndarray | Sequence[Sequence[Any]],
        weights: Mapping[str, Any] | Sequence[Any],
        criteria_types: Mapping[str, str] | Sequence[str] | None = None,
        *,
        alternative_ids: Sequence[Any] | None = None,
        criteria_names: Sequence[str] | None = None,
    ) -> FuzzyTOPSISResult:
        """
        Execute the full Fuzzy TOPSIS pipeline on a fuzzy decision matrix (or group ratings)
        and return a detailed FuzzyTOPSISResult container with all intermediate tables.
        """
        # Step 1: Parse and aggregate decision matrix
        x_matrix = self.aggregate_group_ratings(fuzzy_matrix)  # type: ignore[arg-type]
        m, n, d = x_matrix.shape

        if criteria_names is not None:
            c_names = [str(c) for c in criteria_names]
            if len(c_names) != n:
                raise FuzzyTOPSISValidationError(
                    f"criteria_names length ({len(c_names)}) must match matrix columns ({n})."
                )
        elif isinstance(weights, Mapping):
            c_names = [str(k) for k in weights.keys()]
            if len(c_names) != n:
                raise FuzzyTOPSISValidationError(
                    f"weights keys length ({len(c_names)}) must match matrix columns ({n})."
                )
        else:
            c_names = [f"C{j + 1}" for j in range(n)]

        if alternative_ids is not None:
            alt_ids = list(alternative_ids)
            if len(alt_ids) != m:
                raise FuzzyTOPSISValidationError(
                    f"alternative_ids length ({len(alt_ids)}) must match matrix rows ({m})."
                )
        else:
            alt_ids = [f"A{i + 1}" for i in range(m)]

        # Parse fuzzy weights into shape (n, d)
        w_list: list[tuple[float, ...]] = []
        if isinstance(weights, Mapping):
            for name in c_names:
                if name not in weights:
                    raise FuzzyTOPSISValidationError(
                        f"Missing weight for criterion '{name}'."
                    )
                w_tfn = parse_cell_or_group_fuzzy(
                    weights[name], context=f"weight['{name}']"
                )
                if len(w_tfn) == 3 and d == 4:
                    w_tfn = (w_tfn[0], w_tfn[1], w_tfn[1], w_tfn[2])
                elif len(w_tfn) != d:
                    raise FuzzyTOPSISValidationError(
                        f"Weight dimension ({len(w_tfn)}) for '{name}' does not match matrix dimension ({d})."
                    )
                w_list.append(w_tfn)
        else:
            if len(weights) != n:
                raise FuzzyTOPSISValidationError(
                    f"weights length ({len(weights)}) must match number of criteria ({n})."
                )
            for j, w_val in enumerate(weights):
                w_tfn = parse_cell_or_group_fuzzy(w_val, context=f"weight[{j}]")
                if len(w_tfn) == 3 and d == 4:
                    w_tfn = (w_tfn[0], w_tfn[1], w_tfn[1], w_tfn[2])
                elif len(w_tfn) != d:
                    raise FuzzyTOPSISValidationError(
                        f"Weight dimension ({len(w_tfn)}) at index {j} does not match matrix dimension ({d})."
                    )
                w_list.append(w_tfn)

        fuzzy_weights = np.asarray(w_list, dtype=float)
        if np.all(np.max(fuzzy_weights, axis=1) <= _EPS):
            raise FuzzyTOPSISValidationError("Fuzzy weights cannot all be zero.")

        # Determine criteria types (benefit vs. cost)
        all_criteria: dict[str, dict[str, object]] = {}
        try:
            all_criteria = {
                **CriteriaConfig.get_all_criteria("supplier"),
                **CriteriaConfig.get_all_criteria("buyer"),
            }
        except Exception:
            pass

        is_benefit: list[bool] = []
        for j, name in enumerate(c_names):
            if criteria_types is not None:
                if isinstance(criteria_types, Mapping):
                    t_str = str(criteria_types.get(name, "benefit")).strip().lower()
                else:
                    t_str = str(criteria_types[j]).strip().lower()
                is_benefit.append("cost" not in t_str)
            elif name in all_criteria:
                t_str = str(all_criteria[name].get("type", "benefit")).strip().lower()
                is_benefit.append("cost" not in t_str)
            else:
                is_benefit.append(True)

        # Step 2: Normalization
        r_matrix = self.normalize_fuzzy_matrix(x_matrix, is_benefit)

        # Step 3: Weighted Normalized Matrix
        v_matrix = self.compute_weighted_matrix(r_matrix, fuzzy_weights)

        # Step 4: FPIS and FNIS
        fpis, fnis = self.determine_ideal_solutions(v_matrix)

        # Steps 5 & 6: Vertex Distances, Closeness Coefficients, and Ranking
        (
            d_plus_mat,
            d_minus_mat,
            d_plus,
            d_minus,
            closeness_coefficients,
        ) = self.compute_distances_and_closeness(v_matrix, fpis, fnis)

        ranks = rankdata(-closeness_coefficients, method="min").astype(int)

        result_df = pd.DataFrame(
            {
                "ID": alt_ids,
                "Fuzzy_TOPSIS_Score": closeness_coefficients,
                "Fuzzy_TOPSIS_Rank": ranks,
                "Fuzzy_TOPSIS_D_Plus": d_plus,
                "Fuzzy_TOPSIS_D_Minus": d_minus,
                "Fuzzy_TOPSIS_CC": closeness_coefficients,
            }
        ).sort_values("Fuzzy_TOPSIS_Rank")

        return FuzzyTOPSISResult(
            alternative_ids=alt_ids,
            criteria_names=c_names,
            fuzzy_decision_matrix=x_matrix,
            fuzzy_weights=fuzzy_weights,
            normalized_fuzzy_matrix=r_matrix,
            weighted_normalized_matrix=v_matrix,
            fpis=fpis,
            fnis=fnis,
            distance_to_fpis_matrix=d_plus_mat,
            distance_to_fnis_matrix=d_minus_mat,
            d_plus=d_plus,
            d_minus=d_minus,
            closeness_coefficients=closeness_coefficients,
            ranks=ranks,
            result_df=result_df,
        )

    def solve_detailed(
        self,
        scores_df: pd.DataFrame,
        weights: Mapping[str, Any],
        criteria_types: Mapping[str, str] | None = None,
        *,
        fuzzify_scalars: bool = False,
    ) -> FuzzyTOPSISResult:
        """
        Execute Fuzzy TOPSIS on a pandas DataFrame and return a complete FuzzyTOPSISResult.

        Args:
            scores_df: DataFrame with 'ID' column and criterion columns.
            weights: Mapping of criterion name -> crisp float, fuzzy tuple, or linguistic string.
            criteria_types: Optional mapping of criterion name -> "benefit" | "cost".
            fuzzify_scalars: If True, numerical scalar ratings are mapped to 5-point linguistic TFNs.
        """
        if not isinstance(scores_df, pd.DataFrame):
            raise FuzzyTOPSISValidationError(
                f"scores_df must be a pandas DataFrame, got {type(scores_df).__name__}."
            )
        if "ID" not in scores_df.columns:
            raise FuzzyTOPSISValidationError("scores_df must contain an 'ID' column.")
        if len(scores_df) < 1:
            raise FuzzyTOPSISValidationError(
                "Decision matrix must contain at least 1 alternative."
            )
        if not weights or len(weights) == 0:
            raise FuzzyTOPSISValidationError("weights dictionary cannot be empty.")

        parsed_weights: dict[str, tuple[float, ...]] = {}
        for k, v in weights.items():
            parsed_weights[k] = parse_cell_or_group_fuzzy(v, context=f"weight['{k}']")

        criteria_names = [k for k in weights.keys() if k in scores_df.columns]
        if not criteria_names:
            raise FuzzyTOPSISValidationError(
                "None of the weighted criteria exist in scores_df."
            )

        ignored = [
            k
            for k in weights
            if k not in scores_df.columns and max(parsed_weights[k]) > _EPS
        ]
        if ignored:
            warnings.warn(
                f"Weighted criteria not found in scores_df and ignored: {ignored}"
            )

        active_weights = {k: parsed_weights[k] for k in criteria_names}
        if all(max(w) <= _EPS for w in active_weights.values()):
            raise FuzzyTOPSISValidationError("Weights must have a positive sum.")

        grid: list[list[Any]] = []
        for row_idx in range(len(scores_df)):
            row_cells = []
            for col_name in criteria_names:
                val = scores_df.iloc[row_idx][col_name]
                if (
                    fuzzify_scalars
                    and isinstance(val, (int, float, np.number))
                    and not isinstance(val, bool)
                ):
                    val = map_score_to_standard_linguistic(float(val))
                row_cells.append(val)
            grid.append(row_cells)

        return self.analyze(
            grid,
            active_weights,
            criteria_types=criteria_types,
            alternative_ids=scores_df["ID"].tolist(),
            criteria_names=criteria_names,
        )

    def solve(
        self,
        weight_vector: Mapping[str, Any],
        scores_df: pd.DataFrame,
        criteria_types: Mapping[str, str] | None = None,
        fuzzify_scalars: bool = False,
    ) -> pd.DataFrame:
        """
        Solve using Fuzzy TOPSIS aligned with the standard MCDM solver DataFrame interface.

        Returns:
            DataFrame with columns:
            [ID, Fuzzy_TOPSIS_Score, Fuzzy_TOPSIS_Rank, Fuzzy_TOPSIS_D_Plus, Fuzzy_TOPSIS_D_Minus, Fuzzy_TOPSIS_CC]
            sorted by rank, preserving original index.
        """
        analysis = self.solve_detailed(
            scores_df=scores_df,
            weights=weight_vector,
            criteria_types=criteria_types,
            fuzzify_scalars=fuzzify_scalars,
        )
        return analysis.result_df
