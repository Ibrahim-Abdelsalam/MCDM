#!/usr/bin/env python3
"""Generate the MCDM platform workbook for a seed. The same seed gives an identical file."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from app.core.data_generator import DEFAULT_TFN_DELTA, generate_workbook


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate the seeded MCDM platform workbook.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default: 42)")
    parser.add_argument("--tfn-delta", type=float, default=DEFAULT_TFN_DELTA, help=f"Written to the Config sheet (default: {DEFAULT_TFN_DELTA})")
    parser.add_argument("--output", type=Path, default=None, help="Output path (default: datasets/syn_data_seed<seed>.xlsx)")
    args = parser.parse_args()

    delta = int(args.tfn_delta) if float(args.tfn_delta).is_integer() else args.tfn_delta
    output = args.output or repo_root / "datasets" / f"syn_data_seed{args.seed}.xlsx"
    print(f"Saved {generate_workbook(output, seed=args.seed, tfn_delta=delta)}")


if __name__ == "__main__":
    main()
