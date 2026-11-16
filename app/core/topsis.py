"""TOPSIS (Technique for Order Preference by Similarity to Ideal Solution) MCDM solver.

Implements the six-step TOPSIS procedure for ranking alternatives in multi-criteria
decision-making problems. The core function ``topsis()`` is a pure mathematical
operation that accepts a decision matrix, weight vector, and criterion types.
Separate loader and orchestrator functions handle data sourcing, filtering, and
multi-context evaluation.

Mathematical reference (equations cited in docstrings):
    Hwang, C.-L. & Yoon, K. (1981). Multiple Attribute Decision Making:
    Methods and Applications. Springer-Verlag, Berlin/Heidelberg.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd
from scipy import stats as scipy_stats

from .criteria import CriteriaConfig

_EPS = 1e-12


# ---------------------------------------------------------------------------
# Core TOPSIS
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TOPSISResult:
    """Full output of one TOPSIS evaluation on a single context."""

    scores: pd.DataFrame          # entity_id, S_plus, S_minus, TOPSIS_Score, TOPSIS_Rank
    constant_columns: list[str]   # criteria whose weighted values were identical
    weights_used: np.ndarray      # final weight vector (sum = 1)
    criteria_order: list[str]     # criterion names in column order
    context_label: str            # descriptive label for the evaluation context

    # Optional intermediates (populated when return_details=True)
    X: pd.DataFrame | None = None              # raw decision matrix DataFrame (index=entity_id, columns=criteria)
    N: np.ndarray | None = None                # vector-normalised matrix
    V: np.ndarray | None = None                # weighted normalised matrix
    V_plus: np.ndarray | None = None           # ideal best per column
    V_minus: np.ndarray | None = None          # ideal worst per column


def topsis(
    X: pd.DataFrame,
    weights: dict[str, float],
    criterion_types: dict[str, str],
    *,
    return_details: bool = False,
    context_label: str = "",
    validate_range: bool = True,
) -> TOPSISResult:
    """Run TOPSIS on a decision matrix.

    The core function is method-agnostic: it accepts a plain DataFrame (index =
    alternative ID, columns = criteria) and knows nothing about CSVs, years, or
    how weights were produced.

    Parameters
    ----------
    X : pd.DataFrame
        Decision matrix. Index = alternative IDs, columns = criteria.
        Values must be finite floats. By default, values are validated to be
        within the documented scale [1, 10].
    weights : dict[str, float]
        {criterion_name: weight}. Weights must be finite and >= 0. Criteria absent
        from *X* are dropped and the remaining weights are re-normalised to sum to 1.
        The final weights used are printed and returned.
    criterion_types : dict[str, str]
        {criterion_name: "benefit" | "cost"}. Every column of *X* must have an entry;
        a missing entry raises ``ValueError``.
    return_details : bool
        If True, the returned ``TOPSISResult`` includes intermediate matrices (X, N, V,
        V+, V-) for inspection in the UI or thesis.
    context_label : str
        Descriptive label for this evaluation context (e.g. "2023 / Pharmaceutical").
    validate_range : bool
        If True (default), validates that raw ratings fall within the documented
        scale [1, 10]. Can be disabled for textbook examples (e.g., phone prices)
        or mathematical property checks.

    Returns
    -------
    TOPSISResult
        Contains the ranked DataFrame and optional intermediates.

    Raises
    ------
    ValueError
        On invalid inputs (negative weight, NaN score, missing type, values outside
        [1, 10] when validate_range=True, empty frame, etc.).

    Notes
    -----
    Steps:
    1. Vector normalisation, per column:
       ``r_ij = x_ij / sqrt( sum_i x_ij^2 )``
       If a column norm is 0, that column contributes 0 and is reported.

    2. Weighted normalised matrix: ``v_ij = w_j * r_ij``

    3. Ideal best / worst, per column:
       - benefit: V+_j = max_i v_ij,  V-_j = min_i v_ij
       - cost:    V+_j = min_i v_ij,  V-_j = max_i v_ij
       Cost criteria are NOT inverted in the data; they are handled only here.

    4. Euclidean distances:
       ``S+_i = sqrt( sum_j (v_ij - V+_j)^2 )``
       ``S-_i = sqrt( sum_j (v_ij - V-_j)^2 )``

    5. Performance score: ``P_i = S-_i / (S+_i + S-_i)``,  0 <= P_i <= 1.
       When S+ + S- == 0 for ALL alternatives (identical rows), P = 0.5 with a
       warning. No epsilon is added.

    6. Rank descending by P; ties get the same rank (method="min").
    """
    # ── Input validation ──────────────────────────────────────────────────
    if X.empty:
        raise ValueError("Decision matrix X must contain at least one alternative.")

    if not weights:
        raise ValueError("weights dict cannot be empty.")

    for name, w in weights.items():
        if not np.isfinite(w):
            raise ValueError(f"Weight for '{name}' must be finite (got {w}).")
        if w < 0:
            raise ValueError(f"Weight for '{name}' must be >= 0 (got {w}).")

    # Align weights to columns present in X; drop missing, re-normalise
    criteria_order = [c for c in X.columns if c in weights]
    if not criteria_order:
        raise ValueError("None of the weighted criteria exist in the decision matrix.")

    dropped = [c for c in weights if c not in X.columns and weights[c] > 0]
    if dropped:
        print(f"  [topsis] Criteria in weights but absent from matrix (dropped): {dropped}")

    w_arr = np.array([weights[c] for c in criteria_order], dtype=float)
    if w_arr.sum() <= 0:
        raise ValueError("Weights must have a positive sum after dropping missing criteria.")
    w_arr = w_arr / w_arr.sum()
    assert abs(w_arr.sum() - 1.0) < 1e-9, f"Weight sum after normalisation: {w_arr.sum()}"

    # Validate criterion types (no silent default)
    is_cost = np.empty(len(criteria_order), dtype=bool)
    for j, cname in enumerate(criteria_order):
        if cname not in criterion_types:
            raise ValueError(
                f"Criterion '{cname}' has no type entry in criterion_types. "
                "Every column of the decision matrix must have an explicit 'benefit' or 'cost' type."
            )
        ctype = str(criterion_types[cname]).strip().lower()
        if ctype not in ("benefit", "cost"):
            raise ValueError(f"Criterion '{cname}' has unknown type '{ctype}'; expected 'benefit' or 'cost'.")
        is_cost[j] = ctype == "cost"

    # Extract numeric matrix and validate
    raw_X = X[criteria_order].to_numpy(dtype=float)
    if not np.isfinite(raw_X).all():
        raise ValueError("Decision matrix contains NaN or infinite values.")

    if validate_range:
        if raw_X.min() < 1.0 or raw_X.max() > 10.0:
            raise ValueError(
                f"Raw ratings must be within [1, 10]; got min={raw_X.min():.4f}, max={raw_X.max():.4f}."
            )

    m, n = raw_X.shape
    print(f"  [topsis] Context: {context_label or '(unlabelled)'}")
    print(f"  [topsis] Alternatives: {m}, Criteria: {n}")
    print(f"  [topsis] Weights: {dict(zip(criteria_order, w_arr.round(4)))}")

    # ── Step 1: Vector normalisation (per column) ─────────────────────────
    col_norms = np.sqrt((raw_X ** 2).sum(axis=0))
    zero_norm_cols = [criteria_order[j] for j in range(n) if col_norms[j] == 0]
    if zero_norm_cols:
        print(f"  [topsis] WARNING: Zero-norm columns (contribute 0): {zero_norm_cols}")

    N_mat = np.zeros_like(raw_X)
    nonzero = col_norms > 0
    N_mat[:, nonzero] = raw_X[:, nonzero] / col_norms[nonzero]

    # ── Step 2: Weighted normalised matrix ────────────────────────────────
    V_mat = N_mat * w_arr[np.newaxis, :]

    # ── Detect constant columns ───────────────────────────────────────────
    constant_cols: list[str] = []
    for j in range(n):
        if V_mat[:, j].max() == V_mat[:, j].min():
            constant_cols.append(criteria_order[j])
    if constant_cols:
        print(f"  [topsis] Constant columns (V+ == V-, contribute 0 to both S+/S-): {constant_cols}")

    # ── Step 3: Ideal best (V+) and ideal worst (V-) per column ───────────
    V_plus = np.where(is_cost, V_mat.min(axis=0), V_mat.max(axis=0))
    V_minus = np.where(is_cost, V_mat.max(axis=0), V_mat.min(axis=0))

    # ── Step 4: Euclidean distances ───────────────────────────────────────
    S_plus = np.sqrt(((V_mat - V_plus) ** 2).sum(axis=1))
    S_minus = np.sqrt(((V_mat - V_minus) ** 2).sum(axis=1))

    # ── Step 5: Performance score ─────────────────────────────────────────
    denom = S_plus + S_minus
    if np.all(denom == 0):
        warnings.warn(
            f"All alternatives are identical in context '{context_label}'; setting P = 0.5.",
            UserWarning,
            stacklevel=2,
        )
        P = np.full(m, 0.5)
    else:
        P = np.where(denom == 0, 0.5, S_minus / denom)

    # ── Step 6: Rank (descending by P, ties = same rank via method='min') ──
    ranks = pd.Series(P, index=X.index).rank(method="min", ascending=False).astype(int)

    result_df = pd.DataFrame(
        {
            "entity_id": X.index,
            "S_plus": S_plus,
            "S_minus": S_minus,
            "TOPSIS_Score": P,
            "TOPSIS_Rank": ranks.values,
        },
        index=X.index,
    ).sort_values("TOPSIS_Rank", kind="stable")

    return TOPSISResult(
        scores=result_df,
        constant_columns=constant_cols,
        weights_used=w_arr,
        criteria_order=criteria_order,
        context_label=context_label,
        X=X[criteria_order].copy() if return_details else None,
        N=N_mat if return_details else None,
        V=V_mat if return_details else None,
        V_plus=V_plus if return_details else None,
        V_minus=V_minus if return_details else None,
    )


# ---------------------------------------------------------------------------
# Data loader — builds decision matrices from the dataset CSVs
# ---------------------------------------------------------------------------

def _load_csv(dataset_dir: Path, name: str) -> pd.DataFrame:
    """Load a CSV from the dataset directory; raise FileNotFoundError on missing."""
    path = dataset_dir / f"{name}.csv"
    if not path.exists():
        raise FileNotFoundError(f"Required CSV not found: {path}")
    return pd.read_csv(path)


def _resolve_criterion_types(entity_type: str, dataset_dir: Path | str | None = None) -> dict[str, str]:
    """Build a {criterion: 'benefit'|'cost'} dict from Criteria.csv or criteria.json.

    Raises ValueError if any criterion has no registered type.
    """
    if dataset_dir is not None:
        criteria_csv_path = Path(dataset_dir) / "Criteria.csv"
        if criteria_csv_path.exists():
            cdf = pd.read_csv(criteria_csv_path)
            if "entity_type" in cdf.columns and "criterion" in cdf.columns and "direction" in cdf.columns:
                subset = cdf[cdf["entity_type"].astype(str).str.strip().str.lower() == entity_type.strip().lower()]
                types: dict[str, str] = {}
                for _, row in subset.iterrows():
                    d = str(row["direction"]).strip().lower()
                    types[str(row["criterion"])] = "cost" if d.startswith("cost") else "benefit"
                if types:
                    return types

    all_criteria = CriteriaConfig.get_all_criteria(entity_type)
    types = {}
    for cname, info in all_criteria.items():
        ctype = info.get("type")
        if ctype is None:
            raise ValueError(
                f"Criterion '{cname}' has no 'type' entry in criteria.json for entity_type='{entity_type}'."
            )
        types[cname] = str(ctype).strip().lower()
    return types


def load_decision_matrix(
    entity_type: str,
    dataset_dir: str | Path,
    *,
    year: int | None = None,
    group_by: Literal["industry"] | None = "industry",
) -> list[tuple[str, int, pd.DataFrame]]:
    """Load and pivot ratings into per-context decision matrices.

    Parameters
    ----------
    entity_type : str
        ``"supplier"`` or ``"buyer"``.
    dataset_dir : str | Path
        Path to the dataset folder containing ``Supplier_Ratings.csv`` /
        ``Buyer_Ratings.csv`` and ``Suppliers.csv`` / ``Buyers.csv``.
    year : int | None
        Evaluation year. If *None*, uses the latest year in the ratings.
    group_by : "industry" | None
        ``"industry"`` (default) groups alternatives by industry. ``None``
        evaluates all qualified entities in one matrix.

    Returns
    -------
    list of (context_label, year, X)
        Each tuple holds the context description, the evaluation year, and a
        decision matrix (index = entity_id, columns = criteria) ready for
        ``topsis()``. Contexts with fewer than 2 alternatives are skipped
        and reported.
    """
    dataset_dir = Path(dataset_dir)
    entity_type = entity_type.strip().lower()
    if entity_type not in ("supplier", "buyer"):
        raise ValueError(f"entity_type must be 'supplier' or 'buyer', got '{entity_type}'.")

    ratings_name = "Supplier_Ratings" if entity_type == "supplier" else "Buyer_Ratings"
    entities_name = "Suppliers" if entity_type == "supplier" else "Buyers"

    ratings = _load_csv(dataset_dir, ratings_name)
    entities = _load_csv(dataset_dir, entities_name)

    if year is None:
        year = int(ratings["year"].max())
        print(f"  [loader] No year specified; using latest: {year}")
    print(f"  [loader] Evaluation year: {year}")

    ratings_y = ratings[ratings["year"] == year].copy()

    # Qualification gate: only qualified entities enter the matrix
    if "is_qualified" in ratings_y.columns:
        qual_mask = ratings_y["is_qualified"].astype(str).str.strip().str.lower().isin(["true", "1"])
        n_total = ratings_y["entity_id"].nunique()
        ratings_y = ratings_y[qual_mask]
        n_qualified = ratings_y["entity_id"].nunique()
        n_excluded = n_total - n_qualified
        print(f"  [loader] Entities in year {year}: {n_total} total, {n_excluded} excluded by qualification, {n_qualified} qualified")
    else:
        print("  [loader] WARNING: No 'is_qualified' column; using all entities")

    print(f"  [loader] group_by: {group_by!r}")
    if group_by == "industry":
        entity_industry = entities[["entity_id", "industry"]].drop_duplicates()
        ratings_y = ratings_y.merge(entity_industry, on="entity_id", how="left")
        groups = sorted(ratings_y["industry"].dropna().unique())
    else:
        ratings_y["industry"] = "__all__"
        groups = ["__all__"]

    results: list[tuple[str, int, pd.DataFrame]] = []
    for grp in groups:
        grp_data = ratings_y[ratings_y["industry"] == grp]
        pivot = grp_data.pivot_table(index="entity_id", columns="criterion", values="raw_value")
        pivot = pivot.dropna()

        label = f"{year} / {grp}" if grp != "__all__" else f"{year} / all"

        if len(pivot) < 2:
            print(f"  [loader] SKIPPED context '{label}': {len(pivot)} alternative(s) (need >= 2)")
            continue

        results.append((label, year, pivot))

    print(f"  [loader] Contexts produced: {len(results)}")
    return results


def load_decision_matrix_window(
    entity_type: str,
    dataset_dir: str | Path,
    window: tuple[int, int],
    *,
    group_by: Literal["industry"] | None = "industry",
) -> list[tuple[str, int, pd.DataFrame]]:
    """Load ratings averaged over a year window, then build decision matrices.

    Averages ``raw_value`` per entity over [y0, y1], keeping only entities with
    ratings in ALL years of the window.

    Parameters
    ----------
    entity_type : str
        ``"supplier"`` or ``"buyer"``.
    dataset_dir : str | Path
        Dataset folder path.
    window : tuple[int, int]
        ``(y0, y1)`` inclusive year range.
    group_by : "industry" | None
        As in ``load_decision_matrix()``.

    Returns
    -------
    list of (context_label, y1, X)
    """
    dataset_dir = Path(dataset_dir)
    entity_type = entity_type.strip().lower()
    y0, y1 = window
    if y0 > y1:
        raise ValueError(f"Window start {y0} must be <= end {y1}.")
    print(f"  [loader-window] Window: [{y0}, {y1}]")

    ratings_name = "Supplier_Ratings" if entity_type == "supplier" else "Buyer_Ratings"
    entities_name = "Suppliers" if entity_type == "supplier" else "Buyers"

    ratings = _load_csv(dataset_dir, ratings_name)
    entities = _load_csv(dataset_dir, entities_name)

    ratings_w = ratings[(ratings["year"] >= y0) & (ratings["year"] <= y1)].copy()

    if "is_qualified" in ratings_w.columns:
        qual_mask = ratings_w["is_qualified"].astype(str).str.strip().str.lower().isin(["true", "1"])
        ratings_w = ratings_w[qual_mask]

    window_years = list(range(y0, y1 + 1))

    if group_by == "industry":
        entity_industry = entities[["entity_id", "industry"]].drop_duplicates()
        ratings_w = ratings_w.merge(entity_industry, on="entity_id", how="left")
        groups = sorted(ratings_w["industry"].dropna().unique())
    else:
        ratings_w["industry"] = "__all__"
        groups = ["__all__"]

    results: list[tuple[str, int, pd.DataFrame]] = []
    for grp in groups:
        grp_data = ratings_w[ratings_w["industry"] == grp]

        entity_years = grp_data.groupby("entity_id")["year"].apply(set)
        all_years_set = set(window_years)
        before_filter = len(entity_years)
        valid_entities = entity_years[entity_years.apply(lambda s: all_years_set.issubset(s))].index
        dropped = before_filter - len(valid_entities)
        remaining = len(valid_entities)

        label_grp = grp if grp != "__all__" else "all"
        print(f"  [loader-window] Context '{label_grp}': {before_filter} entities before filter, "
              f"{dropped} dropped for missing years, {remaining} remaining")

        grp_data = grp_data[grp_data["entity_id"].isin(valid_entities)]

        avg = grp_data.groupby(["entity_id", "criterion"])["raw_value"].mean().reset_index()
        pivot = avg.pivot_table(index="entity_id", columns="criterion", values="raw_value")
        pivot = pivot.dropna()

        label = f"{y0}-{y1} / {label_grp}"
        if len(pivot) < 2:
            print(f"  [loader-window] SKIPPED context '{label}': {len(pivot)} alternative(s)")
            continue

        results.append((label, y1, pivot))

    print(f"  [loader-window] Contexts produced: {len(results)}")
    return results


# ---------------------------------------------------------------------------
# Orchestrator — runs TOPSIS across contexts and modes
# ---------------------------------------------------------------------------

def run_topsis(
    entity_type: str,
    dataset_dir: str | Path,
    weights: dict[str, float],
    *,
    mode: Literal["year", "per_year", "window"] = "year",
    year: int | None = None,
    window: tuple[int, int] | None = None,
    group_by: Literal["industry"] | None = "industry",
    return_details: bool = False,
    validate_range: bool = True,
) -> tuple[pd.DataFrame, list[TOPSISResult]]:
    """Evaluate TOPSIS across one or more contexts.

    Parameters
    ----------
    entity_type : str
        ``"supplier"`` or ``"buyer"``.
    dataset_dir : str | Path
        Dataset folder path.
    weights : dict[str, float]
        Pre-aggregated weight dict.
    mode : "year" | "per_year" | "window"
        Evaluation mode.
    year : int | None
        For ``mode="year"``.
    window : tuple[int, int] | None
        For ``mode="window"``.
    group_by : "industry" | None
        Context grouping.
    return_details : bool
        Forward to ``topsis()``.
    validate_range : bool
        Forward to ``topsis()``.

    Returns
    -------
    (combined_df, detail_list)
    """
    dataset_dir = Path(dataset_dir)
    criterion_types = _resolve_criterion_types(entity_type, dataset_dir)

    print(f"[run_topsis] entity_type={entity_type}, mode={mode}, group_by={group_by!r}")

    if mode == "year":
        contexts = load_decision_matrix(entity_type, dataset_dir, year=year, group_by=group_by)
    elif mode == "per_year":
        ratings_name = "Supplier_Ratings" if entity_type == "supplier" else "Buyer_Ratings"
        ratings = _load_csv(dataset_dir, ratings_name)
        all_years = sorted(ratings["year"].unique())
        contexts = []
        for y in all_years:
            contexts.extend(load_decision_matrix(entity_type, dataset_dir, year=int(y), group_by=group_by))
    elif mode == "window":
        if window is None:
            raise ValueError("window parameter is required for mode='window'.")
        contexts = load_decision_matrix_window(entity_type, dataset_dir, window, group_by=group_by)
    else:
        raise ValueError(f"Unknown mode '{mode}'; expected 'year', 'per_year', or 'window'.")

    print(f"[run_topsis] Total contexts to evaluate: {len(contexts)}")

    all_dfs: list[pd.DataFrame] = []
    all_results: list[TOPSISResult] = []

    for label, ctx_year, X in contexts:
        result = topsis(
            X, weights, criterion_types,
            return_details=return_details,
            context_label=label,
            validate_range=validate_range,
        )
        df = result.scores.copy()
        df["year"] = ctx_year
        df["context"] = label
        all_dfs.append(df)
        all_results.append(result)

    if not all_dfs:
        return pd.DataFrame(columns=["entity_id", "year", "context", "S_plus", "S_minus", "TOPSIS_Score", "TOPSIS_Rank"]), []

    combined = pd.concat(all_dfs, ignore_index=True)
    combined = combined[["entity_id", "year", "context", "S_plus", "S_minus", "TOPSIS_Score", "TOPSIS_Rank"]]
    return combined, all_results


# ---------------------------------------------------------------------------
# Weight method comparison (AHP vs Fuzzy AHP)
# ---------------------------------------------------------------------------

def compare_weighting(
    entity_type: str,
    dataset_dir: str | Path,
    weights_ahp: dict[str, float],
    weights_fuzzy: dict[str, float],
    *,
    year: int | None = None,
    group_by: Literal["industry"] | None = "industry",
    criterion_types: dict[str, str] | None = None,
    validate_range: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Run TOPSIS with two weight sets and compare the rankings.

    Parameters
    ----------
    entity_type, dataset_dir, year, group_by
        As in ``run_topsis()``.
    weights_ahp : dict
        AHP-derived weight dict.
    weights_fuzzy : dict
        Fuzzy-AHP-derived weight dict.
    criterion_types : dict | None
        Optional explicit {criterion: 'benefit'|'cost'}. If omitted, resolved from
        Criteria.csv or criteria.json.
    validate_range : bool
        Forward to ``topsis()``.

    Returns
    -------
    (comparison_df, weights_df, summary_stats)
    """
    if set(weights_ahp.keys()) != set(weights_fuzzy.keys()):
        raise ValueError(
            f"Criterion sets differ between AHP and Fuzzy AHP weights.\n"
            f"  AHP:  {sorted(weights_ahp.keys())}\n"
            f"  FAHP: {sorted(weights_fuzzy.keys())}"
        )

    def _norm(w: dict[str, float]) -> dict[str, float]:
        s = sum(w.values())
        if s <= 0:
            raise ValueError("Weights sum must be positive.")
        return {k: v / s for k, v in w.items()}

    w_ahp = _norm(weights_ahp)
    w_fahp = _norm(weights_fuzzy)

    criteria = sorted(w_ahp.keys())
    weights_df = pd.DataFrame({
        "criterion": criteria,
        "w_AHP": [w_ahp[c] for c in criteria],
        "w_FAHP": [w_fahp[c] for c in criteria],
        "diff": [w_ahp[c] - w_fahp[c] for c in criteria],
    })

    contexts = load_decision_matrix(entity_type, dataset_dir, year=year, group_by=group_by)
    if criterion_types is None:
        criterion_types = _resolve_criterion_types(entity_type, dataset_dir)

    comparison_rows: list[dict[str, Any]] = []
    spearmans: list[float] = []
    kendalls: list[float] = []
    same_top1_list: list[bool] = []
    top3_overlaps: list[float] = []
    top5_overlaps: list[float] = []

    for label, ctx_year, X in contexts:
        res_ahp = topsis(X, w_ahp, criterion_types, context_label=f"AHP / {label}", validate_range=validate_range)
        res_fahp = topsis(X, w_fahp, criterion_types, context_label=f"FAHP / {label}", validate_range=validate_range)

        df_a = res_ahp.scores.set_index("entity_id")
        df_f = res_fahp.scores.set_index("entity_id")

        common = df_a.index.intersection(df_f.index)
        for eid in common:
            comparison_rows.append({
                "entity_id": eid,
                "year": ctx_year,
                "context": label,
                "score_AHP": df_a.loc[eid, "TOPSIS_Score"],
                "rank_AHP": int(df_a.loc[eid, "TOPSIS_Rank"]),
                "score_FAHP": df_f.loc[eid, "TOPSIS_Score"],
                "rank_FAHP": int(df_f.loc[eid, "TOPSIS_Rank"]),
                "rank_diff": int(df_a.loc[eid, "TOPSIS_Rank"]) - int(df_f.loc[eid, "TOPSIS_Rank"]),
            })

        if len(common) >= 2:
            ranks_a = df_a.loc[common, "TOPSIS_Rank"].values
            ranks_f = df_f.loc[common, "TOPSIS_Rank"].values
            sp = scipy_stats.spearmanr(ranks_a, ranks_f).statistic
            kt = scipy_stats.kendalltau(ranks_a, ranks_f).statistic
            spearmans.append(float(sp))
            kendalls.append(float(kt))

        top1_a = df_a.loc[df_a["TOPSIS_Rank"] == 1].index.tolist()
        top1_f = df_f.loc[df_f["TOPSIS_Rank"] == 1].index.tolist()
        same_top1_list.append(bool(set(top1_a) & set(top1_f)))

        m = len(common)
        for k, bucket in [(3, top3_overlaps), (5, top5_overlaps)]:
            actual_k = min(k, m)
            top_a = set(df_a.nsmallest(actual_k, "TOPSIS_Rank").index)
            top_f = set(df_f.nsmallest(actual_k, "TOPSIS_Rank").index)
            bucket.append(len(top_a & top_f) / actual_k if actual_k > 0 else 0.0)

    comparison_df = pd.DataFrame(comparison_rows)

    summary: dict[str, Any] = {
        "mean_spearman": float(np.mean(spearmans)) if spearmans else float("nan"),
        "mean_kendall_tau": float(np.mean(kendalls)) if kendalls else float("nan"),
        "same_top1_fraction": float(np.mean(same_top1_list)) if same_top1_list else float("nan"),
        "mean_top3_overlap": float(np.mean(top3_overlaps)) if top3_overlaps else float("nan"),
        "mean_top5_overlap": float(np.mean(top5_overlaps)) if top5_overlaps else float("nan"),
        "n_contexts": len(contexts),
    }

    return comparison_df, weights_df, summary


