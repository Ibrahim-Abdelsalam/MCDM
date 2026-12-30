#!/usr/bin/env python3
"""Match the buyers and suppliers of one industry and year: scores by three methods, Gale-Shapley and the 0-1 model."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from app.core.data_generator import DEFAULT_BUYERS, DEFAULT_INDUSTRY, DEFAULT_SUPPLIERS, generate_sheets
from app.core.matching import METHODS, build_instance, gale_shapley, method_agreement, solve_ip, yearly_scores
from app.core.matching.market import BUYER_PLACES, SUPPLIER_PLACES
from app.core.matching.scores import YEAR_WEIGHTS


def main() -> None:
    parser = argparse.ArgumentParser(description="Score and match one generated market.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--workbook", type=Path, help="Use an existing generated workbook instead of generating one")
    parser.add_argument("--suppliers", type=int, default=DEFAULT_SUPPLIERS)
    parser.add_argument("--buyers", type=int, default=DEFAULT_BUYERS)
    parser.add_argument("--industry", default=DEFAULT_INDUSTRY)
    parser.add_argument("--year", type=int, default=2023, help="Matching year; the two years before it are used too (default: 2023)")
    parser.add_argument("--year-weights", type=float, nargs=3, default=YEAR_WEIGHTS, metavar=("OLDEST", "MIDDLE", "LATEST"))
    parser.add_argument("--method", choices=METHODS, help="Show the pairs of this ranking method only")
    parser.add_argument("--buyer-places", type=int, default=BUYER_PLACES)
    parser.add_argument("--supplier-places", type=int, default=SUPPLIER_PLACES)
    parser.add_argument("--omega", type=float, default=0.5, help="Weight of the buyers' satisfaction (default: 0.5)")
    args = parser.parse_args()

    if args.workbook:
        sheets = pd.read_excel(args.workbook, sheet_name=None)
    else:
        sheets = generate_sheets(args.seed, n_suppliers=args.suppliers, n_buyers=args.buyers, industry=args.industry)
    scores = yearly_scores(sheets, args.year, args.industry)
    print(f"{args.industry} {args.year}: {len(scores.buyers)} buyers with {args.buyer_places} places, {len(scores.suppliers)} suppliers with {args.supplier_places}")
    print(f"Years {scores.years} weighted {tuple(args.year_weights)}\n")
    print("Agreement of the ranking methods (average Spearman correlation of the companies' orders)")
    print(method_agreement(scores, args.year_weights).round(2).to_string(index=False))

    chosen = {}
    for method in [args.method] if args.method else METHODS:
        market = build_instance(
            scores, method, sheets["Terminated_Pairs"], year_weights=args.year_weights,
            buyer_places=args.buyer_places, supplier_places=args.supplier_places, omega=args.omega,
        )
        results = [solve_ip(market), gale_shapley(market, "buyers"), gale_shapley(market, "suppliers"), solve_ip(market, stable=False)]
        chosen[method] = results[0]
        print(f"\n{method}: {int(market.acceptable.sum())} of {market.acceptable.size} pairs are acceptable")
        for result in results:
            print(f"  {result.method:<38} pairs {len(result.pairs):>3}   buyers {result.buyer_total:>7.3f}   suppliers {result.supplier_total:>7.3f}   Z {result.objective:>7.3f}   blocking pairs {len(result.blocking)}")
        for buyer in market.buyers:
            print(f"    {buyer}: {', '.join(s for b, s in results[0].pairs if b == buyer) or '-'}")
        alone = [s for s in market.suppliers if s not in {s for _, s in results[0].pairs}]
        print(f"    Suppliers without a buyer: {', '.join(alone) or 'none'}")

    names = list(chosen)
    if len(names) > 1:
        print("\nPairs that two methods share (0-1 model)")
        for i, first in enumerate(names):
            for second in names[i + 1 :]:
                a, b = set(chosen[first].pairs), set(chosen[second].pairs)
                print(f"  {first} and {second}: {len(a & b)} of {max(len(a), len(b))}")


if __name__ == "__main__":
    main()
