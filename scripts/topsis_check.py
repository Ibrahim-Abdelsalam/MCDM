#!/usr/bin/env python3
"""Diagnostic: run TOPSIS per_year for suppliers and buyers with equal weights.

Prints only values computed from variables.
Exit 1 on any assertion failure.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as scipy_stats

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.criteria import CriteriaConfig
from app.core.data_generator import generate_sheets
from app.core.topsis import (
    _load_csv,
    _resolve_criterion_types,
    load_decision_matrix,
    run_topsis,
    topsis,
)

# ---------------------------------------------------------------------------
# Seed configuration
# ---------------------------------------------------------------------------
SEED = 42
print(f"Random seed: {SEED}")
rng = np.random.default_rng(SEED)

# ---------------------------------------------------------------------------
# Materialize generated workbook sheets into a temporary directory of CSVs
# ---------------------------------------------------------------------------
_TMP_DIR = tempfile.TemporaryDirectory()
DATASET_DIR = Path(_TMP_DIR.name)
_SHEETS = generate_sheets(seed=SEED)
_QUAL = _SHEETS["Qualification"]
for _name in ("Criteria", "Suppliers", "Buyers"):
    _SHEETS[_name].to_csv(DATASET_DIR / f"{_name}.csv", index=False)
for _name in ("Supplier_Ratings", "Buyer_Ratings"):
    _SHEETS[_name].merge(_QUAL, on=["entity_id", "year"], how="left").to_csv(
        DATASET_DIR / f"{_name}.csv", index=False
    )

print(f"Dataset directory (generated seed={SEED}): {DATASET_DIR}")
print()


def _equal_weights(entity_type: str) -> dict[str, float]:
    names = CriteriaConfig.get_criteria_names(entity_type)
    w = 1.0 / len(names)
    return {n: w for n in names}


def _weighted_sum_rank(X: pd.DataFrame, w: dict[str, float], types: dict[str, str]) -> pd.Series:
    cols = [c for c in X.columns if c in w]
    wn = np.array([w[c] for c in cols], dtype=float)
    wn = wn / wn.sum()
    vals = X[cols].to_numpy(dtype=float).copy()
    for j, c in enumerate(cols):
        if types.get(c, "benefit") == "cost":
            vals[:, j] = -vals[:, j]
    scores = (vals * wn).sum(axis=1)
    return pd.Series(scores, index=X.index).rank(ascending=False, method="min")


# ---------------------------------------------------------------------------
# Run diagnostics
# ---------------------------------------------------------------------------

for entity_type in ["supplier", "buyer"]:
    print("=" * 70)
    print(f"Entity type: {entity_type}")
    print("=" * 70)

    weights = _equal_weights(entity_type)
    criterion_types = _resolve_criterion_types(entity_type, DATASET_DIR)
    n_criteria = len(weights)
    print(f"  Criteria count: {n_criteria}")
    print(f"  Criterion types: {criterion_types}")

    ratings_name = "Supplier_Ratings" if entity_type == "supplier" else "Buyer_Ratings"
    entities_name = "Suppliers" if entity_type == "supplier" else "Buyers"
    ratings_path = DATASET_DIR / f"{ratings_name}.csv"
    entities_path = DATASET_DIR / f"{entities_name}.csv"

    if not ratings_path.exists():
        print(f"  Ratings file not found: {ratings_path}")
        sys.exit(1)

    ratings = pd.read_csv(ratings_path)
    entities = pd.read_csv(entities_path)
    all_years = sorted(ratings["year"].unique())
    print(f"  Years in data: {all_years}")

    # Compute excluded unqualified count across all years
    if "is_qualified" in ratings.columns:
        qual_bool = ratings["is_qualified"].astype(str).str.strip().str.lower().isin(["true", "1"])
        total_entity_years = ratings[["entity_id", "year"]].drop_duplicates().shape[0]
        qualified_entity_years = ratings[qual_bool][["entity_id", "year"]].drop_duplicates().shape[0]
        excluded_unqualified_count = total_entity_years - qualified_entity_years
    else:
        excluded_unqualified_count = 0

    # Compute skipped contexts and why
    skipped_contexts: list[tuple[str, str, int]] = []
    entity_industry = entities[["entity_id", "industry"]].drop_duplicates()
    ratings_with_ind = ratings.merge(entity_industry, on="entity_id", how="left")
    all_industries = sorted(ratings_with_ind["industry"].dropna().unique())

    for y in all_years:
        r_y = ratings_with_ind[ratings_with_ind["year"] == y]
        if "is_qualified" in r_y.columns:
            r_y = r_y[r_y["is_qualified"].astype(str).str.strip().str.lower().isin(["true", "1"])]
        for ind in all_industries:
            r_ind = r_y[r_y["industry"] == ind]
            piv = r_ind.pivot_table(index="entity_id", columns="criterion", values="raw_value").dropna()
            m_count = len(piv)
            if m_count < 2:
                ctx_name = f"{y} / {ind}"
                reason = f"alternatives count ({m_count}) < 2"
                skipped_contexts.append((ctx_name, reason, m_count))

    # Run TOPSIS per_year
    combined_df, all_results = run_topsis(
        entity_type,
        DATASET_DIR,
        weights,
        mode="per_year",
        group_by="industry",
        return_details=True,
    )

    n_contexts = len(all_results)
    print(f"\n  Number of contexts: {n_contexts}")

    entities_per_context: list[int] = []
    constant_cols_found: list[tuple[str, list[str]]] = []
    score_mins: list[float] = []
    score_maxs: list[float] = []
    spearmans: list[float] = []

    for result in all_results:
        n_alt = len(result.scores)
        entities_per_context.append(n_alt)

        if result.constant_columns:
            constant_cols_found.append((result.context_label, result.constant_columns))

        scores = result.scores["TOPSIS_Score"]
        score_mins.append(float(scores.min()))
        score_maxs.append(float(scores.max()))

        # Compute Spearman correlation with plain weighted-sum rank
        if result.X is not None and n_alt >= 3:
            ws_rank = _weighted_sum_rank(result.X, weights, criterion_types)
            t_rank = result.scores.set_index("entity_id")["TOPSIS_Rank"]
            common = ws_rank.index.intersection(t_rank.index)
            if len(common) >= 3:
                sp = scipy_stats.spearmanr(
                    ws_rank.loc[common].values,
                    t_rank.loc[common].values,
                ).statistic
                if np.isfinite(sp):
                    spearmans.append(float(sp))

    if entities_per_context:
        print(f"  Entities per context — min: {min(entities_per_context)}, "
              f"median: {float(np.median(entities_per_context)):.1f}, "
              f"max: {max(entities_per_context)}")

    print(f"  Excluded unqualified count: {excluded_unqualified_count}")

    print(f"  Constant columns found: {len(constant_cols_found)}")
    for ctx, cols in constant_cols_found:
        print(f"    {ctx}: {cols}")

    print(f"  Skipped contexts count: {len(skipped_contexts)}")
    for ctx, reason, m_count in skipped_contexts:
        print(f"    {ctx}: {reason}")

    if score_mins:
        print(f"  Score min across contexts: {min(score_mins):.6f}")
        print(f"  Score max across contexts: {max(score_maxs):.6f}")

    if spearmans:
        print(f"  Mean Spearman(TOPSIS rank, weighted-sum rank): {float(np.mean(spearmans)):.4f}")
        print(f"  Spearman range: [{min(spearmans):.4f}, {max(spearmans):.4f}]")

    print()

print("=" * 70)
print(f"Run completed. Total contexts evaluated across both types: {len(combined_df['context'].unique()) if not combined_df.empty else 0}")
print("=" * 70)
