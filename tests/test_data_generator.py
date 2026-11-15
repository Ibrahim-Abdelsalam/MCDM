"""The seeded data generator, checked by the separate validator in scripts/validate_data.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.core import data_generator
from app.core.data_generator import (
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
def workbook(platform_sheets, tmp_path_factory):
    return write_workbook(platform_sheets, tmp_path_factory.mktemp("data") / "seed42.xlsx")


def test_generated_workbook_passes_every_validator_check(workbook):
    report, _ = validate_data.validate(workbook)
    failed = [row for row in report.rows if not row[1]]
    assert not failed, failed
    assert len(report.rows) >= 30


def test_same_seed_gives_identical_data_and_file(platform_sheets, workbook, tmp_path):
    again = generate_sheets(seed=42)
    for name in SHEET_ORDER:
        pd.testing.assert_frame_equal(platform_sheets[name], again[name], check_exact=True)
    assert write_workbook(again, tmp_path / "again.xlsx").read_bytes() == workbook.read_bytes()


def test_different_seed_changes_values_but_not_structure(platform_sheets):
    other = generate_sheets(seed=7)
    for name in SHEET_ORDER:
        assert list(other[name].columns) == list(platform_sheets[name].columns), name
        if name != "Fuzzy_TOPSIS_Ratings":
            assert len(other[name]) == len(platform_sheets[name]), name
    assert list(other["Suppliers"]["entity_id"]) == list(platform_sheets["Suppliers"]["entity_id"])
    assert not np.array_equal(other["Supplier_Ratings"]["raw_value"], platform_sheets["Supplier_Ratings"]["raw_value"])
    assert not np.array_equal(other["AHP_Pairwise"]["comparison_value"], platform_sheets["AHP_Pairwise"]["comparison_value"])
    assert list(other["Suppliers"]["industry"]) != list(platform_sheets["Suppliers"]["industry"])
    assert sorted(other["Suppliers"]["industry"]) == sorted(platform_sheets["Suppliers"]["industry"])


def test_standard_workbook_has_100_suppliers_and_25_buyers(platform_sheets):
    assert (len(platform_sheets["Suppliers"]), len(platform_sheets["Buyers"])) == (100, 25)
    assert (len(platform_sheets["Events_Log"]), len(platform_sheets["Relationships"])) == (256, 345)
    assert list(platform_sheets["Config"]["parameter"]) == ["tfn_delta", "seed"]


@pytest.fixture(scope="module")
def small_sheets():
    return generate_sheets(seed=42, n_suppliers=30, n_buyers=8)


def test_company_numbers_can_be_chosen(small_sheets, platform_sheets):
    suppliers, buyers = small_sheets["Suppliers"], small_sheets["Buyers"]
    assert list(suppliers["entity_id"]) == [f"SUP-{i:05d}" for i in range(1, 31)]
    assert list(buyers["entity_id"]) == [f"BUY-{i:05d}" for i in range(1, 9)]
    config = small_sheets["Config"].set_index("parameter")["value"]
    assert (config["n_suppliers"], config["n_buyers"], config["seed"]) == (30, 8, 42)

    for name, companies in (("Supplier_Ratings", suppliers), ("Supplier_Business_Vars", suppliers), ("Buyer_Ratings", buyers), ("Buyer_Business_Vars", buyers)):
        assert set(small_sheets[name]["entity_id"]) == set(companies["entity_id"]), name
    everyone = set(suppliers["entity_id"]) | set(buyers["entity_id"])
    assert set(small_sheets["Qualification"]["entity_id"]) == everyone
    assert set(small_sheets["Events_Log"]["entity_id"]) <= everyone
    assert set(small_sheets["Fuzzy_TOPSIS_Ratings"]["entity_id"]) <= everyone
    relationships = small_sheets["Relationships"]
    assert set(relationships["supplier_id"]) <= set(suppliers["entity_id"]) and set(relationships["buyer_id"]) == set(buyers["entity_id"])
    # Fewer companies give fewer events and relationships
    assert 0 < len(small_sheets["Events_Log"]) < len(platform_sheets["Events_Log"])
    assert 0 < len(relationships) < len(platform_sheets["Relationships"])

    # The experts and their judgments do not depend on the number of companies
    for name in ("Experts", "AHP_Pairwise", "AHP_Weights", "AHP_Weights_Avg", "AHP_Consistency", "DEMATEL_Direct"):
        pd.testing.assert_frame_equal(small_sheets[name], platform_sheets[name], check_exact=True)


def test_chosen_company_numbers_pass_every_validator_check(small_sheets, tmp_path):
    report, _ = validate_data.validate(write_workbook(small_sheets, tmp_path / "small.xlsx"))
    failed = [row for row in report.rows if not row[1]]
    assert not failed, failed
    assert len(report.rows) >= 30


def test_same_seed_and_company_numbers_give_identical_data(small_sheets):
    again = generate_sheets(seed=42, n_suppliers=30, n_buyers=8)
    for name in SHEET_ORDER:
        pd.testing.assert_frame_equal(small_sheets[name], again[name], check_exact=True)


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


def test_other_company_numbers_get_their_own_file_name():
    assert data_generator.workbook_filename(42) == "syn_data_seed42.xlsx"
    assert data_generator.workbook_filename(42, 30, 8) == "syn_data_seed42_30sup_8buy.xlsx"


def test_data_reaches_the_cr_limit_and_regenerates_matrices(platform_sheets, monkeypatch):
    """Noise is high enough that some matrices fail CR <= 0.10 on the first draw and get redrawn."""
    consistency = platform_sheets["AHP_Consistency"]
    assert 0.08 <= consistency["CR"].max() <= 0.10

    attempts = []
    original = data_generator.eigen_metrics

    def counted(matrix):
        result = original(matrix)
        attempts.append(result[3])
        return result

    monkeypatch.setattr(data_generator, "eigen_metrics", counted)
    pairwise, _, stored = data_generator._generate_ahp(42, data_generator._generate_experts(42))
    assert sum(cr > data_generator.MAX_CR for cr in attempts) > 0
    assert len(attempts) > len(stored) == 420
    assert stored["CR"].max() <= data_generator.MAX_CR
    pd.testing.assert_frame_equal(pairwise, platform_sheets["AHP_Pairwise"])


def test_average_weights_keep_scenarios_and_entity_types_apart():
    experts = pd.DataFrame({"expert_id": ["A", "B", "C"], "entity_type": ["supplier", "supplier", "buyer"]})
    weights = pd.DataFrame(
        [("A", "S1", 2018, "Q", 0.1), ("B", "S1", 2018, "Q", 0.3), ("C", "S1", 2018, "Q", 0.9), ("A", "S2", 2019, "Q", 0.5)],
        columns=["expert_id", "scenario_id", "year", "criterion", "ahp_weight"],
    )
    average = data_generator._average_weights(weights, experts)
    assert average.values.tolist() == [
        ["S1", 2018, "supplier", "Q", 0.2, 2],
        ["S1", 2018, "buyer", "Q", 0.9, 1],
        ["S2", 2019, "supplier", "Q", 0.5, 1],
    ]


def test_average_weights_sheet_covers_every_scenario(platform_sheets):
    average = platform_sheets["AHP_Weights_Avg"]
    assert len(average) == 42 * 2 * 9
    assert average["expert_count"].eq(5).all()
    totals = average.groupby(["scenario_id", "entity_type"])["avg_ahp_weight"].sum()
    assert np.abs(totals - 1).max() < 1e-12

    weights = platform_sheets["AHP_Weights"]
    panel = [f"EXP-{i:05d}" for i in range(1, 6)]
    given = weights[weights["expert_id"].isin(panel) & (weights["scenario_id"] == "SCN-2018-FMC") & (weights["criterion"] == "Quality Performance")]
    row = average[(average["scenario_id"] == "SCN-2018-FMC") & (average["criterion"] == "Quality Performance")]
    assert len(given) == 5 and len(row) == 1
    assert row["avg_ahp_weight"].iloc[0] == pytest.approx(given["ahp_weight"].sum() / 5, abs=1e-12)


@pytest.mark.parametrize("entity", ["supplier", "buyer"])
def test_expert_weight_scenarios_match_the_sheets(platform_sheets, entity):
    average = platform_sheets["AHP_Weights_Avg"].set_index(["scenario_id", "entity_type", "criterion"])
    given = platform_sheets["AHP_Weights"].set_index(["expert_id", "scenario_id", "criterion"])["ahp_weight"]
    experts = platform_sheets["Experts"].set_index("expert_id")

    scenarios = data_generator.expert_weight_scenarios(42, entity)
    assert len(scenarios) == 42
    for scenario in scenarios:
        assert len(scenario["experts"]) == 5
        for expert in scenario["experts"]:
            who = experts.loc[expert["expert_id"]]
            assert (who["entity_type"], who["industry"], who["role"]) == (entity, scenario["industry"], expert["role"])
        assert len(scenario["rows"]) == 9
        for row in scenario["rows"]:
            stored = average.loc[(scenario["scenario_id"], entity, row["criterion"])]
            assert row["avg_ahp_weight"] == stored["avg_ahp_weight"] and row["expert_count"] == stored["expert_count"]
            assert row["expert_weights"] == {e["expert_id"]: given[(e["expert_id"], scenario["scenario_id"], row["criterion"])] for e in scenario["experts"]}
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
