"""The seeded data generator, checked by the separate validator in scripts/validate_data.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.core import data_generator
from app.core.data_generator import (
    ALL_INDUSTRIES,
    SHEET_ORDER,
    eigen_metrics,
    generate_decision_matrix,
    generate_sheets,
    rounded_weights,
    tfn_from_judgment,
    write_workbook,
)
from app.core.dataset_generator import DatasetGenerator
from app.core.criteria import CriteriaConfig

spec = importlib.util.spec_from_file_location("validate_data", Path(__file__).resolve().parent.parent / "scripts" / "validate_data.py")
validate_data = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validate_data)


@pytest.fixture(scope="module")
def workbook(standard_sheets, tmp_path_factory):
    return write_workbook(standard_sheets, tmp_path_factory.mktemp("data") / "seed42.xlsx")


def test_generated_workbook_passes_every_validator_check(workbook):
    report, _ = validate_data.validate(workbook)
    failed = [row for row in report.rows if not row[1]]
    assert not failed, failed
    assert len(report.rows) >= 26


def test_same_seed_gives_identical_data_and_file(standard_sheets, workbook, tmp_path):
    again = generate_sheets(seed=42)
    for name in SHEET_ORDER:
        pd.testing.assert_frame_equal(standard_sheets[name], again[name], check_exact=True)
    assert write_workbook(again, tmp_path / "again.xlsx").read_bytes() == workbook.read_bytes()


def test_different_seed_changes_values_but_not_structure(standard_sheets):
    other = generate_sheets(seed=7)
    for name in SHEET_ORDER:
        assert list(other[name].columns) == list(standard_sheets[name].columns), name
        if name != "Fuzzy_TOPSIS_Ratings":
            assert len(other[name]) == len(standard_sheets[name]), name
    assert list(other["Suppliers"]["entity_id"]) == list(standard_sheets["Suppliers"]["entity_id"])
    assert not np.array_equal(other["Supplier_Ratings"]["raw_value"], standard_sheets["Supplier_Ratings"]["raw_value"])
    assert not np.array_equal(other["AHP_Pairwise"]["comparison_value"], standard_sheets["AHP_Pairwise"]["comparison_value"])
    assert list(other["Suppliers"]["country"]) != list(standard_sheets["Suppliers"]["country"])
    assert sorted(other["Suppliers"]["country"]) == sorted(standard_sheets["Suppliers"]["country"])


def test_standard_workbook_has_15_suppliers_and_5_buyers_in_one_industry(standard_sheets):
    assert len(standard_sheets) == 18
    suppliers, buyers = standard_sheets["Suppliers"], standard_sheets["Buyers"]
    assert (len(suppliers), len(buyers)) == (15, 5)
    assert set(suppliers["industry"]) == set(buyers["industry"]) == {"Automotive"}
    assert len(standard_sheets["Events_Log"]) == 41
    config = standard_sheets["Config"].set_index("parameter")["value"]
    assert config.to_dict() == {"tfn_delta": 1, "seed": 42, "n_suppliers": 15, "n_buyers": 5, "industry": "Automotive"}


def test_matching_inputs_have_capacities_and_standing_consent_pairs(standard_sheets):
    suppliers, buyers = standard_sheets["Suppliers"], standard_sheets["Buyers"]
    assert set(suppliers["capacity"].unique()) <= {1, 2, 3, 4}
    assert set(buyers["capacity"].unique()) <= {2, 3, 4, 5}
    assert suppliers["capacity"].notna().all() and buyers["capacity"].notna().all()

    pairs = standard_sheets["Matching_Acceptable_Pairs"]
    assert list(pairs.columns) == ["buyer_id", "supplier_id", "buyer_consents", "supplier_consents", "is_acceptable"]
    assert len(pairs) == 75 and pairs[["buyer_id", "supplier_id"]].drop_duplicates().shape[0] == 75
    assert pairs["is_acceptable"].eq(pairs["buyer_consents"] & pairs["supplier_consents"]).all()
    assert int(pairs["is_acceptable"].sum()) == 47

    lower_p = generate_sheets(seed=42, consent_probability=0.75)["Matching_Acceptable_Pairs"]
    assert len(lower_p) == 75 and int(lower_p["is_acceptable"].sum()) == 36
    assert lower_p["buyer_consents"].le(pairs["buyer_consents"]).all()
    assert lower_p["supplier_consents"].le(pairs["supplier_consents"]).all()


def test_matching_consent_pairs_are_same_industry_only(small_sheets):
    pairs = small_sheets["Matching_Acceptable_Pairs"]
    industry = {
        **dict(zip(small_sheets["Suppliers"]["entity_id"], small_sheets["Suppliers"]["industry"])),
        **dict(zip(small_sheets["Buyers"]["entity_id"], small_sheets["Buyers"]["industry"])),
    }
    assert (pairs["buyer_id"].map(industry) == pairs["supplier_id"].map(industry)).all()
    expected = sum(
        (small_sheets["Buyers"]["industry"] == ind).sum() * (small_sheets["Suppliers"]["industry"] == ind).sum()
        for ind in small_sheets["Buyers"]["industry"].unique()
    )
    assert len(pairs) == expected


def test_every_company_has_its_own_expert_who_judges_the_other_side(standard_sheets):
    experts = standard_sheets["Experts"]
    companies = [*standard_sheets["Buyers"]["entity_id"], *standard_sheets["Suppliers"]["entity_id"]]
    assert experts.groupby("company_id").size().to_dict() == {company: 1 for company in companies}
    judges_suppliers = experts["company_id"].str.startswith("BUY")
    assert (experts["entity_type"] == np.where(judges_suppliers, "supplier", "buyer")).all()
    assert (experts["organization_type"] == np.where(judges_suppliers, "Buyer", "Supplier")).all()
    # Each expert gives a new AHP matrix and a new DEMATEL matrix every year
    assert standard_sheets["AHP_Consistency"].groupby("expert_id")["year"].nunique().eq(6).all()
    assert standard_sheets["DEMATEL_Direct"].groupby(["expert_id", "year"]).size().eq(81).all()


def test_companies_weigh_the_criteria_differently(standard_sheets):
    average = standard_sheets["AHP_Weights_Avg"]
    for entity, companies in (("supplier", 5), ("buyer", 15)):
        rows = average[(average["entity_type"] == entity) & (average["year"] == 2023)]
        weights = rows.pivot(index="company_id", columns="criterion", values="avg_ahp_weight")
        assert len(weights) == companies == len(weights.drop_duplicates())
        assert weights.idxmax(axis=1).nunique() >= 3   # the most important criterion is not the same for everyone


def test_each_pair_has_its_own_fuzzy_ratings(standard_sheets):
    """Two buyers can rate the same supplier differently, because each one's own expert rates it."""
    ratings = standard_sheets["Fuzzy_TOPSIS_Ratings"].merge(standard_sheets["Experts"][["expert_id", "company_id"]], on="expert_id")
    assert ratings.groupby(["company_id", "entity_id", "year"]).size().eq(9).all()
    pairs = ratings[["company_id", "entity_id"]].drop_duplicates()
    assert len(pairs) == 2 * 15 * 5 and (pairs["company_id"].str[:3] != pairs["entity_id"].str[:3]).all()
    one = ratings[(ratings["entity_id"] == "SUP-00001") & (ratings["year"] == 2023)]
    means = one.pivot_table(index="company_id", columns="criterion", values="m", aggfunc="mean")
    assert len(means) == 5 and len(means.drop_duplicates()) >= 2
    full = ratings[(ratings["company_id"].str.startswith("BUY")) & (ratings["year"] == 2023)].pivot(
        index="company_id", columns=["entity_id", "criterion"], values="m"
    )
    assert len(full) == 5 == len(full.drop_duplicates())


