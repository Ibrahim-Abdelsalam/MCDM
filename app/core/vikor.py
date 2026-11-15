"""VIKOR (VlseKriterijumska Optimizacija I Kompromisno Resenje) MCDM solver.

Implements:
1. VIKORSolver: class interface compatible with MCDMSolverEngine and the FastAPI endpoints.
2. vikor(): pure decision-matrix VIKOR function (Opricovic & Tzeng, 2004; Methods.tex):
   - Best/worst ideals per criterion (Eq. 1):
       x_j^+ = max_i x_ij (benefit) | min_i x_ij (cost)
       x_j^- = min_i x_ij (benefit) | max_i x_ij (cost)
   - Weighted normalized regret distance (Eq. 2):
       d_ij = w_j * |x_j^+ - x_ij| / |x_j^+ - x_j^-|   (0 when x_j^+ == x_j^-)
   - Group utility and individual regret (Eq. 3-4):
       S_i = sum_j d_ij,   R_i = max_j d_ij
   - Compromise index and performance score (Eq. 5):
       Q_i = v * (S_i - S^+) / (S^- - S^+) + (1 - v) * (R_i - R^+) / (R^- - R^+)
       VIKOR_Score_i = 1 - Q_i,   0 <= VIKOR_Score_i <= 1
   - Compromise acceptance conditions (C1 acceptable advantage, C2 acceptable stability).
3. run_vikor_contexts(): multi-year and industry-context loader with Stage-1 qualification
   filtering and evaluation modes ("year", "per_year", "window").
4. compare_weighting(): side-by-side comparison of VIKOR under AHP vs. Fuzzy AHP weights.
"""

from __future__ import annotations

from typing import Any, Mapping
import warnings

import numpy as np
import pandas as pd
from scipy.stats import kendalltau, spearmanr

from .criteria import CriteriaConfig

_EPS = 1e-12


def _validate_and_normalize_weights(
    weights: Mapping[str, float],
    available_columns: list[str],
    *,
    warn_on_dropped: bool = True,
) -> tuple[list[str], np.ndarray, dict[str, float]]:
    """Validate weights, drop criteria absent from matrix columns, and re-normalize to sum to 1."""
    if not weights:
        raise ValueError("weights cannot be empty.")

    for name, w in weights.items():
        if isinstance(w, bool) or not isinstance(w, (int, float, np.number)):
            raise ValueError(f"Weight for '{name}' must be numeric (got {w!r}).")
        if not np.isfinite(float(w)) or float(w) < 0.0:
            raise ValueError(f"Weight for '{name}' must be finite and >= 0 (got {w}).")

    criteria_names = [k for k in weights if k in available_columns]
    if not criteria_names:
        raise ValueError("None of the weighted criteria exist in the decision matrix columns.")

    if warn_on_dropped:
        ignored = [k for k, w in weights.items() if k not in available_columns and float(w) > 0.0]
        if ignored:
            warnings.warn(f"Weighted criteria not found in matrix and ignored: {ignored}", UserWarning, stacklevel=3)

    w_arr = np.array([float(weights[k]) for k in criteria_names], dtype=float)
    w_sum = float(w_arr.sum())
    if w_sum <= 0.0:
        raise ValueError("Weights for active criteria must have a strictly positive sum.")
    w_norm = w_arr / w_sum
    norm_dict = {c: float(w_norm[i]) for i, c in enumerate(criteria_names)}
    return criteria_names, w_norm, norm_dict


def _resolve_criterion_types(
    criteria_names: list[str],
    criterion_types: Mapping[str, str] | None,
    *,
    allow_config_fallback: bool = True,
    allow_default_benefit: bool = False,
) -> np.ndarray:
    """Resolve benefit/cost boolean mask for criteria_names."""
    all_criteria: dict[str, dict[str, object]] = {}
    if allow_config_fallback:
        all_criteria = {
            **CriteriaConfig.get_all_criteria("supplier"),
            **CriteriaConfig.get_all_criteria("buyer"),
        }

    is_benefit = np.empty(len(criteria_names), dtype=bool)
    for j, name in enumerate(criteria_names):
        raw_type: Any = None
        if criterion_types is not None and name in criterion_types:
            raw_type = criterion_types[name]
        elif allow_config_fallback and name in all_criteria:
            raw_type = all_criteria[name].get("type")
        elif allow_default_benefit:
            warnings.warn(
                f"Criterion '{name}' not found in criteria_types or CriteriaConfig; defaulting to 'benefit'.",
                UserWarning,
                stacklevel=3,
            )
            raw_type = "benefit"
        else:
            raise ValueError(
                f"Criterion '{name}' has no type in criterion_types or criteria.json. "
                "Specify 'benefit' or 'cost' explicitly."
            )

        ctype = str(raw_type).strip().lower()
        if ctype not in ("benefit", "cost"):
            raise ValueError(f"Criterion '{name}' has unknown type '{ctype}' (expected 'benefit' or 'cost').")
        is_benefit[j] = ctype == "benefit"

    return is_benefit


