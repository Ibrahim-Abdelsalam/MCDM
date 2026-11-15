"""Diagnostic check for VIKOR across multi-year supplier and buyer contexts."""

from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.data_generator import generate_sheets
from app.core.vikor import run_vikor_contexts


def _compute_weighted_sum_spearman(
    ratings_df: pd.DataFrame,
    vikor_df: pd.DataFrame,
    weights: dict[str, float],
    criterion_types: dict[str, str],
    entities_df: pd.DataFrame,
) -> float:
    """Compute mean Spearman rank correlation between VIKOR_Rank and plain weighted-sum rank per context."""
    ind_map = entities_df.set_index("entity_id")["industry"].to_dict()
    df = ratings_df.copy()
    df["industry"] = df["entity_id"].map(ind_map)

    crits = sorted(weights.keys())
    w_arr = np.array([weights[c] for c in crits], dtype=float)
    w_arr = w_arr / w_arr.sum()
    signs = np.array([1.0 if criterion_types[c] == "benefit" else -1.0 for c in crits], dtype=float)

    rhos: list[float] = []
    for ctx_name, grp in vikor_df.groupby("context", sort=False):
        yr = int(grp["year"].iloc[0])
        ent_ids = grp["entity_id"].tolist()
        sub = df[(df["year"] == yr) & (df["entity_id"].isin(ent_ids))]
        piv = sub.pivot(index="entity_id", columns="criterion", values="raw_value").reindex(
            index=ent_ids, columns=crits
        )
        raw = piv.to_numpy(dtype=float)
        ws_score = (raw * signs) @ w_arr
        ws_rank = pd.Series(-ws_score, index=ent_ids).rank(method="min", ascending=True).to_numpy(dtype=float)
        v_rank = grp.set_index("entity_id").loc[ent_ids, "VIKOR_Rank"].to_numpy(dtype=float)

        if np.ptp(ws_rank) == 0 or np.ptp(v_rank) == 0:
            continue
        rho = float(spearmanr(v_rank, ws_rank).statistic)
        if np.isfinite(rho):
            rhos.append(rho)

    return float(np.mean(rhos)) if rhos else float("nan")


def main() -> None:
    seed = 42
    print(f"seed={seed}")
    sheets = generate_sheets(seed=seed)

    criteria_df = sheets["Criteria"]
    qual_df = sheets["Qualification"]

    sides = [
        ("supplier", sheets["Supplier_Ratings"], sheets["Suppliers"]),
        ("buyer", sheets["Buyer_Ratings"], sheets["Buyers"]),
    ]

    for entity_type, ratings_df, entities_df in sides:
        c_sub = criteria_df[criteria_df["entity_type"].str.lower() == entity_type]
        crit_types = {
            str(r.criterion): ("cost" if "cost" in str(r.direction).lower() else "benefit")
            for r in c_sub.itertuples(index=False)
        }
        n_crits = len(crit_types)
        eq_weights = {c: 1.0 / n_crits for c in crit_types}

        out_df, info = run_vikor_contexts(
            ratings_df,
            eq_weights,
            qualification_df=qual_df,
            entities_df=entities_df,
            criteria_df=criteria_df,
            entity_type=entity_type,
            mode="per_year",
            group_by="industry",
            v=0.5,
            return_details=True,
            verbose=True,
        )

        # Assertions (exit 1 on any failure)
        if out_df.empty:
            sys.exit(1)
        if not np.isfinite(out_df["VIKOR_Score"]).all():
            sys.exit(1)
        if float(out_df["VIKOR_Score"].min()) < -1e-12 or float(out_df["VIKOR_Score"].max()) > 1.0 + 1e-12:
            sys.exit(1)
        for _, grp in out_df.groupby("context"):
            if int(grp["VIKOR_Rank"].min()) != 1:
                sys.exit(1)

        counts_per_ctx = out_df.groupby("context")["entity_id"].count().to_numpy(dtype=float)
        num_contexts = int(info["num_contexts"])
        ent_min = int(np.min(counts_per_ctx))
        ent_median = float(np.median(counts_per_ctx))
        ent_max = int(np.max(counts_per_ctx))
        excluded_total = int(sum(info["excluded_unqualified"].values()))
        const_cols_nonempty = {
            ctx: cols for ctx, cols in info["constant_columns"].items() if len(cols) > 0
        }
        skipped = info["skipped_contexts"]
        score_min = float(out_df["VIKOR_Score"].min())
        score_max = float(out_df["VIKOR_Score"].max())
        mean_spearman = _compute_weighted_sum_spearman(
            ratings_df, out_df, eq_weights, crit_types, entities_df
        )

        if not np.isfinite(mean_spearman):
            sys.exit(1)

        print(f"entity_type={entity_type}")
        print(f"num_contexts={num_contexts}")
        print(f"entities_per_context_min={ent_min}")
        print(f"entities_per_context_median={ent_median:.1f}")
        print(f"entities_per_context_max={ent_max}")
        print(f"excluded_unqualified_total={excluded_total}")
        print(f"constant_columns_found={const_cols_nonempty}")
        print(f"skipped_contexts={skipped}")
        print(f"score_min={score_min:.6f}")
        print(f"score_max={score_max:.6f}")
        print(f"mean_spearman_vs_weighted_sum={mean_spearman:.6f}")


if __name__ == "__main__":
    main()
