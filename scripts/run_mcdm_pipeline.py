#!/usr/bin/env python3
"""
Run AHP -> Fuzzy AHP -> TOPSIS and VIKOR on the generated platform dataset.

The experts of one entity type and year are combined into one pairwise matrix (geometric mean
of their judgments), and that matrix goes through MCDMSolverEngine.run_pipeline.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from app.core.ahp import AHPSolver
from app.core.solver_engine import MCDMSolverEngine, PipelineResult
from app.core.synthetic import PlatformDatasetGenerator


def expert_matrices(sheets: dict[str, pd.DataFrame], entity: str, year: int) -> tuple[list[np.ndarray], list[str], pd.Series]:
    """Stored 9x9 matrices of one entity type and year, and the stored CR of each expert."""
    weights = sheets["AHP_Weights"]
    weights = weights[(weights["entity_type"] == entity) & (weights["year"] == year)]
    pairwise = sheets["AHP_Pairwise"]
    pairwise = pairwise[pairwise["year"] == year]
    pw_groups = dict(tuple(pairwise.groupby("expert_id", sort=False)))

    crits = list(weights[weights["expert_id"] == weights["expert_id"].iloc[0]]["criterion"])
    idx = {c: i for i, c in enumerate(crits)}
    matrices = []
    for expert_id in weights["expert_id"].unique():
        mat = np.ones((len(crits), len(crits)))
        for row in pw_groups[expert_id].itertuples(index=False):
            mat[idx[row.criterion_i], idx[row.criterion_j]] = row.comparison_value
        matrices.append(mat)
    return matrices, crits, weights.groupby("expert_id")["CR"].first()


def year_scores(sheets: dict[str, pd.DataFrame], entity: str, year: int) -> pd.DataFrame:
    ratings = sheets["Supplier_Ratings" if entity == "supplier" else "Buyer_Ratings"]
    return (
        ratings[ratings["year"] == year]
        .pivot(index="entity_id", columns="criterion", values="raw_value")
        .reset_index()
        .rename(columns={"entity_id": "ID"})
    )


def print_result(entity: str, year: int, expert_crs: pd.Series, result: PipelineResult, top: int) -> None:
    ahp = result.ahp
    print("=" * 92)
    print(f"{entity.upper()} EVALUATION, {year}: {len(expert_crs)} experts combined into one matrix")
    print("=" * 92)
    print(f"Individual expert CR: mean {expert_crs.mean():.4f}, max {expert_crs.max():.4f}")
    print(f"\n[1] AHP on the combined matrix (principal eigenvector, n = {len(ahp.criteria_names)})")
    print(f"    lambda_max = {ahp.lambda_max:.4f}")
    print(f"    CI         = {ahp.ci:.4f}")
    print(f"    RI         = {ahp.ri:.2f}")
    print(f"    CR         = {ahp.cr:.4f}  ({'consistent' if ahp.is_consistent else 'FLAGGED: CR > 0.10'})")

    print("\n[2] Fuzzy AHP: criteria ranked by final weight, with the shift from the crisp AHP weights")
    print(f"    {'Rank':<5}{'Criterion':<42}{'AHP':>8}{'Fuzzy (l, m, u)':>26}{'Fuzzy':>8}{'Shift':>9}")
    for row in result.fuzzy_ahp.comparison_df.itertuples(index=False):
        tfn = f"({row.Fuzzy_L:.4f}, {row.Fuzzy_M:.4f}, {row.Fuzzy_U:.4f})"
        print(f"    {row.Rank:<5}{row.Criterion[:40]:<42}{row.AHP_Weight:>8.4f}{tfn:>26}{row.Fuzzy_Weight:>8.4f}{row.Shift:>+9.4f}")

    table = result.fuzzy_ahp.comparison_df
    print(f"    Sum of final weights = {table['Fuzzy_Weight'].sum():.4f}; largest shift = {table['Shift'].abs().max():.4f}")

    topsis = result.topsis.reset_index(drop=True)
    vikor = result.vikor.reset_index(drop=True)
    print(f"\n[3] Final rankings using the Fuzzy AHP weights: top {top} of {len(topsis)}")
    print(f"    {'Rank':<6}{'TOPSIS':<16}{'Score':>8}    {'VIKOR':<16}{'Q':>8}")
    for i in range(min(top, len(topsis))):
        print(
            f"    {i + 1:<6}{str(topsis.loc[i, 'ID']):<16}{topsis.loc[i, 'TOPSIS_Score']:>8.4f}"
            f"    {str(vikor.loc[i, 'ID']):<16}{vikor.loc[i, 'VIKOR_Q']:>8.4f}"
        )

    t_ranks = topsis.set_index("ID")["TOPSIS_Rank"]
    v_ranks = vikor.set_index("ID")["VIKOR_Rank"].reindex(t_ranks.index)
    rho = spearmanr(t_ranks, v_ranks)[0]
    print(f"    TOPSIS vs VIKOR: Spearman rho = {rho:.4f}, same #1 = {topsis.loc[0, 'ID'] == vikor.loc[0, 'ID']}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the AHP -> Fuzzy AHP -> TOPSIS/VIKOR pipeline on the generated dataset.")
    parser.add_argument("--seed", type=int, default=42, help="Dataset seed (default: 42)")
    parser.add_argument("--suppliers", type=int, default=100, help="Number of suppliers (default: 100)")
    parser.add_argument("--buyers", type=int, default=25, help="Number of buyers (default: 25)")
    parser.add_argument("--start-year", type=int, default=2018, help="First evaluation year (default: 2018)")
    parser.add_argument("--end-year", type=int, default=2023, help="Last evaluation year (default: 2023)")
    parser.add_argument("--year", type=int, default=None, help="Year to analyze (default: the last year)")
    parser.add_argument("--top", type=int, default=10, help="Rankings to print per method (default: 10)")
    args = parser.parse_args()

    year = args.year if args.year is not None else args.end_year
    sheets = PlatformDatasetGenerator(seed=args.seed).generate_all(
        args.suppliers, args.buyers, args.start_year, args.end_year
    )

    engine = MCDMSolverEngine()
    for entity in ("supplier", "buyer"):
        matrices, crits, expert_crs = expert_matrices(sheets, entity, year)
        combined = AHPSolver.aggregate_expert_matrices(matrices)
        result = engine.run_pipeline(combined, year_scores(sheets, entity, year), crits)
        print_result(entity, year, expert_crs, result, args.top)


if __name__ == "__main__":
    main()