def compute_compromise_solution(
    ids: list[str],
    s_arr: np.ndarray,
    r_arr: np.ndarray,
    q_arr: np.ndarray,
) -> dict[str, Any]:
    """Evaluate VIKOR Conditions C1 (Acceptable Advantage) and C2 (Acceptable Stability)."""
    q_round = np.round(q_arr, 12)
    order = np.argsort(q_round, kind="stable")
    sorted_ids = [str(ids[i]) for i in order]
    q_sorted = q_round[order]
    m = len(sorted_ids)
    if m == 1:
        return {
            "dq": None,
            "condition_1": True,
            "condition_2": True,
            "group": sorted_ids,
            "status": "unique",
        }
    dq = 1.0 / (m - 1)
    c1 = bool(q_sorted[1] - q_sorted[0] >= dq - _EPS)
    best_idx = int(order[0])
    c2 = bool(
        abs(float(s_arr[best_idx]) - float(np.min(s_arr))) <= _EPS
        or abs(float(r_arr[best_idx]) - float(np.min(r_arr))) <= _EPS
    )
    if c1 and c2:
        group, status = sorted_ids[:1], "unique"
    elif c1:
        group, status = sorted_ids[:2], "pair"
    else:
        group = [i for i, qi in zip(sorted_ids, q_sorted) if qi - q_sorted[0] < dq - _EPS]
        status = "group"
    return {
        "dq": dq,
        "condition_1": c1,
        "condition_2": c2,
        "group": group,
        "status": status,
    }