# 17 suppliers is the smallest number in which one supplier stops operating
@pytest.fixture(scope="module")
def small_sheets():
    return generate_sheets(seed=42, n_suppliers=17, n_buyers=6, industry=ALL_INDUSTRIES)


def test_company_numbers_and_industry_can_be_chosen(small_sheets, standard_sheets):
    suppliers, buyers = small_sheets["Suppliers"], small_sheets["Buyers"]
    assert list(suppliers["entity_id"]) == [f"SUP-{i:05d}" for i in range(1, 18)]
    assert list(buyers["entity_id"]) == [f"BUY-{i:05d}" for i in range(1, 7)]
    assert suppliers["industry"].nunique() > 1
    config = small_sheets["Config"].set_index("parameter")["value"]
    assert (config["n_suppliers"], config["n_buyers"], config["industry"], config["seed"]) == (17, 6, ALL_INDUSTRIES, 42)

    for name, companies in (("Supplier_Ratings", suppliers), ("Buyer_Ratings", buyers)):
        assert set(small_sheets[name]["entity_id"]) == set(companies["entity_id"]), name
    everyone = set(suppliers["entity_id"]) | set(buyers["entity_id"])
    assert set(small_sheets["Qualification"]["entity_id"]) == set(small_sheets["Experts"]["company_id"]) == everyone
    assert set(small_sheets["Events_Log"]["entity_id"]) <= everyone
    # More companies give more events
    assert len(small_sheets["Events_Log"]) > len(standard_sheets["Events_Log"])

    # Companies only rate companies of their own industry
    industry = {**dict(zip(suppliers["entity_id"], suppliers["industry"])), **dict(zip(buyers["entity_id"], buyers["industry"]))}
    company = small_sheets["Experts"].set_index("expert_id")["company_id"]
    ratings = small_sheets["Fuzzy_TOPSIS_Ratings"]
    assert len(ratings) and (ratings["expert_id"].map(company).map(industry) == ratings["entity_id"].map(industry)).all()


