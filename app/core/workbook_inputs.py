"""Solver inputs read from the sheets of a generated workbook (see data_generator.generate_sheets)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
import pandas as pd

from .ahp import CR_THRESHOLD, AHPSolver, round_to_saaty_scale, validate_pairwise_matrix
from .data_generator import AHP_ORDER


def expert_matrix(pairwise_rows: pd.DataFrame, criteria: Sequence[str]) -> np.ndarray:
    """One expert's full reciprocal matrix from their AHP_Pairwise rows (the upper triangle)."""
    index = {c: i for i, c in enumerate(criteria)}
    matrix = np.ones((len(criteria), len(criteria)), dtype=float)
    for r in pairwise_rows.itertuples(index=False):
        i, j = index[r.criterion_i], index[r.criterion_j]
        matrix[i, j] = float(r.comparison_value)
        matrix[j, i] = 1.0 / float(r.comparison_value)
    return matrix


def with_judgments(sheets: dict[str, pd.DataFrame], edits: Mapping[tuple[str, int], np.ndarray]) -> dict[str, pd.DataFrame]:
    """The sheets with some experts' matrices replaced: edits maps (expert_id, year) to the new full matrix.

    Only AHP_Pairwise and the experts' rows of AHP_Weights change; the given sheets stay as they are. A matrix must hold
    whole judgments from 1/9 to 9 that are reciprocal and consistent, like the generated ones.
    """
    if not edits:
        return sheets
    side_of = dict(zip(sheets["Experts"]["expert_id"], sheets["Experts"]["entity_type"]))
    pairwise, weights = sheets["AHP_Pairwise"].copy(), sheets["AHP_Weights"].copy()
    for (expert_id, year), matrix in edits.items():
        if expert_id not in side_of:
            raise ValueError(f"Unknown expert {expert_id}.")
        rows = (pairwise["expert_id"] == expert_id) & (pairwise["year"] == year)
        if not rows.any():
            raise ValueError(f"{expert_id} gave no judgments in {year}.")
        criteria = AHP_ORDER[side_of[expert_id]]
        matrix = np.asarray(matrix, dtype=float)
        if matrix.shape != (len(criteria), len(criteria)):
            raise ValueError(f"The matrix of {expert_id} for {year} must have {len(criteria)} rows and columns.")
        validate_pairwise_matrix(matrix, criteria)
        rounded = round_to_saaty_scale(matrix)
        if not np.allclose(matrix, rounded, rtol=0.01, atol=0):
            raise ValueError(f"The judgments of {expert_id} for {year} must be 1 to 9 or 1/2 to 1/9.")
        result = AHPSolver().analyze(rounded, criteria)
        if not result.is_consistent:
            raise ValueError(f"The judgments of {expert_id} for {year} are inconsistent: CR = {result.cr:.4f} is above {CR_THRESHOLD:.2f}.")
        index = {c: i for i, c in enumerate(criteria)}
        pairwise.loc[rows, "comparison_value"] = [
            rounded[index[i], index[j]] for i, j in zip(pairwise.loc[rows, "criterion_i"], pairwise.loc[rows, "criterion_j"])
        ]
        own = (weights["expert_id"] == expert_id) & (weights["year"] == year)
        weights.loc[own, "ahp_weight"] = [round(result.weights[c], 4) for c in weights.loc[own, "criterion"]]
    return {**sheets, "AHP_Pairwise": pairwise, "AHP_Weights": weights}


def aggregated_ratings(ratings: pd.DataFrame, ids: Sequence[str], criteria: Sequence[str]) -> np.ndarray:
    """The experts' fuzzy ratings combined into one TFN per company and criterion, as an array of shape (ids, criteria, 3).

    ratings are rows of Fuzzy_TOPSIS_Ratings. They are combined as in Chen (2000) and FuzzyTOPSISSolver: the smallest l,
    the average m and the largest u. Companies can have different numbers of experts.
    """
    grouped = ratings.groupby(["entity_id", "criterion"]).agg(l=("l", "min"), m=("m", "mean"), u=("u", "max"))
    wanted = pd.MultiIndex.from_product([list(ids), list(criteria)])
    missing = wanted.difference(grouped.index)
    if len(missing):
        companies = sorted({company for company, _ in missing})
        raise ValueError(f"No expert ratings for {', '.join(companies[:5])}{' and others' if len(companies) > 5 else ''}.")
    return grouped.reindex(wanted).to_numpy(dtype=float).reshape(len(ids), len(criteria), 3)