def vikor(
    X: pd.DataFrame,
    weights: Mapping[str, float],
    criterion_types: Mapping[str, str] | None = None,
    v: float = 0.5,
    *,
    return_details: bool = False,
    score_range: tuple[float, float] | None = (1.0, 10.0),
    context_name: str = "default",
    print_weights: bool = False,
) -> pd.DataFrame | tuple[pd.DataFrame, dict[str, Any]]:
    """Pure VIKOR calculation on a decision matrix DataFrame X.

    Mathematical equations (Opricovic & Tzeng, 2004; Methods.tex):
      1. Ideal best & worst per criterion j:
           x_j^+ = max_i x_ij (benefit) | min_i x_ij (cost)
           x_j^- = min_i x_ij (benefit) | max_i x_ij (cost)
      2. Weighted normalized distance per cell (i, j):
           d_ij = w_j * |x_j^+ - x_ij| / |x_j^+ - x_j^-|   (0 if x_j^+ == x_j^-)
      3. Group utility S_i and individual regret R_i:
           S_i = sum_{j=1}^n d_ij,   R_i = max_{j=1..n} d_ij
      4. Compromise index Q_i and score P_i:
           Q_i = v * (S_i - S^+) / (S^- - S^+) + (1 - v) * (R_i - R^+) / (R^- - R^+)
           VIKOR_Score_i = 1 - Q_i
         When all alternatives are identical on all active criteria (S^- == S^+ and
         R^- == R^+), emits a UserWarning naming the context and sets VIKOR_Score = 0.5
         (Q = 0.5) for all alternatives without adding an epsilon.

    Args:
        X: DataFrame where index is alternative ID (or has an 'ID'/'entity_id' column)
           and columns are criteria.
        weights: Mapping {criterion: weight}, non-negative and finite.
        criterion_types: Mapping {criterion: 'benefit' | 'cost'}. Falls back to
           criteria.json if None; raises ValueError if any criterion type is missing.
        v: Weight of group utility (0 <= v <= 1, default 0.5).
        return_details: If True, returns (result_df, details_dict).
        score_range: Tuple (min_val, max_val) enforced on raw scores (default (1.0, 10.0)).
           Pass None to disable range bounds (e.g., for unscaled textbook examples).
        context_name: Label included in output and warnings.
        print_weights: If True, prints the normalized weights dictionary used.
    """
    if isinstance(v, bool) or not isinstance(v, (int, float, np.number)) or not np.isfinite(float(v)) or not (0.0 <= float(v) <= 1.0):
        raise ValueError(f"v must be a finite number between 0.0 and 1.0 (got {v}).")
    v_val = float(v)

    if not isinstance(X, pd.DataFrame) or X.empty:
        raise ValueError("Decision matrix X must be a non-empty DataFrame.")

    df = X.copy()
    orig_index = df.index
    if "entity_id" in df.columns:
        alt_ids = df["entity_id"].astype(str).tolist()
        df = df.drop(columns=["entity_id"])
    elif "ID" in df.columns:
        alt_ids = df["ID"].astype(str).tolist()
        df = df.drop(columns=["ID"])
    else:
        alt_ids = [str(idx) for idx in df.index]

    criteria_names, w_norm, norm_weight_dict = _validate_and_normalize_weights(
        weights, list(df.columns), warn_on_dropped=True
    )
    if print_weights:
        print(f"normalized_weights={norm_weight_dict}")

    is_benefit = _resolve_criterion_types(
        criteria_names,
        criterion_types,
        allow_config_fallback=True,
        allow_default_benefit=False,
    )

    try:
        raw = df[criteria_names].to_numpy(dtype=float)
    except (ValueError, TypeError) as exc:
        raise ValueError("Decision matrix X contains non-numeric values.") from exc

    if not np.isfinite(raw).all():
        raise ValueError("Decision matrix X contains NaN or infinite values.")

    if score_range is not None:
        lo, hi = float(score_range[0]), float(score_range[1])
        if np.any(raw < lo - _EPS) or np.any(raw > hi + _EPS):
            raise ValueError(
                f"Raw ratings must be within [{lo}, {hi}]; got min={float(raw.min()):.6g}, max={float(raw.max()):.6g}."
            )

    col_min = raw.min(axis=0)
    col_max = raw.max(axis=0)
    best = np.where(is_benefit, col_max, col_min)
    worst = np.where(is_benefit, col_min, col_max)
    span = best - worst

    d_mat = np.zeros_like(raw, dtype=float)
    nonconst = np.abs(span) > _EPS
    d_mat[:, nonconst] = (
        w_norm[nonconst] * np.abs(best[nonconst] - raw[:, nonconst]) / np.abs(span[nonconst])
    )
    constant_columns = [criteria_names[j] for j in range(len(criteria_names)) if not nonconst[j]]

    s_arr = d_mat.sum(axis=1)
    r_arr = d_mat.max(axis=1)

    s_min, s_max = float(s_arr.min()), float(s_arr.max())
    r_min, r_max = float(r_arr.min()), float(r_arr.max())
    s_rng = s_max - s_min
    r_rng = r_max - r_min

    if s_rng <= _EPS and r_rng <= _EPS:
        warnings.warn(
            f"All alternatives in context '{context_name}' have identical S and R; setting VIKOR_Score = 0.5.",
            UserWarning,
            stacklevel=2,
        )
        q_arr = np.full(len(alt_ids), 0.5, dtype=float)
        score_arr = np.full(len(alt_ids), 0.5, dtype=float)
    else:
        s_scaled = np.zeros_like(s_arr) if s_rng <= _EPS else (s_arr - s_min) / s_rng
        r_scaled = np.zeros_like(r_arr) if r_rng <= _EPS else (r_arr - r_min) / r_rng
        q_arr = v_val * s_scaled + (1.0 - v_val) * r_scaled
        score_arr = 1.0 - q_arr

    ranks = (
        pd.Series(np.round(q_arr, 12), index=orig_index)
        .rank(method="min", ascending=True)
        .astype(int)
    )

    out = pd.DataFrame(
        {
            "entity_id": alt_ids,
            "ID": alt_ids,
            "VIKOR_S": s_arr,
            "VIKOR_R": r_arr,
            "VIKOR_Q": q_arr,
            "VIKOR_Score": score_arr,
            "VIKOR_Rank": ranks.to_numpy(),
        },
        index=orig_index,
    )
    out = out.sort_values("VIKOR_Rank", kind="stable")

    if not return_details:
        return out

    compromise = compute_compromise_solution(alt_ids, s_arr, r_arr, q_arr)
    details = {
        "criteria_names": criteria_names,
        "normalized_weights": norm_weight_dict,
        "criterion_types": {criteria_names[j]: ("benefit" if is_benefit[j] else "cost") for j in range(len(criteria_names))},
        "d_matrix": pd.DataFrame(d_mat, index=alt_ids, columns=criteria_names),
        "best": {criteria_names[j]: float(best[j]) for j in range(len(criteria_names))},
        "worst": {criteria_names[j]: float(worst[j]) for j in range(len(criteria_names))},
        "S_plus": s_min,
        "S_minus": s_max,
        "R_plus": r_min,
        "R_minus": r_max,
        "constant_columns": constant_columns,
        "compromise_solution": compromise,
    }
    return out, details


