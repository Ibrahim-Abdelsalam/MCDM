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