def test_experts_stop_judging_when_their_company_stops_operating(small_sheets):
    stopped = small_sheets["Suppliers"].dropna(subset=["deactivation_year"])
    assert len(stopped) == 1
    company, last = stopped["entity_id"].iloc[0], int(stopped["deactivation_year"].iloc[0])
    panel = small_sheets["Experts"].loc[small_sheets["Experts"]["company_id"] == company, "expert_id"]
    for name in ("AHP_Pairwise", "AHP_Weights", "AHP_Consistency", "DEMATEL_Direct"):
        given = small_sheets[name][small_sheets[name]["expert_id"].isin(panel)]
        assert sorted(given["year"].unique()) == list(range(2018, last + 1)), name
    average = small_sheets["AHP_Weights_Avg"]
    assert average.loc[average["company_id"] == company, "year"].max() == last


def test_adding_companies_keeps_the_judgments_of_the_others(standard_sheets):
    larger = generate_sheets(seed=42, n_suppliers=16, n_buyers=5)   # small enough that no supplier stops operating
    same = set(standard_sheets["Experts"]["expert_id"])
    for name in ("Experts", "AHP_Pairwise", "AHP_Weights", "AHP_Consistency", "DEMATEL_Direct"):
        kept = larger[name][larger[name]["expert_id"].isin(same)].reset_index(drop=True)
        pd.testing.assert_frame_equal(kept, standard_sheets[name], check_exact=True)


def test_chosen_company_numbers_pass_every_validator_check(small_sheets, tmp_path):
    report, _ = validate_data.validate(write_workbook(small_sheets, tmp_path / "small.xlsx"))
    failed = [row for row in report.rows if not row[1]]
    assert not failed, failed
    assert len(report.rows) >= 26


def test_same_seed_and_settings_give_identical_data(small_sheets):
    again = generate_sheets(seed=42, n_suppliers=17, n_buyers=6, industry=ALL_INDUSTRIES)
    for name in SHEET_ORDER:
        pd.testing.assert_frame_equal(small_sheets[name], again[name], check_exact=True)


def test_unknown_industry_is_refused():
    with pytest.raises(ValueError, match="Unknown industry 'Mining'"):
        generate_sheets(seed=1, industry="Mining")


def test_a_market_too_large_for_an_excel_sheet_is_refused():
    with pytest.raises(ValueError, match="10000 possible pairs need up to 1,080,000 rows in one sheet"):
        generate_sheets(seed=1, n_suppliers=200, n_buyers=50)


@pytest.mark.parametrize(
    "sizes",
    [{"n_suppliers": 4}, {"n_suppliers": 501}, {"n_buyers": 4}, {"n_buyers": 201}, {"n_suppliers": 50.5}, {"n_buyers": True}],
)
def test_company_numbers_outside_the_limits_are_refused(sizes):
    with pytest.raises(ValueError, match="whole number"):
        generate_sheets(seed=1, **sizes)