def run_vikor_contexts(
    ratings_df: pd.DataFrame,
    weights: Mapping[str, float],
    *,
    qualification_df: pd.DataFrame | None = None,
    entities_df: pd.DataFrame | None = None,
    criteria_df: pd.DataFrame | None = None,
    criterion_types: Mapping[str, str] | None = None,
    entity_type: str = "supplier",
    mode: str = "per_year",
    year: int | None = None,
    window: tuple[int, int] | list[int] | None = None,
    group_by: str | None = "industry",
    v: float = 0.5,
    score_range: tuple[float, float] | None = (1.0, 10.0),
    return_details: bool = False,
    verbose: bool = True,
) -> pd.DataFrame | tuple[pd.DataFrame, dict[str, Any]]:
    """Filter, pivot, and execute VIKOR across (year, group) evaluation contexts.

    Modes:
      - mode="year": evaluate one chosen year.
      - mode="per_year": evaluate every year independently and return a concatenated table.
      - mode="window" with window=(y0, y1): average raw_value per entity over [y0, y1] for
        entities present in ALL years of the window (using only data with year <= y1), then
        run VIKOR with context year = y1. When used as an ML feature for target year T,
        requires y1 < T.
    """
    if mode not in ("year", "per_year", "window"):
        raise ValueError(f"Unknown mode '{mode}' (expected 'year', 'per_year', or 'window').")
    if group_by not in ("industry", None):
        raise ValueError(f"Unknown group_by '{group_by}' (expected 'industry' or None).")

    # Resolve criterion types from criteria_df if provided and criterion_types not explicitly passed
    resolved_types: dict[str, str] | None = dict(criterion_types) if criterion_types is not None else None
    if resolved_types is None and criteria_df is not None:
        sub = criteria_df
        if "entity_type" in sub.columns:
            sub = sub[sub["entity_type"].str.lower() == entity_type.lower()]
        resolved_types = {
            str(r["criterion"]): ("cost" if "cost" in str(r["direction"]).lower() else "benefit")
            for _, r in sub.iterrows()
        }

    # Manual DataFrame path (ID + criterion columns, no year column)
    if "year" not in ratings_df.columns and ("ID" in ratings_df.columns or "entity_id" in ratings_df.columns):
        _, _, norm_w = _validate_and_normalize_weights(weights, list(ratings_df.columns), warn_on_dropped=False)
        if verbose:
            print(f"weights_used={norm_w}")
            print(f"group_by={group_by}, num_contexts=1")
        if len(ratings_df) < 2:
            empty_df = pd.DataFrame(
                columns=["entity_id", "year", "context", "VIKOR_S", "VIKOR_R", "VIKOR_Q", "VIKOR_Score", "VIKOR_Rank"]
            )
            info = {
                "contexts": {},
                "skipped_contexts": [{"context": "manual", "reason": "fewer than 2 alternatives", "count": len(ratings_df)}],
                "excluded_unqualified": {"manual": 0},
                "constant_columns": {},
                "weights_used": norm_w,
            }
            return (empty_df, info) if return_details else empty_df

        res_df, det = vikor(
            ratings_df,
            weights,
            resolved_types,
            v=v,
            return_details=True,
            score_range=score_range,
            context_name="manual",
            print_weights=False,
        )
        res_df["year"] = None
        res_df["context"] = "manual"
        cols = ["entity_id", "year", "context", "VIKOR_S", "VIKOR_R", "VIKOR_Q", "VIKOR_Score", "VIKOR_Rank"]
        res_df = res_df[cols]
        info = {
            "contexts": {"manual": det},
            "skipped_contexts": [],
            "excluded_unqualified": {"manual": 0},
            "constant_columns": {"manual": det["constant_columns"]},
            "weights_used": det["normalized_weights"],
        }
        return (res_df, info) if return_details else res_df

    required_cols = {"entity_id", "year", "criterion", "raw_value"}
    if not required_cols.issubset(ratings_df.columns):
        raise ValueError(f"ratings_df must contain columns {sorted(required_cols)}.")

    df = ratings_df.copy()
    prefix = "SUP" if entity_type.lower() == "supplier" else "BUY"
    if df["entity_id"].str.startswith(prefix).any():
        df = df[df["entity_id"].str.startswith(prefix)].copy()

    # Attach industry if group_by == "industry"
    if group_by == "industry":
        if "industry" not in df.columns:
            if entities_df is not None and {"entity_id", "industry"}.issubset(entities_df.columns):
                ind_map = entities_df.set_index("entity_id")["industry"].to_dict()
                df["industry"] = df["entity_id"].map(ind_map)
            elif "scenario_id" in df.columns:
                df["industry"] = df["scenario_id"].astype(str).str.split("-").str[-1]
            else:
                raise ValueError("group_by='industry' requires an 'industry' column or entities_df with 'industry'.")

    # Validate weights once up front and print
    avail_crits = sorted(df["criterion"].astype(str).unique().tolist())
    active_crits, _, norm_w = _validate_and_normalize_weights(weights, avail_crits, warn_on_dropped=True)
    if verbose:
        print(f"weights_used={norm_w}")

    # Build qualification lookup {(entity_id, year): bool}
    qual_lookup: dict[tuple[str, int], bool] | None = None
    if qualification_df is not None and {"entity_id", "year", "is_qualified"}.issubset(qualification_df.columns):
        qsub = qualification_df
        if qsub["entity_id"].str.startswith(prefix).any():
            qsub = qsub[qsub["entity_id"].str.startswith(prefix)]
        qual_lookup = {
            (str(r.entity_id), int(r.year)): bool(r.is_qualified)
            for r in qsub.itertuples(index=False)
        }
    elif "gate_status" in df.columns:
        # Derive per-(entity_id, year) qualification from gate_status != "fail"
        failed = set(
            df.loc[df["gate_status"].astype(str).str.lower() == "fail", ["entity_id", "year"]]
            .itertuples(index=False, name=None)
        )
        all_pairs = set(df[["entity_id", "year"]].itertuples(index=False, name=None))
        qual_lookup = {(str(e), int(y)): ((e, y) not in failed) for e, y in all_pairs}

    # Build list of (eval_year, group_label, sub_df_for_window_or_year)
    all_years = sorted(int(y) for y in df["year"].unique())
    if mode == "year":
        if year is None:
            raise ValueError("year must be specified when mode='year'.")
        target_years = [int(year)]
    elif mode == "per_year":
        target_years = all_years
    else:  # mode == "window"
        if window is None or len(window) != 2:
            raise ValueError("window=(y0, y1) must be provided when mode='window'.")
        y0, y1 = int(window[0]), int(window[1])
        if y0 > y1:
            raise ValueError(f"Invalid window ({y0}, {y1}): y0 must be <= y1.")
        target_years = [y1]
        if verbose:
            print(f"window=({y0}, {y1})")

    context_Result_frames: list[pd.DataFrame] = []
    context_details: dict[str, dict[str, Any]] = {}
    skipped_contexts: list[dict[str, Any]] = []
    excluded_unqualified: dict[str, int] = {}
    constant_columns_by_ctx: dict[str, list[str]] = {}
    window_drop_stats: dict[str, dict[str, int]] = {}

    # Enumerate contexts
    groups = sorted(df["industry"].dropna().astype(str).unique().tolist()) if group_by == "industry" else ["ALL"]
    total_contexts = len(target_years) * len(groups)
    if verbose:
        print(f"group_by={group_by}, num_contexts={total_contexts}")

    for eval_yr in target_years:
        for grp in groups:
            ctx_label = f"{eval_yr}_{grp}" if group_by == "industry" else f"{eval_yr}"

            if mode in ("year", "per_year"):
                sub = df[df["year"] == eval_yr]
                if group_by == "industry":
                    sub = sub[sub["industry"].astype(str) == grp]

                entities_in_sub = sorted(sub["entity_id"].astype(str).unique().tolist())
                if qual_lookup is not None:
                    qualified_ids = [e for e in entities_in_sub if qual_lookup.get((e, eval_yr), True)]
                    excluded_cnt = len(entities_in_sub) - len(qualified_ids)
                else:
                    qualified_ids = entities_in_sub
                    excluded_cnt = 0
                excluded_unqualified[ctx_label] = excluded_cnt

                sub_qual = sub[sub["entity_id"].isin(qualified_ids)]
                pivoted = (
                    sub_qual.pivot(index="entity_id", columns="criterion", values="raw_value")
                    .reindex(columns=active_crits)
                    .dropna(how="any")
                )
            else:
                # mode == "window": strictly year in [y0, y1] (never > y1)
                y0, y1 = int(window[0]), int(window[1])  # type: ignore[index]
                expected_years = [y for y in all_years if y0 <= y <= y1]
                if not expected_years or y0 not in all_years or y1 not in all_years:
                    expected_years = list(range(y0, y1 + 1))

                sub = df[(df["year"] >= y0) & (df["year"] <= y1)]
                if group_by == "industry":
                    sub = sub[sub["industry"].astype(str) == grp]

                # Filter to qualified entities per (entity_id, year) first
                if qual_lookup is not None:
                    all_ents_yr = set(sub["entity_id"].astype(str).unique())
                    # Filter rows where entity is qualified in that row's year and in y1
                    valid_rows = [
                        qual_lookup.get((str(r.entity_id), int(r.year)), True)
                        and qual_lookup.get((str(r.entity_id), y1), True)
                        for r in sub.itertuples(index=False)
                    ]
                    sub_qual = sub[valid_rows]
                    qual_ents = set(sub_qual["entity_id"].astype(str).unique())
                    excluded_unqualified[ctx_label] = len(all_ents_yr - qual_ents)
                else:
                    sub_qual = sub
                    excluded_unqualified[ctx_label] = 0

                before_window = int(sub_qual["entity_id"].nunique())
                years_per_entity = sub_qual.groupby("entity_id")["year"].nunique()
                complete_ids = sorted(years_per_entity[years_per_entity == len(expected_years)].index.astype(str).tolist())
                dropped_missing = before_window - len(complete_ids)
                remaining_cnt = len(complete_ids)
                window_drop_stats[ctx_label] = {
                    "before_window": before_window,
                    "dropped_missing_years": dropped_missing,
                    "remaining": remaining_cnt,
                }
                if verbose:
                    print(
                        f"context={ctx_label}: before_window={before_window}, "
                        f"dropped_missing_years={dropped_missing}, remaining={remaining_cnt}"
                    )

                sub_complete = sub_qual[sub_qual["entity_id"].isin(complete_ids)]
                pivoted = (
                    sub_complete.groupby(["entity_id", "criterion"])["raw_value"]
                    .mean()
                    .unstack("criterion")
                    .reindex(columns=active_crits)
                    .dropna(how="any")
                )

            if len(pivoted) < 2:
                skipped_contexts.append(
                    {
                        "context": ctx_label,
                        "year": eval_yr,
                        "group": grp,
                        "count": int(len(pivoted)),
                        "reason": "fewer than 2 qualified alternatives",
                    }
                )
                continue

            res_df, det = vikor(
                pivoted,
                norm_w,
                resolved_types,
                v=v,
                return_details=True,
                score_range=score_range,
                context_name=ctx_label,
                print_weights=False,
            )
            res_df["year"] = eval_yr
            res_df["context"] = ctx_label
            cols = ["entity_id", "year", "context", "VIKOR_S", "VIKOR_R", "VIKOR_Q", "VIKOR_Score", "VIKOR_Rank"]
            context_Result_frames.append(res_df[cols].reset_index(drop=True))
            context_details[ctx_label] = det
            constant_columns_by_ctx[ctx_label] = det["constant_columns"]

    if context_Result_frames:
        final_df = pd.concat(context_Result_frames, ignore_index=True)
    else:
        final_df = pd.DataFrame(
            columns=["entity_id", "year", "context", "VIKOR_S", "VIKOR_R", "VIKOR_Q", "VIKOR_Score", "VIKOR_Rank"]
        )

    info = {
        "contexts": context_details,
        "skipped_contexts": skipped_contexts,
        "excluded_unqualified": excluded_unqualified,
        "constant_columns": constant_columns_by_ctx,
        "window_stats": window_drop_stats,
        "weights_used": norm_w,
        "group_by": group_by,
        "num_contexts": len(context_details),
    }
    return (final_df, info) if return_details else final_df


