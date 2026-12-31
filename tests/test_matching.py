"""Partner scoring tests from the generated workbook."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.core.data_generator import AHP_ORDER
from app.core.fuzzy_topsis import FuzzyTOPSISSolver
from app.core.matching import METHODS, yearly_scores
from app.core.workbook_inputs import aggregated_ratings


@pytest.fixture(scope="module")
def scores(standard_sheets):
    return yearly_scores(standard_sheets, 2023, "Automotive", weight_source="crisp_ahp")


def plain_topsis(table: pd.DataFrame, weights: pd.Series) -> pd.Series:
    weighted = table / np.sqrt((table**2).sum()) * weights[table.columns]
    cost = table.columns == "Cost / Price Competitiveness"
    best, worst = np.where(cost, weighted.min(), weighted.max()), np.where(cost, weighted.max(), weighted.min())
    to_best, to_worst = (np.sqrt(((weighted - point) ** 2).sum(axis=1)) for point in (best, worst))
    return to_worst / (to_best + to_worst)


def test_every_company_scores_its_partners_with_its_own_weights(standard_sheets, scores):
    """TOPSIS written out again, with each company's row of AHP_Weights_Avg (rounded, hence the tolerance)."""
    average = standard_sheets["AHP_Weights_Avg"].set_index(["company_id", "year"])
    assert scores.years == (2021, 2022, 2023) and len(scores.buyers) == 5 and len(scores.suppliers) == 15
    for side, judges in (("Supplier_Ratings", scores.buyers), ("Buyer_Ratings", scores.suppliers)):
        for i, year in enumerate(scores.years):
            raw = standard_sheets[side]
            table = raw[raw["year"] == year].pivot(index="entity_id", columns="criterion", values="raw_value")
            for j, judge in enumerate(judges):
                expected = plain_topsis(table, average.loc[(judge, year)].set_index("criterion")["avg_ahp_weight"])
                got = scores.buyer_scores["TOPSIS"][i, j] if side == "Supplier_Ratings" else scores.supplier_scores["TOPSIS"][i, :, j]
                assert got == pytest.approx(expected.to_numpy(), abs=5e-4)


def test_fuzzy_topsis_uses_only_the_companys_own_experts(standard_sheets, scores):
    experts = standard_sheets["Experts"]
    ratings = standard_sheets["Fuzzy_TOPSIS_Ratings"]
    average = standard_sheets["AHP_Weights_Avg"].set_index(["company_id", "year"])
    criteria = AHP_ORDER["supplier"]
    for j, buyer in enumerate(scores.buyers):
        panel = list(experts.loc[experts["company_id"] == buyer, "expert_id"])
        given = ratings[(ratings["year"] == 2023) & ratings["expert_id"].isin(panel)].set_index(["expert_id", "entity_id", "criterion"])
        tensor = np.array([[[given.loc[(e, s, c), ["l", "m", "u"]] for c in criteria] for s in scores.suppliers] for e in panel], dtype=float)
        weights = average.loc[(buyer, 2023)].set_index("criterion")["avg_ahp_weight"].to_dict()
        result = FuzzyTOPSISSolver().analyze(tensor, weights, None, alternative_ids=scores.suppliers, criteria_names=criteria).result_df
        expected = result.set_index("ID")["Fuzzy_TOPSIS_Score"].loc[list(scores.suppliers)]
        assert scores.buyer_scores["FUZZY_TOPSIS"][2, j] == pytest.approx(expected.to_numpy(), abs=5e-4)


def test_ratings_are_combined_like_the_solver_does():
    rng = np.random.default_rng(0)
    scale = [(1, 1, 3), (1, 3, 5), (3, 5, 7), (5, 7, 9), (7, 9, 9)]
    tensor = np.array(scale, dtype=float)[rng.integers(0, 5, (4, 3, 2))]
    rows = [(f"E{k}", f"C{i}", f"K{j}", *tensor[k, i, j]) for k in range(4) for i in range(3) for j in range(2)]
    frame = pd.DataFrame(rows, columns=["expert_id", "entity_id", "criterion", "l", "m", "u"]).sample(frac=1, random_state=0)
    combined = aggregated_ratings(frame, ["C0", "C1", "C2"], ["K0", "K1"])
    np.testing.assert_allclose(combined, FuzzyTOPSISSolver.aggregate_group_ratings(tensor))
    with pytest.raises(ValueError, match="No expert ratings for C9"):
        aggregated_ratings(frame, ["C0", "C9"], ["K0", "K1"])


def test_years_are_combined_with_the_chosen_weights(scores):
    for method in METHODS:
        u, v = scores.satisfaction(method)
        by_year = scores.buyer_scores[method]
        assert u == pytest.approx(np.clip(0.2 * by_year[0] + 0.3 * by_year[1] + 0.5 * by_year[2], 1e-4, 1))
        assert u.min() > 0 and v.min() > 0 and u.max() <= 1 and v.max() <= 1
        only_last, _ = scores.satisfaction(method, (0, 0, 1))
        assert only_last == pytest.approx(np.clip(by_year[2], 1e-4, 1))
        same, _ = scores.satisfaction(method, (2, 3, 5))   # any numbers in the same ratio
        assert same == pytest.approx(u)
    for wrong in ((0.5, 0.5), (0, 0, 0), (-0.1, 0.6, 0.5), (np.nan, 0.5, 0.5)):
        with pytest.raises(ValueError, match="one weight"):
            scores.satisfaction("TOPSIS", wrong)


def test_a_failed_gate_makes_that_year_count_as_zero(standard_sheets, scores):
    failed = standard_sheets["Qualification"].copy()
    failed.loc[(failed["entity_id"] == "SUP-00003") & (failed["year"] == 2022), "is_qualified"] = False
    failed.loc[(failed["entity_id"] == "SUP-00004") & (failed["year"] == 2023), "is_qualified"] = False
    changed = yearly_scores({**standard_sheets, "Qualification": failed}, 2023, "Automotive", weight_source="crisp_ahp")

    # SUP-00004 failed in the matching year, so it is not in the market at all
    assert changed.suppliers == tuple(s for s in scores.suppliers if s != "SUP-00004")
    column = changed.suppliers.index("SUP-00003")
    for method in METHODS:
        by_year = changed.buyer_scores[method][:, :, column]
        assert (by_year[1] == 0).all() and (by_year[2] >= 0).all()
        assert by_year[0] == pytest.approx(scores.buyer_scores[method][0][:, scores.suppliers.index("SUP-00003")])
        u, _ = changed.satisfaction(method)
        assert u[:, column] == pytest.approx(np.clip(0.2 * by_year[0] + 0.5 * by_year[2], 1e-4, 1))


@pytest.mark.parametrize("year, industry, message", [(2019, "Automotive", "needs data for"), (2023, "Packaging", "Only 0 Packaging")])
def test_markets_without_enough_data_are_refused(standard_sheets, year, industry, message):
    with pytest.raises(ValueError, match=message):
        yearly_scores(standard_sheets, year, industry)
