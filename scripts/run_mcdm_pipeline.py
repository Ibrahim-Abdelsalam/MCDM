#!/usr/bin/env python3
"""
Run AHP -> Fuzzy AHP -> TOPSIS and VIKOR on the generated platform dataset.

The experts of one entity type and year go through MCDMSolverEngine.run_group_pipeline: AHP on the
geometric mean of their judgments, then Fuzzy AHP on the geometric mean of their TFNs, using tfn_delta
from the Config sheet. Companies that fail a qualification gate in that year are not ranked.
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

from app.core.data_generator import generate_sheets
from app.core.solver_engine import MCDMSolverEngine, PipelineResult


def expert_matrices(sheets: dict[str, pd.DataFrame], entity: str, year: int) -> tuple[list[np.ndarray], list[str], pd.Series]:
    """Stored 9x9 matrices of one entity type and year, and the stored CR of each expert."""
    experts = sheets["Experts"]
    expert_ids = set(experts[experts["entity_type"] == entity]["expert_id"])
    pairwise = sheets["AHP_Pairwise"]
    pairwise = pairwise[(pairwise["year"] == year) & pairwise["expert_id"].isin(expert_ids)]
    pw_groups = dict(tuple(pairwise.groupby("expert_id", sort=False)))

    first = next(iter(pw_groups.values()))
    crits = list(dict.fromkeys(list(first["criterion_i"]) + list(first["criterion_j"])))
    idx = {c: i for i, c in enumerate(crits)}
    matrices = []
    for group in pw_groups.values():
        mat = np.ones((len(crits), len(crits)))
        for row in group.itertuples(index=False):
            mat[idx[row.criterion_i], idx[row.criterion_j]] = row.comparison_value
            mat[idx[row.criterion_j], idx[row.criterion_i]] = 1.0 / row.comparison_value
        matrices.append(mat)
    consistency = sheets["AHP_Consistency"]
    crs = consistency[(consistency["year"] == year) & consistency["expert_id"].isin(expert_ids)].set_index("expert_id")["CR"]
    return matrices, crits, crs


def _qualification(sheets: dict[str, pd.DataFrame], entity: str, year: int) -> pd.DataFrame:
    prefix = "SUP" if entity == "supplier" else "BUY"
    qualification = sheets["Qualification"]
    return qualification[(qualification["year"] == year) & qualification["entity_id"].str.startswith(prefix)]


def unqualified_ids(sheets: dict[str, pd.DataFrame], entity: str, year: int) -> list[str]:
    """Companies that fail at least one qualification gate in the given year."""
    qualification = _qualification(sheets, entity, year)
    return sorted(qualification.loc[~qualification["is_qualified"], "entity_id"])


def year_scores(sheets: dict[str, pd.DataFrame], entity: str, year: int) -> pd.DataFrame:
    """Decision matrix of the companies that pass every qualification gate in the given year."""
    ratings = sheets["Supplier_Ratings" if entity == "supplier" else "Buyer_Ratings"]
    qualification = _qualification(sheets, entity, year)
    qualified = qualification.loc[qualification["is_qualified"], "entity_id"]
    return (
        ratings[(ratings["year"] == year) & ratings["entity_id"].isin(qualified)]
        .pivot(index="entity_id", columns="criterion", values="raw_value")
        .reset_index()
        .rename(columns={"entity_id": "ID"})
    )


def print_result(
    entity: str,
    year: int,
    expert_crs: pd.Series,
    result: PipelineResult,
    top: int,
    excluded: list[str],
) -> None:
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
    print("    Total shift = method shift (eigenvector to geometric mean) + fuzzy shift (geometric mean to final weight)")
    print(f"    {'Rank':<5}{'Criterion':<42}{'AHP':>8}{'GM':>8}{'Fuzzy (l, m, u)':>26}{'Final':>8}{'Method':>9}{'Fuzzy':>9}{'Total':>9}")
    for row in result.fuzzy_ahp.comparison_df.itertuples(index=False):
        tfn = f"({row.Fuzzy_L:.4f}, {row.Fuzzy_M:.4f}, {row.Fuzzy_U:.4f})"
        print(
            f"    {row.Rank:<5}{row.Criterion[:40]:<42}{row.AHP_Weight:>8.4f}{row.GM_Weight:>8.4f}{tfn:>26}{row.Fuzzy_Weight:>8.4f}"
            f"{row.Method_Shift:>+9.4f}{row.Fuzzy_Shift:>+9.4f}{row.Shift:>+9.4f}"
        )

    table = result.fuzzy_ahp.comparison_df
    print(f"    Sum of final weights = {table['Fuzzy_Weight'].sum():.4f}; largest shift = {table['Shift'].abs().max():.4f}")

    topsis = result.topsis.reset_index(drop=True)
    vikor = result.vikor.reset_index(drop=True)
    print(f"\n[3] Final rankings using the Fuzzy AHP weights: top {top} of {len(topsis)} qualified companies")
    print(f"    Not ranked, failed a qualification gate ({len(excluded)}): {', '.join(excluded) or 'none'}")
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
    parser.add_argument("--workbook", type=Path, default=None, help="Use an existing generated workbook instead of generating one")
    parser.add_argument("--year", type=int, default=2023, help="Year to analyze (default: 2023)")
    parser.add_argument("--top", type=int, default=10, help="Rankings to print per method (default: 10)")
    args = parser.parse_args()

    sheets = pd.read_excel(args.workbook, sheet_name=None) if args.workbook else generate_sheets(args.seed)
    tfn_delta = float(sheets["Config"].set_index("parameter")["value"]["tfn_delta"])

    engine = MCDMSolverEngine()
    for entity in ("supplier", "buyer"):
        matrices, crits, expert_crs = expert_matrices(sheets, entity, args.year)
        result = engine.run_group_pipeline(matrices, year_scores(sheets, entity, args.year), crits, tfn_delta=tfn_delta)
        print_result(entity, args.year, expert_crs, result, args.top, unqualified_ids(sheets, entity, args.year))


if __name__ == "__main__":
    main()