def compare_weighting(
    loader_args: Mapping[str, Any],
    weights_ahp: Mapping[str, float],
    weights_fuzzy: Mapping[str, float],
    *,
    v: float = 0.5,
) -> dict[str, Any]:
    """Run VIKOR separately with AHP weights and Fuzzy AHP weights on identical contexts and compare."""
    if not weights_ahp or not weights_fuzzy:
        raise ValueError("Both weights_ahp and weights_fuzzy must be non-empty.")
    if set(weights_ahp.keys()) != set(weights_fuzzy.keys()):
        raise ValueError(
            f"weights_ahp and weights_fuzzy must have the exact same criterion set; "
            f"diff={set(weights_ahp.keys()) ^ set(weights_fuzzy.keys())}."
        )

    crit_list = list(weights_ahp.keys())
    _, w_ahp_arr, w_ahp_norm = _validate_and_normalize_weights(weights_ahp, crit_list, warn_on_dropped=False)
    _, w_fahp_arr, w_fahp_norm = _validate_and_normalize_weights(weights_fuzzy, crit_list, warn_on_dropped=False)

    weights_table = pd.DataFrame(
        {
            "criterion": crit_list,
            "w_AHP": [w_ahp_norm[c] for c in crit_list],
            "w_FAHP": [w_fahp_norm[c] for c in crit_list],
            "diff": [w_ahp_norm[c] - w_fahp_norm[c] for c in crit_list],
        }
    )

    kwargs = dict(loader_args)
    kwargs.pop("weights", None)
    kwargs["v"] = v
    kwargs["return_details"] = False
    kwargs.setdefault("verbose", False)

    df_ahp = run_vikor_contexts(weights=w_ahp_norm, **kwargs)
    df_fahp = run_vikor_contexts(weights=w_fahp_norm, **kwargs)

    merged = pd.merge(
        df_ahp.rename(
            columns={
                "VIKOR_S": "S_AHP",
                "VIKOR_R": "R_AHP",
                "VIKOR_Q": "Q_AHP",
                "VIKOR_Score": "score_AHP",
                "VIKOR_Rank": "rank_AHP",
            }
        ),
        df_fahp.rename(
            columns={
                "VIKOR_S": "S_FAHP",
                "VIKOR_R": "R_FAHP",
                "VIKOR_Q": "Q_FAHP",
                "VIKOR_Score": "score_FAHP",
                "VIKOR_Rank": "rank_FAHP",
            }
        ),
        on=["entity_id", "year", "context"],
        how="inner",
    )
    merged["rank_diff"] = merged["rank_AHP"] - merged["rank_FAHP"]

    ctx_rows: list[dict[str, Any]] = []
    for ctx_name, grp in merged.groupby("context", sort=False):
        m_cnt = len(grp)
        r_a = grp["rank_AHP"].to_numpy(dtype=float)
        r_f = grp["rank_FAHP"].to_numpy(dtype=float)
        if np.ptp(r_a) == 0 and np.ptp(r_f) == 0:
            rho, tau = 1.0, 1.0
        elif np.ptp(r_a) == 0 or np.ptp(r_f) == 0:
            rho, tau = 0.0, 0.0
        else:
            rho = float(spearmanr(r_a, r_f).statistic)
            tau = float(kendalltau(r_a, r_f).statistic)

        top1_a = set(grp.loc[grp["rank_AHP"] == 1, "entity_id"])
        top1_f = set(grp.loc[grp["rank_FAHP"] == 1, "entity_id"])
        same_top1 = bool(top1_a == top1_f)

        k3 = min(3, m_cnt)
        k5 = min(5, m_cnt)
        top3_a = set(grp.nsmallest(k3, "rank_AHP")["entity_id"])
        top3_f = set(grp.nsmallest(k3, "rank_FAHP")["entity_id"])
        top5_a = set(grp.nsmallest(k5, "rank_AHP")["entity_id"])
        top5_f = set(grp.nsmallest(k5, "rank_FAHP")["entity_id"])

        ctx_rows.append(
            {
                "context": ctx_name,
                "m": m_cnt,
                "spearman_rho": rho,
                "kendall_tau": tau,
                "same_top1": same_top1,
                "top3_overlap": len(top3_a & top3_f) / float(k3) if k3 > 0 else 1.0,
                "top5_overlap": len(top5_a & top5_f) / float(k5) if k5 > 0 else 1.0,
            }
        )

    context_metrics_df = pd.DataFrame(ctx_rows)
    if not context_metrics_df.empty:
        summary_metrics = {
            "mean_spearman_rho": float(context_metrics_df["spearman_rho"].mean()),
            "mean_kendall_tau": float(context_metrics_df["kendall_tau"].mean()),
            "same_top1_rate": float(context_metrics_df["same_top1"].mean()),
            "mean_top3_overlap": float(context_metrics_df["top3_overlap"].mean()),
            "mean_top5_overlap": float(context_metrics_df["top5_overlap"].mean()),
            "num_contexts": int(len(context_metrics_df)),
        }
    else:
        summary_metrics = {
            "mean_spearman_rho": float("nan"),
            "mean_kendall_tau": float("nan"),
            "same_top1_rate": float("nan"),
            "mean_top3_overlap": float("nan"),
            "mean_top5_overlap": float("nan"),
            "num_contexts": 0,
        }

    return {
        "rankings": merged,
        "weights": weights_table,
        "context_metrics": context_metrics_df,
        "summary": summary_metrics,
    }