def test_scaled_counts_keep_the_proportions_and_the_total():
    counts = {"a": 14, "b": 15, "c": 71}
    assert data_generator._scaled(counts, 100) == counts
    assert data_generator._scaled(counts, 10) == {"a": 1, "b": 2, "c": 7}   # 1.4, 1.5 and 7.1: the unit left goes to b
    for total in range(250):
        assert sum(data_generator._scaled(counts, total).values()) == total


def test_file_names_tell_the_size_and_industry():
    assert data_generator.workbook_filename(42) == "syn_data_seed42_15sup_5buy_automotive.xlsx"
    assert data_generator.workbook_filename(42, 30, 8, "Food & Beverage") == "syn_data_seed42_30sup_8buy_food_beverage.xlsx"
    assert data_generator.workbook_filename(42, 100, 25, ALL_INDUSTRIES) == "syn_data_seed42_100sup_25buy_all_industries.xlsx"


def test_data_reaches_the_cr_limit_and_regenerates_matrices(standard_sheets, monkeypatch):
    """Noise is high enough that some matrices fail CR <= 0.10 on the first draw and get redrawn."""
    consistency = standard_sheets["AHP_Consistency"]
    assert 0.08 <= consistency["CR"].max() <= 0.10

    attempts = []
    original = data_generator.eigen_metrics

    def counted(matrix):
        result = original(matrix)
        attempts.append(result[3])
        return result

    monkeypatch.setattr(data_generator, "eigen_metrics", counted)
    pairwise, _, stored = data_generator._generate_ahp(
        42, standard_sheets["Experts"], data_generator._last_years(standard_sheets["Suppliers"], standard_sheets["Buyers"])
    )
    assert sum(cr > data_generator.MAX_CR for cr in attempts) > 0
    assert len(attempts) > len(stored) == 120
    assert stored["CR"].max() <= data_generator.MAX_CR
    pd.testing.assert_frame_equal(pairwise, standard_sheets["AHP_Pairwise"])


def test_average_weights_keep_companies_and_years_apart():
    experts = pd.DataFrame({"expert_id": ["A", "B", "C"], "company_id": ["BUY-1", "BUY-1", "BUY-2"], "entity_type": ["supplier"] * 3})
    weights = pd.DataFrame(
        [("A", "S1", 2018, "Q", 0.1), ("B", "S1", 2018, "Q", 0.3), ("C", "S1", 2018, "Q", 0.9), ("A", "S2", 2019, "Q", 0.5)],
        columns=["expert_id", "scenario_id", "year", "criterion", "ahp_weight"],
    )
    average = data_generator._average_weights(weights, experts)
    assert average.values.tolist() == [
        ["BUY-1", "S1", 2018, "supplier", "Q", 0.2, 2],
        ["BUY-2", "S1", 2018, "supplier", "Q", 0.9, 1],
        ["BUY-1", "S2", 2019, "supplier", "Q", 0.5, 1],
    ]


def test_average_weights_sheet_covers_every_company_and_year(standard_sheets):
    average = standard_sheets["AHP_Weights_Avg"]
    assert len(average) == 20 * 6 * 9
    assert average["expert_count"].eq(1).all()
    totals = average.groupby(["company_id", "year"])["avg_ahp_weight"].sum()
    assert np.abs(totals - 1).max() < 1e-12

    weights = standard_sheets["AHP_Weights"]
    panel = ["EXP-00001"]   # BUY-00001's expert
    given = weights[weights["expert_id"].isin(panel) & (weights["year"] == 2018) & (weights["criterion"] == "Quality Performance")]
    row = average[(average["company_id"] == "BUY-00001") & (average["year"] == 2018) & (average["criterion"] == "Quality Performance")]
    assert len(given) == 1 and len(row) == 1
    assert row["avg_ahp_weight"].iloc[0] == pytest.approx(given["ahp_weight"].sum(), abs=1e-12)


