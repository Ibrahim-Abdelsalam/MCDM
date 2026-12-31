"""Solver inputs read from the sheets of a generated workbook (see data_generator.generate_sheets)."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd


def expert_matrix(pairwise_rows: pd.DataFrame, criteria: Sequence[str]) -> np.ndarray:
    """One expert's full reciprocal matrix from their AHP_Pairwise rows (the upper triangle)."""
    index = {c: i for i, c in enumerate(criteria)}
    matrix = np.ones((len(criteria), len(criteria)), dtype=float)
    for r in pairwise_rows.itertuples(index=False):
        i, j = index[r.criterion_i], index[r.criterion_j]
        matrix[i, j] = float(r.comparison_value)
        matrix[j, i] = 1.0 / float(r.comparison_value)
    return matrix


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
