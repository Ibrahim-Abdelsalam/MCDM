"""WeightSchemeDialog: the pairwise matrix goes through AHP and Fuzzy AHP, and the final weights are saved."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt6")

from PyQt6.QtWidgets import QApplication, QMessageBox

from app.core.ahp import AHPSolver
from app.core.data_generator import expert_weight_scenarios
from app.core.fuzzy_ahp import FuzzyAHPSolver
from app.gui import weight_dialog
from app.gui.weight_dialog import WeightSchemeDialog


class FakeWeightManager:
    """Keeps saved schemes in memory, so tests never touch the real scheme files."""

    def __init__(self) -> None:
        self.saved: list[tuple[str, str, dict[str, float]]] = []

    def save_scheme(self, entity_type: str, name: str, weights: dict[str, float]) -> None:
        self.saved.append((entity_type, name, weights))

    def list_schemes(self, entity_type: str) -> list[str]:
        return []


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def dialog(qapp, monkeypatch):
    monkeypatch.setattr(weight_dialog, "WeightSchemeManager", FakeWeightManager)
    return WeightSchemeDialog("supplier")


def _set_judgment(dialog: WeightSchemeDialog, i: int, j: int, value: float) -> None:
    dialog.matrix_table.cellWidget(i, j).setValue(value)


def _table_matrix(dialog: WeightSchemeDialog) -> np.ndarray:
    n = len(dialog.criteria_names)
    return np.array([[dialog.matrix_table.cellWidget(i, j).value() for j in range(n)] for i in range(n)])


def test_preview_shows_consistency_and_crisp_next_to_fuzzy_weights(dialog):
    _set_judgment(dialog, 0, 1, 3.0)
    expected_ahp = AHPSolver().analyze(_table_matrix(dialog), dialog.criteria_names)
    expected_fuzzy = FuzzyAHPSolver().analyze(expected_ahp)

    text = dialog.preview_text.toPlainText()
    assert f"CR = {expected_ahp.cr:.4f}" in text
    assert f"CI = {expected_ahp.ci:.4f}" in text
    top = expected_fuzzy.comparison_df.iloc[0]
    assert top["Criterion"] in text
    assert f"{top['AHP_Weight']:.4f}" in text
    assert f"{top['Fuzzy_Weight']:.4f}" in text
    assert f"{top['GM_Weight']:.4f}" in text
    assert f"{top['Method_Shift']:+.4f}" in text
    assert f"{top['Fuzzy_Shift']:+.4f}" in text


def test_save_stores_the_final_fuzzy_weights(dialog, monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    _set_judgment(dialog, 0, 1, 3.0)
    expected_ahp = AHPSolver().analyze(_table_matrix(dialog), dialog.criteria_names)
    expected_fuzzy = FuzzyAHPSolver().analyze(expected_ahp)

    dialog.name_input.setText("Quality Focused")
    dialog.save_scheme()

    assert dialog.weight_manager.saved == [("supplier", "Quality Focused", expected_fuzzy.weights)]
    assert expected_fuzzy.weights != expected_ahp.weights


def test_tfn_delta_changes_the_preview_and_saved_weights(dialog, monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    _set_judgment(dialog, 0, 1, 3.0)
    expected_ahp = AHPSolver().analyze(_table_matrix(dialog), dialog.criteria_names)
    expected_fuzzy = FuzzyAHPSolver().analyze(expected_ahp, tfn_delta=2)
    before = dialog.preview_text.toPlainText()

    dialog.tfn_delta_input.setValue(2.0)
    assert dialog.preview_text.toPlainText() != before
    assert f"{expected_fuzzy.comparison_df.iloc[0]['Fuzzy_Weight']:.4f}" in dialog.preview_text.toPlainText()

    dialog.name_input.setText("Wider Spread")
    dialog.save_scheme()
    assert dialog.weight_manager.saved == [("supplier", "Wider Spread", expected_fuzzy.weights)]


def test_inconsistent_matrix_is_flagged_and_not_saved(dialog, monkeypatch):
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _parent, title, text: warnings.append(title))
    _set_judgment(dialog, 0, 1, 9.0)
    _set_judgment(dialog, 1, 2, 9.0)
    _set_judgment(dialog, 2, 0, 9.0)
    assert "Inconsistent: CR > 0.10" in dialog.preview_text.toPlainText()

    dialog.name_input.setText("Bad Scheme")
    dialog.save_scheme()

    assert dialog.weight_manager.saved == []
    assert warnings == ["Inconsistent Matrix"]


def test_expert_averages_tab_follows_the_selected_seed_and_scenario(dialog):
    assert dialog.experts_table.rowCount() == 0  # nothing is generated until the tab opens
    dialog.tab_widget.setCurrentIndex(dialog.experts_tab_index)

    def expected_top_row(seed, year, industry):
        scenarios = expert_weight_scenarios(seed, "supplier")
        scenario = next(s for s in scenarios if s["year"] == year and s["industry"] == industry)
        row = scenario["rows"][0]
        return [row["criterion"], *[f"{row['expert_weights'][e['expert_id']]:.4f}" for e in scenario["experts"]], f"{row['avg_ahp_weight']:.5f}", "5"]

    def top_row():
        table = dialog.experts_table
        return [table.item(0, c).text() for c in range(table.columnCount())]

    assert top_row() == expected_top_row(42, 2018, "FMCG")
    assert dialog.experts_table.rowCount() == 10
    total = dialog.experts_table.item(9, dialog.experts_table.columnCount() - 2)
    assert total.text() == "1.00000"

    dialog.experts_year_input.setCurrentText("2023")
    dialog.experts_industry_input.setCurrentText("Packaging")
    assert top_row() == expected_top_row(42, 2023, "Packaging")

    dialog.experts_seed_input.setValue(7)
    assert top_row() == expected_top_row(7, 2023, "Packaging")
