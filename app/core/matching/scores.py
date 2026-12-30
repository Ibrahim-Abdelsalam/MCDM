"""How much every company wants each possible partner, by TOPSIS, VIKOR and Fuzzy TOPSIS.

A company ranks the companies on the other side of its industry with its own criterion weights: the average Fuzzy AHP (or
AHP) weights of its own five experts. TOPSIS and VIKOR rank the raw scores; Fuzzy TOPSIS ranks the ratings those five
experts gave. This is done separately for each year, and the years are then combined with the year weights.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from app.core.fuzzy_ahp import average_expert_weights
from app.core.fuzzy_topsis import FuzzyTOPSISSolver
from app.core.topsis import TOPSISSolver
from app.core.vikor import VIKORSolver
from app.core.workbook_inputs import aggregated_ratings, expert_matrix

METHODS = ("TOPSIS", "VIKOR", "FUZZY_TOPSIS")
YEAR_WEIGHTS = (0.2, 0.3, 0.5)   # oldest year first
MIN_COMPANIES = 2   # on each side and in every scored year: a ranking needs something to compare
MIN_SATISFACTION = 1e-4   # the matching model needs scores above 0, and VIKOR gives its last company exactly 0


@dataclass(frozen=True, eq=False)
class YearlyScores:
    """Scores between the companies that can be matched in one industry and year, for each method and year.

    buyer_scores[method][i] and supplier_scores[method][i] belong to years[i] and have one row per buyer and one column per
    supplier: how buyers score suppliers, and how suppliers score buyers. A partner that failed a gate in an earlier year
    was not ranked in that year and has 0 there.
    """

    industry: str
    years: tuple[int, ...]
    buyers: tuple[str, ...]
    suppliers: tuple[str, ...]
    buyer_scores: dict[str, np.ndarray]
    supplier_scores: dict[str, np.ndarray]

    def satisfaction(self, method: str, year_weights: Sequence[float] = YEAR_WEIGHTS) -> tuple[np.ndarray, np.ndarray]:
        """The matching model's u (buyers' satisfaction) and v (suppliers'), in (0, 1]: the weighted sum over the years."""
        theta = np.asarray(year_weights, dtype=float)
        if theta.shape != (len(self.years),) or not np.isfinite(theta).all() or (theta < 0).any() or theta.sum() <= 0:
            raise ValueError(f"Give one weight of at least 0 for each of the years {self.years}, not all 0 (got {tuple(year_weights)}).")
        theta = theta / theta.sum()
        u, v = (np.tensordot(theta, scores[method], axes=1) for scores in (self.buyer_scores, self.supplier_scores))
        return np.clip(u, MIN_SATISFACTION, 1.0), np.clip(v, MIN_SATISFACTION, 1.0)


@lru_cache(maxsize=4096)
def _company_weights(matrices: tuple[bytes, ...], criteria: tuple[str, ...], tfn_delta: float) -> tuple[dict[str, float], dict[str, float]]:
    """A company's (AHP, Fuzzy AHP) weights: the averages of its experts' own weights.

    Kept in memory because this is the slow part, and matching another year or editing one expert changes few companies.
    """
    n = len(criteria)
    panel = average_expert_weights([np.frombuffer(m).reshape(n, n) for m in matrices], criteria, tfn_delta)
    return panel.crisp_average, panel.fuzzy_average


def qualified_companies(sheets: dict[str, pd.DataFrame], industry: str, years: Sequence[int]) -> dict[tuple[str, int], list[str]]:
    """The industry's companies that passed every gate, for each (side, year), in ID order."""
    qualification = sheets["Qualification"]
    passed = qualification[qualification["is_qualified"]]
    found = {}
    for side, sheet in (("supplier", "Suppliers"), ("buyer", "Buyers")):
        in_industry = set(sheets[sheet].loc[sheets[sheet]["industry"] == industry, "entity_id"])
        for t in years:
            found[(side, t)] = sorted(in_industry & set(passed.loc[passed["year"] == t, "entity_id"]))
    return found


def yearly_scores(
    sheets: dict[str, pd.DataFrame],
    year: int,
    industry: str,
    *,
    n_years: int = len(YEAR_WEIGHTS),
    weight_source: Literal["fuzzy_ahp", "crisp_ahp"] = "fuzzy_ahp",
    vikor_v: float = 0.5,
) -> YearlyScores:
    """Score every possible pair in an industry with all methods, for the matching year and the years before it."""
    years = tuple(range(year - n_years + 1, year + 1))
    qualification = sheets["Qualification"]
    if n_years < 1 or not set(years) <= set(qualification["year"]):
        raise ValueError(f"Matching {year} with {n_years} years needs data for {years}; the workbook has {qualification['year'].min()}-{qualification['year'].max()}.")

    qualified = qualified_companies(sheets, industry, years)
    for (side, t), companies in qualified.items():
        if len(companies) < MIN_COMPANIES:
            raise ValueError(f"Only {len(companies)} {industry} {side}(s) passed every gate in {t}; ranking needs at least {MIN_COMPANIES}.")

    delta = float(sheets["Config"].set_index("parameter")["value"]["tfn_delta"])
    # rows: the companies that judge; columns: the companies they judge. suppliers are judged by buyers and the reverse
    scored = {}
    for side, judge_side in (("supplier", "buyer"), ("buyer", "supplier")):
        judges, judged = qualified[(judge_side, year)], qualified[(side, year)]
        criteria_sheet = sheets["Criteria"][sheets["Criteria"]["entity_type"] == side]
        types = {r.criterion: r.direction.split()[0] for r in criteria_sheet.itertuples()}
        criteria = list(types)
        experts = sheets["Experts"][sheets["Experts"]["company_id"].isin(judges)]
        company_of = dict(zip(experts["expert_id"], experts["company_id"]))

        pairwise = sheets["AHP_Pairwise"]
        pairwise = pairwise[pairwise["expert_id"].isin(company_of) & pairwise["year"].isin(years)]
        matrices: dict[tuple[str, int], list[np.ndarray]] = {}
        for (expert_id, t), rows in pairwise.groupby(["expert_id", "year"]):
            matrices.setdefault((company_of[expert_id], int(t)), []).append(expert_matrix(rows, criteria))

        raw = sheets["Supplier_Ratings" if side == "supplier" else "Buyer_Ratings"]
        ratings = sheets["Fuzzy_TOPSIS_Ratings"]
        ratings = ratings[ratings["expert_id"].isin(company_of) & ratings["year"].isin(years)]
        ratings = dict(tuple(ratings.groupby([ratings["expert_id"].map(company_of), "year"])))

        result = {method: np.zeros((len(years), len(judges), len(judged))) for method in METHODS}
        for i, t in enumerate(years):
            ranked = qualified[(side, t)]
            table = raw[(raw["year"] == t) & raw["entity_id"].isin(ranked)]
            table = table.pivot(index="entity_id", columns="criterion", values="raw_value").loc[ranked, criteria]
            table = table.rename_axis("ID").reset_index()
            for j, judge in enumerate(judges):
                crisp, final = _company_weights(tuple(m.tobytes() for m in matrices[(judge, t)]), tuple(criteria), delta)
                weights = final if weight_source == "fuzzy_ahp" else crisp
                fuzzy = aggregated_ratings(ratings[(judge, t)], ranked, criteria)
                found = {
                    "TOPSIS": TOPSISSolver().solve(weights, table, criteria_types=types).set_index("ID")["TOPSIS_Score"],
                    "VIKOR": VIKORSolver().solve(weights, table, v=vikor_v, criteria_types=types).set_index("ID")["VIKOR_Score"],
                    "FUZZY_TOPSIS": FuzzyTOPSISSolver()
                    .analyze(fuzzy, weights, types, alternative_ids=ranked, criteria_names=criteria)
                    .result_df.set_index("ID")["Fuzzy_TOPSIS_Score"],
                }
                for method, scores in found.items():
                    # a company that failed a gate in this year was not ranked, and the year counts as 0
                    result[method][i, j] = scores.reindex(judged).fillna(0.0).to_numpy()
        scored[side] = result

    return YearlyScores(
        industry=industry,
        years=years,
        buyers=tuple(qualified[("buyer", year)]),
        suppliers=tuple(qualified[("supplier", year)]),
        buyer_scores=scored["supplier"],
        supplier_scores={method: values.transpose(0, 2, 1) for method, values in scored["buyer"].items()},
    )


def method_agreement(scores: YearlyScores, year_weights: Sequence[float] = YEAR_WEIGHTS) -> pd.DataFrame:
    """How alike two methods order the partners: the average Spearman correlation of the companies' preference orders."""
    satisfaction = {method: scores.satisfaction(method, year_weights) for method in METHODS}
    rows = []
    for a, first in enumerate(METHODS):
        for second in METHODS[a + 1 :]:
            (u1, v1), (u2, v2) = satisfaction[first], satisfaction[second]
            rows.append({
                "method_1": first,
                "method_2": second,
                "buyers": float(np.mean([spearmanr(x, y).statistic for x, y in zip(u1, u2)])),
                "suppliers": float(np.mean([spearmanr(x, y).statistic for x, y in zip(v1.T, v2.T)])),
            })
    return pd.DataFrame(rows)
