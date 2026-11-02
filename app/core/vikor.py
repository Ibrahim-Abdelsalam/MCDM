"""VIKOR (VlseKriterijumska Optimizacija I Kompromisno Resenje) MCDM solver."""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from .criteria import CriteriaConfig

_EPS = 1e-12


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
            v: weight of group utility (0 ≤ v ≤ 1, default 0.5)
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

        # Validate weights
        for name, w in weight_vector.items():
            if not np.isfinite(w) or w < 0:
                raise ValueError(f"Weight for '{name}' must be finite and >= 0 (got {w}).")

        # Select criteria present in scores_df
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

        all_criteria = {
            **CriteriaConfig.get_all_criteria("supplier"),
            **CriteriaConfig.get_all_criteria("buyer"),
        }

        is_benefit = np.empty(len(criteria_names), dtype=bool)
        for j, name in enumerate(criteria_names):
            if criteria_types and name in criteria_types:
                raw_type = criteria_types[name]
            elif name in all_criteria:
                raw_type = all_criteria[name].get("type", "benefit")
            else:
                warnings.warn(
                    f"Criterion '{name}' not found in criteria_types or CriteriaConfig; defaulting to 'benefit'.",
                    UserWarning,
                    stacklevel=2,
                )
                raw_type = "benefit"
            ctype = str(raw_type).strip().lower()
            if ctype not in ("benefit", "cost"):
                raise ValueError(f"Criterion '{name}' has unknown type '{ctype}'.")
            is_benefit[j] = ctype == "benefit"

        col_min, col_max = raw.min(axis=0), raw.max(axis=0)
        best = np.where(is_benefit, col_max, col_min)    # x_j^+
        worst = np.where(is_benefit, col_min, col_max)   # x_j^-
        span = best - worst

        # d_ij = w_j * |x_j^+ - x_ij| / |x_j^+ - x_j^-|; constant columns contribute 0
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

    def compromise_solution(self, result: pd.DataFrame) -> dict:
        """
        Apply the two VIKOR acceptance conditions to the output of solve().

        Args:
            result: DataFrame returned by solve()

        Returns:
            dict containing:
                - dq: float | None (1 / (m - 1))
                - condition_1: bool (acceptable advantage)
                - condition_2: bool (acceptable stability)
                - group: list[str] (compromise alternative IDs, ranked best first)
                - status: 'unique' | 'pair' | 'group'
        """
        df = result.assign(_q=np.round(result["VIKOR_Q"], 12)).sort_values("_q", kind="stable")
        ids = list(df["ID"])
        q = df["_q"].to_numpy()
        m = len(df)

        if m == 1:
            return {
                "dq": None,
                "condition_1": True,
                "condition_2": True,
                "group": ids,
                "status": "unique",
            }

        dq = 1.0 / (m - 1)
        c1 = bool(q[1] - q[0] >= dq - _EPS)
        top = df.iloc[0]
        c2 = bool(
            abs(top["VIKOR_S"] - df["VIKOR_S"].min()) <= _EPS
            or abs(top["VIKOR_R"] - df["VIKOR_R"].min()) <= _EPS
        )

        if c1 and c2:
            group, status = ids[:1], "unique"
        elif c1:  # Condition 1 passes, Condition 2 fails
            group, status = ids[:2], "pair"
        else:     # Condition 1 fails
            group = [i for i, qi in zip(ids, q) if qi - q[0] < dq - _EPS]
            status = "group"

        return {
            "dq": dq,
            "condition_1": c1,
            "condition_2": c2,
            "group": group,
            "status": status,
        }
