"""The matching layer: worked examples, brute force on small markets, and the scores the market is built from."""

from __future__ import annotations

from dataclasses import replace
from itertools import product

import numpy as np
import pandas as pd
import pytest

from app.core.data_generator import AHP_ORDER
from app.core.exceptions import OptimizationSolverError
from app.core.fuzzy_topsis import FuzzyTOPSISSolver
from app.core.gurobi_runtime import check_gurobi_status
from app.core.matching import (
    METHODS,
    MatchingInstance,
    blocking_pairs,
    build_instance,
    check_matching,
    gale_shapley,
    method_agreement,
    solve_ip,
    yearly_scores,
)
from app.core.workbook_inputs import aggregated_ratings


def market(u, v, buyer_places, supplier_places, refused=(), omega=0.5) -> MatchingInstance:
    u, v = np.array(u, dtype=float), np.array(v, dtype=float)
    acceptable = np.ones(u.shape, dtype=bool)
    for pair in refused:
        acceptable[pair] = False
    return MatchingInstance(
        buyers=tuple(f"B{i + 1}" for i in range(u.shape[0])),
        suppliers=tuple(f"S{i + 1}" for i in range(u.shape[1])),
        u=u, v=v, acceptable=acceptable, buyer_places=tuple(buyer_places), supplier_places=tuple(supplier_places), omega=omega,
    )


def matching(instance: MatchingInstance, pairs: str) -> np.ndarray:
    """'B1S2 B2S1' as a matrix."""
    matched = np.zeros(instance.acceptable.shape, dtype=bool)
    for pair in pairs.split():
        matched[int(pair[1]) - 1, int(pair[3]) - 1] = True
    return matched


# ── Brute force, written from the definition and without the package's own check ─────────────────────────────────────────

def wants(scores, held, places, candidate) -> bool:
    """A company would add the candidate: it has a free place, or holds someone with a lower score (ties: later in the list)."""
    return places > 0 and (len(held) < places or any((scores[h], -h) < (scores[candidate], -candidate) for h in held))


def is_stable(instance: MatchingInstance, matched: np.ndarray) -> bool:
    for b, s in zip(*np.nonzero(instance.acceptable & ~matched)):
        if wants(instance.u[b], np.flatnonzero(matched[b]), instance.buyer_places[b], s) and wants(
            instance.v[:, s], np.flatnonzero(matched[:, s]), instance.supplier_places[s], b
        ):
            return False
    return True


def all_matchings(instance: MatchingInstance):
    """Every matching that respects the places, built buyer by buyer."""
    choices = []
    for b in range(len(instance.buyers)):
        allowed = np.flatnonzero(instance.acceptable[b])
        rows = []
        for chosen in product([False, True], repeat=len(allowed)):
            if sum(chosen) <= instance.buyer_places[b]:
                row = np.zeros(len(instance.suppliers), dtype=bool)
                row[allowed[list(chosen)]] = True
                rows.append(row)
        choices.append(rows)
    for rows in product(*choices):
        matched = np.array(rows)
        if (matched.sum(axis=0) <= instance.supplier_places).all():
            yield matched


# ── The worked examples of the model description ─────────────────────────────────────────────────────────────────────────

def test_worked_example_with_a_terminated_pair():
    """Matching_Model.pdf, section 1.2: B2-S3 is Terminated, the best stable matching is B1 with S1 and S2, Z = 1.55."""
    example = market([[0.9, 0.6, 0.3], [0.8, 0.4, 0.5]], [[0.7, 0.9, 0.6], [0.5, 0.2, 0.5]], [2, 1], [1, 1, 1], refused=[(1, 2)])
    best = solve_ip(example)
    assert best.pairs == (("B1", "S1"), ("B1", "S2"))
    assert best.objective == pytest.approx(1.55) and best.is_stable

    # the matching the document rejects: B1 would drop S3 for S2, and B2 and S2 are both free
    rejected = check_matching(example, matching(example, "B1S1 B1S3"), "by hand")
    assert rejected.blocking == (("B1", "S2"), ("B2", "S2"))