# ---------------------------------------------------------------------------
# Backward-compatible wrapper for solver_engine.py
# ---------------------------------------------------------------------------

class TOPSISSolver:
    """Solve using TOPSIS method — backward-compatible API for solver_engine.py.

    The ``solve()`` method accepts a weight vector and a scores DataFrame
    (ID + criterion columns) and returns [ID, TOPSIS_Score, TOPSIS_Rank] — the
    same contract that ``MCDMSolverEngine.run_analysis()`` expects.
    """

    def __init__(self) -> None:
        """Initialize the TOPSIS solver."""

    def solve(
        self,
        weight_vector: dict[str, float],
        scores_df: pd.DataFrame,
        criteria_types: dict[str, str] | None = None,
    ) -> pd.DataFrame:
        """Run TOPSIS on a scores DataFrame.

        Parameters
        ----------
        weight_vector : dict
            {criterion_name: weight}.
        scores_df : pd.DataFrame
            Must contain an ``"ID"`` column plus numeric criterion columns.
        criteria_types : dict | None
            Optional ``{criterion: "benefit"|"cost"}``. When omitted, types are
            loaded from ``CriteriaConfig`` (criteria.json).

        Returns
        -------
        pd.DataFrame
            Columns: [ID, TOPSIS_Score, TOPSIS_Rank], sorted by rank.
        """
        if "ID" not in scores_df.columns:
            raise ValueError("scores_df must contain an 'ID' column.")
        if scores_df.empty:
            raise ValueError("scores_df must contain at least one alternative.")
        if not weight_vector:
            raise ValueError("weight_vector cannot be empty.")

        for name, w in weight_vector.items():
            if not np.isfinite(w) or w < 0:
                raise ValueError(f"Weight for '{name}' must be finite and >= 0 (got {w}).")

        criteria_names = [k for k in weight_vector if k in scores_df.columns]
        if not criteria_names:
            raise ValueError("None of the weighted criteria exist in scores_df.")

        ignored = [k for k, w in weight_vector.items() if k not in scores_df.columns and w > 0]
        if ignored:
            warnings.warn(f"Weighted criteria not found in scores_df and ignored: {ignored}")

        all_criteria = {
            **CriteriaConfig.get_all_criteria("supplier"),
            **CriteriaConfig.get_all_criteria("buyer"),
        }
        resolved_types: dict[str, str] = {}
        for cname in criteria_names:
            if criteria_types and cname in criteria_types:
                raw_type = criteria_types[cname]
            elif cname in all_criteria:
                raw_type = all_criteria[cname].get("type", "benefit")
            else:
                warnings.warn(
                    f"Criterion '{cname}' not found in criteria_types or CriteriaConfig; "
                    "defaulting to 'benefit'.",
                    UserWarning,
                    stacklevel=2,
                )
                raw_type = "benefit"

            ctype = str(raw_type).strip().lower()
            if ctype not in ("benefit", "cost"):
                raise ValueError(f"Criterion '{cname}' has unknown type '{ctype}'.")
            resolved_types[cname] = ctype

        X = scores_df.set_index("ID")[criteria_names].copy()
        criterion_data = X.to_numpy(dtype=float)
        if not np.isfinite(criterion_data).all():
            raise ValueError("scores_df contains NaN or infinite values.")

        w_arr = np.array([weight_vector[k] for k in criteria_names], dtype=float)
        if w_arr.sum() <= 0:
            raise ValueError("Weights must have a positive sum.")
        w_arr = w_arr / w_arr.sum()

        is_cost = np.array([
            resolved_types[c] == "cost"
            for c in criteria_names
        ])

        raw_X = criterion_data
        col_norms = np.sqrt((raw_X ** 2).sum(axis=0))
        N_mat = np.zeros_like(raw_X)
        nonzero = col_norms > _EPS
        N_mat[:, nonzero] = raw_X[:, nonzero] / col_norms[nonzero]

        V_mat = N_mat * w_arr[np.newaxis, :]

        V_plus = np.where(is_cost, V_mat.min(axis=0), V_mat.max(axis=0))
        V_minus = np.where(is_cost, V_mat.max(axis=0), V_mat.min(axis=0))

        S_plus = np.sqrt(((V_mat - V_plus) ** 2).sum(axis=1))
        S_minus = np.sqrt(((V_mat - V_minus) ** 2).sum(axis=1))

        denom = S_plus + S_minus
        P = np.divide(
            S_minus,
            denom,
            out=np.zeros_like(S_minus, dtype=float),
            where=denom > _EPS,
        )

        result = scores_df[["ID"]].copy()
        result["TOPSIS_Score"] = P
        result["TOPSIS_Rank"] = (
            pd.Series(np.round(P, 12), index=result.index)
            .rank(method="min", ascending=False)
            .astype(int)
        )
        return result.sort_values("TOPSIS_Rank", kind="stable")