@pytest.mark.parametrize("entity, companies", [("supplier", 5), ("buyer", 15)])
def test_expert_weight_scenarios_match_the_sheets(standard_sheets, entity, companies):
    average = standard_sheets["AHP_Weights_Avg"].set_index(["company_id", "year", "criterion"])
    given = standard_sheets["AHP_Weights"].set_index(["expert_id", "year", "criterion"])["ahp_weight"]
    experts = standard_sheets["Experts"].set_index("expert_id")

    scenarios = data_generator.expert_weight_scenarios(standard_sheets, entity)
    assert len({(s["company_id"], s["year"]) for s in scenarios}) == len(scenarios) == companies * 6
    for scenario in scenarios:
        company, year = scenario["company_id"], scenario["year"]
        assert len(scenario["experts"]) == 1
        for expert in scenario["experts"]:
            who = experts.loc[expert["expert_id"]]
            assert (who["entity_type"], who["company_id"], who["industry"], who["role"]) == (entity, company, scenario["industry"], expert["role"])
        assert len(scenario["rows"]) == 9
        for row in scenario["rows"]:
            stored = average.loc[(company, year, row["criterion"])]
            assert row["avg_ahp_weight"] == stored["avg_ahp_weight"] and row["expert_count"] == stored["expert_count"]
            assert row["expert_weights"] == {e["expert_id"]: given[(e["expert_id"], year, row["criterion"])] for e in scenario["experts"]}
        values = [row["avg_ahp_weight"] for row in scenario["rows"]]
        assert values == sorted(values, reverse=True)


def test_config_records_seed_and_tfn_delta():
    sheets = generate_sheets(seed=3, tfn_delta=2)
    config = sheets["Config"].set_index("parameter")["value"]
    assert config["seed"] == 3 and config["tfn_delta"] == 2
    fuzzy = sheets["AHP_Pairwise_Fuzzy"]
    pairs = sheets["AHP_Pairwise"]["comparison_value"]
    row = fuzzy[pairs == 3].iloc[0]
    assert (row["l"], row["m"], row["u"]) == (1, 3, 5)


@pytest.mark.parametrize(
    "value, expected",
    [(1, (1, 1, 1)), (2, (1, 2, 3)), (8, (7, 8, 9)), (9, (9, 9, 9)), (0.5, (1 / 3, 1 / 2, 1)), (1 / 9, (1 / 9, 1 / 9, 1 / 9))],
)
def test_tfn_scale_matches_methods_tex(value, expected):
    assert tfn_from_judgment(value, 1) == pytest.approx(expected)


def test_eigen_metrics_on_the_classic_matrix():
    n = 9
    priorities = np.arange(1, n + 1, dtype=float)
    weights, lambda_max, ci, cr = eigen_metrics(np.outer(priorities, 1 / priorities))
    assert weights == pytest.approx(priorities / priorities.sum())
    assert lambda_max == pytest.approx(9)
    assert ci == pytest.approx(0, abs=1e-9) and cr == pytest.approx(0, abs=1e-9)


def test_rounded_weights_sum_to_one_and_stay_close():
    exact = np.random.default_rng(0).dirichlet(np.ones(9))
    rounded = rounded_weights(exact)
    assert sum(rounded) == pytest.approx(1, abs=1e-12)
    assert np.abs(np.array(rounded) - exact).max() < 1e-4


@pytest.mark.parametrize("entity", ["supplier", "buyer"])
def test_decision_matrix_for_the_app(entity):
    first = generate_decision_matrix(entity, 12, seed=5)
    assert first.equals(generate_decision_matrix(entity, 12, seed=5))
    assert not first.equals(generate_decision_matrix(entity, 12, seed=6))
    assert list(first.columns) == ["ID", *[r for r in first.columns if r != "ID"]]
    assert set(first.columns) - {"ID"} == set(CriteriaConfig.get_criteria_names(entity))
    assert first["ID"].iloc[0] == f"{'SUP' if entity == 'supplier' else 'BUY'}-00001"
    assert first.drop(columns="ID").stack().between(1, 10).all()


def test_dataset_generator_saves_the_new_generator_output(tmp_path):
    dataset = DatasetGenerator(data_dir=tmp_path).generate("supplier", 15, seed=9)
    pd.testing.assert_frame_equal(dataset, generate_decision_matrix("supplier", 15, seed=9))
    assert (tmp_path / "supplier" / "datasets" / "supplier_dataset.csv").exists()