def test_gurobi_solver_agrees_with_highs_on_the_worked_example():
    status = check_gurobi_status()
    if not status.available or status.error:
        pytest.skip(f"Gurobi is unavailable: {status.error}")
    example = market([[0.9, 0.6, 0.3], [0.8, 0.4, 0.5]], [[0.7, 0.9, 0.6], [0.5, 0.2, 0.5]], [2, 1], [1, 1, 1], refused=[(1, 2)])
    try:
        stable = solve_ip(example, solver="gurobi")
        free = solve_ip(example, stable=False, solver="gurobi")
    except OptimizationSolverError as error:
        if "runtime/license" in str(error) or "gurobipy" in str(error):
            pytest.skip(str(error))
        raise
    assert stable.pairs == solve_ip(example).pairs and stable.is_stable
    assert stable.objective == pytest.approx(1.55)
    assert free.objective == pytest.approx(solve_ip(example, stable=False).objective)
    with pytest.raises(ValueError, match="solver must be"):
        solve_ip(example, solver="other")  # type: ignore[arg-type]


def test_worked_example_4x4():
    """Section 1.3: 7,343 matchings respect the places, 2 are stable, and the best has Z = 5.10 (5.30 without stability)."""
    example = market(
        [[0.7, 0.6, 0.5, 0.4], [0.8, 0.9, 0.4, 0.3], [0.3, 0.2, 0.9, 0.4], [0.7, 0.5, 0.9, 0.4]],
        [[0.8, 0.3, 0.8, 0.2], [0.6, 0.2, 0.9, 0.4], [0.2, 0.6, 0.6, 0.9], [0.9, 0.9, 0.4, 0.7]],
        [2] * 4, [2] * 4,
    )
    best = solve_ip(example)
    assert (best.matched == matching(example, "B1S1 B1S2 B2S3 B2S4 B3S3 B3S4 B4S1 B4S2")).all()
    assert (best.buyer_total, best.supplier_total, best.objective) == pytest.approx((4.50, 5.70, 5.10))

    everything = list(all_matchings(example))
    assert len(everything) == 7343
    stable = [m for m in everything if is_stable(example, m)]
    assert sorted(round(float(example.weight[m].sum()), 2) for m in stable) == [4.95, 5.10]
    assert (gale_shapley(example, "buyers").matched == best.matched).all()   # the better one for the buyers
    assert gale_shapley(example, "suppliers").objective == pytest.approx(4.95)   # the better one for the suppliers

    without = solve_ip(example, stable=False)
    assert without.objective == pytest.approx(5.30)
    assert without.blocking == (("B1", "S2"), ("B4", "S1"))


def test_worked_example_where_every_method_finds_another_matching():
    """Many_to_Many_Matching_Model.pdf, section 7: three stable matchings, one for each method."""
    example = market(
        [[0.42, 0.67, 0.78, 0.40], [0.58, 0.53, 0.72, 0.71], [0.92, 0.85, 0.52, 0.99]],
        [[0.54, 0.20, 0.20, 0.56], [0.38, 0.46, 0.25, 0.20], [0.20, 0.21, 0.33, 0.68]],
        [2, 2, 1], [2, 1, 1, 1], refused=[(2, 3)],
    )
    found = {
        "B1S1 B1S4 B2S1 B2S3 B3S2": (solve_ip(example), 2.97, 1.94, 2.455),
        "B1S1 B1S2 B2S3 B2S4 B3S1": (gale_shapley(example, "buyers"), 3.44, 1.39, 2.415),
        "B1S1 B1S4 B2S1 B2S2 B3S3": (gale_shapley(example, "suppliers"), 2.45, 2.27, 2.360),
    }
    for pairs, (result, buyers, suppliers, z) in found.items():
        assert (result.matched == matching(example, pairs)).all() and result.is_stable
        assert (result.buyer_total, result.supplier_total, result.objective) == pytest.approx((buyers, suppliers, z), abs=0.006)

    everything = list(all_matchings(example))
    assert len(everything) == 203 and sum(is_stable(example, m) for m in everything) == 3
    assert solve_ip(example, stable=False).objective == pytest.approx(2.505, abs=0.006)