class VIKORSolver:
    """Solve using VIKOR method with configurable v parameter."""

    def __init__(self) -> None:
        """Initialize the VIKOR solver."""

    def solve(
        self,
        weight_vector: dict[str, float],
        scores_df: pd.DataFrame,
        v: float = 0.5,
        criteria_types: dict[str, str] | None = None,
    ) -> pd.DataFrame:
        """
        Solve using VIKOR: compromise ranking based on group utility and regret.

        Args:
            weight_vector: dict mapping criterion names to weights
            scores_df: DataFrame with ID column and criterion score columns
            v: weight of group utility (0 <= v <= 1, default 0.5)
            criteria_types: optional dict mapping criterion names to "benefit" or "cost"

        Returns:
            DataFrame with columns:
            [ID, VIKOR_Score, VIKOR_Rank, VIKOR_S, VIKOR_R, VIKOR_Q]
            where VIKOR_Score = 1 - Q (higher is better) and rank 1 = lowest Q.
        """
        if not 0.0 <= v <= 1.0:
            raise ValueError("v must be between 0.0 and 1.0.")
        if "ID" not in scores_df.columns:
            raise ValueError("scores_df must contain an 'ID' column.")
        if scores_df.empty:
            raise ValueError("scores_df must contain at least one alternative.")

        for name, w in weight_vector.items():
            if not np.isfinite(w) or w < 0:
                raise ValueError(f"Weight for '{name}' must be finite and >= 0 (got {w}).")

        criteria_names = [k for k in weight_vector if k in scores_df.columns]
        if not criteria_names:
            raise ValueError("None of the weighted criteria exist in scores_df.")

        ignored = [k for k, w in weight_vector.items() if k not in scores_df.columns and w > 0]
        if ignored:
            warnings.warn(f"Weighted criteria not found in scores_df and ignored: {ignored}")

        weights = np.array([weight_vector[k] for k in criteria_names], dtype=float)
        if weights.sum() <= 0:
            raise ValueError("Weights must have a positive sum.")
        weights = weights / weights.sum()

        raw = scores_df[criteria_names].to_numpy(dtype=float)
        if not np.isfinite(raw).all():
            raise ValueError("scores_df contains NaN or infinite values.")

        is_benefit = _resolve_criterion_types(
            criteria_names,
            criteria_types,
            allow_config_fallback=True,
            allow_default_benefit=True,
        )

        col_min, col_max = raw.min(axis=0), raw.max(axis=0)
        best = np.where(is_benefit, col_max, col_min)
        worst = np.where(is_benefit, col_min, col_max)
        span = best - worst

        d = np.zeros_like(raw)
        nonconst = np.abs(span) > _EPS
        d[:, nonconst] = (
            weights[nonconst] * np.abs(best[nonconst] - raw[:, nonconst]) / np.abs(span[nonconst])
        )

        s = d.sum(axis=1)
        r = d.max(axis=1)

        def _scale(a: np.ndarray) -> np.ndarray:
            rng = a.max() - a.min()
            return np.zeros_like(a) if rng <= _EPS else (a - a.min()) / rng

        q = v * _scale(s) + (1.0 - v) * _scale(r)

        result = scores_df[["ID"]].copy()
        result["VIKOR_Score"] = 1.0 - q
        result["VIKOR_Rank"] = (
            pd.Series(np.round(q, 12), index=result.index).rank(method="min").astype(int)
        )
        result["VIKOR_S"] = s
        result["VIKOR_R"] = r
        result["VIKOR_Q"] = q

        return result.sort_values("VIKOR_Rank", kind="stable")

    def compromise_solution(self, result: pd.DataFrame) -> dict[str, Any]:
        """Apply the two VIKOR acceptance conditions to the output of solve()."""
        return compute_compromise_solution(
            list(result["ID"]),
            result["VIKOR_S"].to_numpy(dtype=float),
            result["VIKOR_R"].to_numpy(dtype=float),
            result["VIKOR_Q"].to_numpy(dtype=float),
        )