def test_both_solvers_against_brute_force_on_random_markets():
    """Refused pairs, 0 to 3 places, tied scores and opposed preferences: every answer is compared with all matchings.

    A third of the markets has independent scores and a third opposed ones, where suppliers like the buyers that like them
    least. In the last third the favourites of the two sides run in opposite circles, which gives several stable matchings.
    """
    rng = np.random.default_rng(1)
    several = 0
    for number in range(240):
        shape = [(3, 3), (3, 3), (4, 3), (3, 4)][number % 4]
        u, v = rng.uniform(0.01, 1, shape), rng.uniform(0.01, 1, shape)
        if number % 3 == 1:
            v = 1.01 - u
        elif number % 3 == 2:
            circle = np.subtract.outer(np.arange(shape[0]), np.arange(shape[1])) % 3 / 3
            u, v = 0.8 * circle + 0.2 * u, 0.8 * (1 - circle) + 0.2 * v
        ties = number % 5 == 0
        if ties:
            u, v = np.ceil(u * 4) / 4, np.ceil(v * 4) / 4   # many equal scores
        some = [1, 1, 1, 2] if number % 3 == 2 else [0, 1, 1, 1, 2, 2, 2, 3]
        example = market(
            u, v, rng.choice(some, shape[0]), rng.choice(some, shape[1]),
            refused=list(zip(*np.nonzero(rng.random(shape) < 0.1))), omega=float(rng.choice([0, 0.3, 0.5, 1])),
        )
        stable = []
        for matched in all_matchings(example):
            expected = is_stable(example, matched)
            assert (not blocking_pairs(example, matched)) == expected
            if expected:
                stable.append(matched)
        assert stable, "a stable matching always exists"
        several += len(stable) > 1

        best = solve_ip(example)
        assert is_stable(example, best.matched)
        assert best.objective == pytest.approx(max(float(example.weight[m].sum()) for m in stable), abs=1e-9)
        both = {proposing: gale_shapley(example, proposing) for proposing in ("buyers", "suppliers")}
        for proposing, result in both.items():
            assert is_stable(example, result.matched)
            if not ties:   # without ties, it is the best stable matching for the side that proposes
                side = example.u if proposing == "buyers" else example.v
                mine = side[result.matched].sum()
                assert mine == pytest.approx(max(side[m].sum() for m in stable), abs=1e-9)
        if len(stable) == 1:
            assert (best.matched == stable[0]).all() and (both["buyers"].matched == both["suppliers"].matched).all()
    assert several >= 20   # enough markets in which the methods can differ


def test_a_larger_market_is_solved_and_stable():
    rng = np.random.default_rng(3)
    example = market(rng.uniform(0.01, 1, (8, 25)), rng.uniform(0.01, 1, (8, 25)), [4] * 8, [2] * 25)
    best = solve_ip(example)
    assert best.is_stable
    assert best.objective >= max(gale_shapley(example, side).objective for side in ("buyers", "suppliers")) - 1e-9


def test_a_market_without_acceptable_pairs_stays_empty():
    example = market([[0.5]], [[0.5]], [1], [1], refused=[(0, 0)])
    assert solve_ip(example).pairs == gale_shapley(example).pairs == ()


@pytest.mark.parametrize(
    "change, message",
    [
        ({"u": np.array([[0.0, 0.5]])}, "u must be above 0"),
        ({"v": np.array([[1.2, 0.5]])}, "v must be above 0 and at most 1"),
        ({"u": np.array([[np.nan, 0.5]])}, "u must be above 0"),
        ({"buyer_places": (1.5,)}, "whole number"),
        ({"supplier_places": (1,)}, "whole number"),
        ({"supplier_places": (1, -1)}, "whole number"),
        ({"suppliers": ("S1", "S1")}, "its own ID"),
        ({"omega": 1.5}, "omega"),
        ({"u": np.array([[0.5], [0.5]])}, "1 rows and 2 columns"),
    ],
)
def test_invalid_markets_are_refused(change, message):
    valid = dict(
        buyers=("B1",), suppliers=("S1", "S2"), u=np.array([[0.5, 0.6]]), v=np.array([[0.5, 0.6]]),
        acceptable=np.ones((1, 2), dtype=bool), buyer_places=(1,), supplier_places=(1, 1),
    )
    MatchingInstance(**valid)
    with pytest.raises(ValueError, match=message):
        MatchingInstance(**{**valid, **change})


def test_a_matching_that_breaks_the_rules_is_an_error():
    example = market([[0.5, 0.6]], [[0.5, 0.6]], [1], [1, 1], refused=[(0, 1)])
    with pytest.raises(RuntimeError, match="not acceptable"):
        check_matching(example, np.array([[False, True]]), "by hand")
    example = market([[0.5, 0.6]], [[0.5, 0.6]], [1], [1, 1])
    with pytest.raises(RuntimeError, match="more partners"):
        check_matching(example, np.array([[True, True]]), "by hand")


# ── The scores, from the generated workbook ──────────────────────────────────────────────────────────────────────────────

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


def test_terminated_pairs_are_refused_from_the_year_they_ended(standard_sheets, scores):
    ended = standard_sheets["Terminated_Pairs"]
    refused = {}
    for year in (2020, 2021, 2023):
        # the market of another matching year; its scores do not matter here
        instance = build_instance(replace(scores, years=(year - 2, year - 1, year)), "TOPSIS", ended)
        refused[year] = {(instance.buyers[b], instance.suppliers[s]) for b, s in zip(*np.nonzero(~instance.acceptable))}
        for result in (solve_ip(instance), gale_shapley(instance), gale_shapley(instance, "suppliers")):
            assert result.is_stable and not set(result.pairs) & refused[year]
    for year, pairs in refused.items():
        rows = ended[ended["end_year"] <= year]
        assert pairs == set(zip(rows["buyer_id"], rows["supplier_id"]))
    assert len(refused[2020]) == 2 and len(refused[2023]) == 4


@pytest.mark.parametrize("method", METHODS)
def test_the_standard_market_is_matched(standard_sheets, scores, method):
    instance = build_instance(scores, method, standard_sheets["Terminated_Pairs"])
    assert instance.buyer_places == (4,) * 5 and instance.supplier_places == (2,) * 15
    best = solve_ip(instance)
    assert len(best.pairs) == 20   # the buyers' 5 x 4 places are the fewer ones, and all are used
    assert best.objective == pytest.approx((best.buyer_total + best.supplier_total) / 2)
    for proposing in ("buyers", "suppliers"):
        assert gale_shapley(instance, proposing).objective <= best.objective + 1e-9


def test_places_can_differ_between_companies(standard_sheets, scores):
    buyers = {b: i for i, b in enumerate(scores.buyers)}   # the first buyer takes nobody
    instance = build_instance(scores, "TOPSIS", standard_sheets["Terminated_Pairs"], buyer_places=buyers, supplier_places=1)
    result = solve_ip(instance)
    assert list(result.matched.sum(axis=1)) == list(buyers.values()) and result.matched.sum(axis=0).max() == 1
    with pytest.raises(ValueError, match="No number of places given for BUY-00001"):
        build_instance(scores, "TOPSIS", standard_sheets["Terminated_Pairs"], buyer_places={"BUY-00002": 1})


def test_method_agreement_compares_the_orders_of_both_sides(scores):
    agreement = method_agreement(scores)
    assert list(zip(agreement["method_1"], agreement["method_2"])) == [("TOPSIS", "VIKOR"), ("TOPSIS", "FUZZY_TOPSIS"), ("VIKOR", "FUZZY_TOPSIS")]
    assert agreement[["buyers", "suppliers"]].stack().between(-1, 1).all()
    (u1, _), (u2, _) = scores.satisfaction("TOPSIS"), scores.satisfaction("VIKOR")
    by_hand = [np.corrcoef(pd.Series(a).rank(), pd.Series(b).rank())[0, 1] for a, b in zip(u1, u2)]
    assert agreement["buyers"].iloc[0] == pytest.approx(np.mean(by_hand))


@pytest.mark.parametrize("year, industry, message", [(2019, "Automotive", "needs data for"), (2023, "Packaging", "Only 0 Packaging")])
def test_markets_without_enough_data_are_refused(standard_sheets, year, industry, message):
    with pytest.raises(ValueError, match=message):
        yearly_scores(standard_sheets, year, industry)
