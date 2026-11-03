"""
weight_dialog.py — Dialog for creating, viewing, and deleting weight schemes.

A pairwise comparison matrix goes through AHP (eigenvector weights + consistency check) and then
Fuzzy AHP, whose final weights are the ones saved in the scheme.
"""

from __future__ import annotations

import json
import numpy as np

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
    QHeaderView,
    QDoubleSpinBox,
    QSpinBox,
)

from app.core.ahp import AHPResult, AHPSolver
from app.core.criteria import CriteriaConfig
from app.core.data_generator import EXPERT_INDUSTRIES, YEARS, expert_weight_scenarios
from app.core.fuzzy_ahp import FuzzyAHPResult, FuzzyAHPSolver
from app.core.weight_manager import WeightSchemeManager
from app.config import DIMENSIONS
from app.gui.widgets import confirm_delete, make_scroll_area


class WeightSchemeDialog(QDialog):
    """Dialog to manage criteria weight profiles using AHP and Fuzzy AHP."""

    def __init__(self, entity_type: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.entity_type = entity_type.lower()
        self.weight_manager = WeightSchemeManager()
        self.criteria_names = CriteriaConfig.get_criteria_names(self.entity_type)

        self.setWindowTitle(f"Manage {entity_type.title()} Weight Schemes (AHP + Fuzzy AHP)")
        self.setMinimumSize(DIMENSIONS["dialog_width"] + 200, DIMENSIONS["dialog_height"] + 100)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMaximizeButtonHint)

        self._setup_ui()
        self.refresh_schemes_list()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        header = QLabel(f"{self.entity_type.title()} Weight Management (AHP + Fuzzy AHP)")
        header.setProperty("role", "header")
        layout.addWidget(header)

        self.tab_widget = QTabWidget()
        layout.addWidget(self.tab_widget)

        self._setup_create_tab()
        self._setup_view_tab()
        self._setup_experts_tab()

        btn_layout = QHBoxLayout()
        btn_layout.setContentsMargins(14, 0, 14, 14)
        btn_layout.addStretch()
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

    def _setup_create_tab(self) -> None:
        tab = QWidget()
        tab_layout = QHBoxLayout(tab)
        tab_layout.setContentsMargins(14, 14, 14, 14)
        tab_layout.setSpacing(14)

        # Left Column: Inputs
        left_pane = QWidget()
        left_layout = QVBoxLayout(left_pane)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)

        name_layout = QHBoxLayout()
        name_lbl = QLabel("Scheme Name:")
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Quality Focused...")
        name_layout.addWidget(name_lbl)
        name_layout.addWidget(self.name_input)
        left_layout.addLayout(name_layout)

        delta_layout = QHBoxLayout()
        delta_layout.addWidget(QLabel("Fuzzy spread (tfn_delta):"))
        self.tfn_delta_input = QDoubleSpinBox()
        self.tfn_delta_input.setRange(0.0, 8.0)
        self.tfn_delta_input.setSingleStep(0.5)
        self.tfn_delta_input.setValue(1.0)
        self.tfn_delta_input.valueChanged.connect(lambda _value: self.update_preview())
        delta_layout.addWidget(self.tfn_delta_input)
        delta_layout.addStretch()
        left_layout.addLayout(delta_layout)

        # AHP Matrix Table
        n = len(self.criteria_names)
        self.matrix_table = QTableWidget(n, n)
        self.matrix_table.setHorizontalHeaderLabels(self.criteria_names)
        self.matrix_table.setVerticalHeaderLabels(self.criteria_names)
        
        # Populate initial matrix with 1.0s
        self._is_updating = False
        for i in range(n):
            for j in range(n):
                spinbox = QDoubleSpinBox()
                spinbox.setRange(1/9, 9.0)
                spinbox.setDecimals(4)
                spinbox.setValue(1.0)
                if i == j:
                    spinbox.setEnabled(False) # Diagonal is always 1
                
                # We need to capture i and j properly
                spinbox.valueChanged.connect(lambda val, r=i, c=j: self._on_matrix_change(r, c, val))
                self.matrix_table.setCellWidget(i, j, spinbox)

        # Auto resize
        self.matrix_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.matrix_table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        
        left_layout.addWidget(self.matrix_table)

        self.save_btn = QPushButton("Calculate & Save Weight Scheme")
        self.save_btn.setProperty("class", "success")
        self.save_btn.style().unpolish(self.save_btn)
        self.save_btn.style().polish(self.save_btn)
        self.save_btn.clicked.connect(self.save_scheme)
        left_layout.addWidget(self.save_btn)

        tab_layout.addWidget(left_pane, 3)

        # Right Column: Consistency and Weights Preview
        right_pane = QFrame()
        right_pane.setProperty("role", "card")
        right_pane.style().unpolish(right_pane)
        right_pane.style().polish(right_pane)
        
        right_layout = QVBoxLayout(right_pane)
        
        preview_title = QLabel("Crisp AHP vs Fuzzy AHP Weights")
        preview_title.setProperty("role", "subheader")
        preview_title.style().unpolish(preview_title)
        preview_title.style().polish(preview_title)
        right_layout.addWidget(preview_title)

        self.preview_text = QTextBrowser()
        self.preview_text.setFrameShape(QFrame.Shape.NoFrame)
        right_layout.addWidget(self.preview_text)

        tab_layout.addWidget(right_pane, 2)
        self.tab_widget.addTab(tab, "Create Scheme (AHP + Fuzzy AHP)")
        self.update_preview()

    def _on_matrix_change(self, row: int, col: int, val: float) -> None:
        """Handle reciprocal mirroring and update preview."""
        if self._is_updating or row == col:
            return
            
        self._is_updating = True
        try:
            # Set reciprocal
            recip_spinbox = self.matrix_table.cellWidget(col, row)
            if recip_spinbox and val != 0:
                recip_spinbox.setValue(1.0 / val)
        finally:
            self._is_updating = False
            
        self.update_preview()

    def _calculate_weights(self) -> tuple[AHPResult, FuzzyAHPResult] | None:
        """Run AHP and then Fuzzy AHP on the pairwise matrix in the table."""
        n = len(self.criteria_names)
        if n < 2:
            return None

        matrix = np.ones((n, n))
        for i in range(n):
            for j in range(n):
                widget = self.matrix_table.cellWidget(i, j)
                if isinstance(widget, QDoubleSpinBox):
                    matrix[i, j] = widget.value()

        ahp_result = AHPSolver().analyze(matrix, self.criteria_names)
        return ahp_result, FuzzyAHPSolver().analyze(ahp_result, tfn_delta=self.tfn_delta_input.value())

    def update_preview(self) -> None:
        """Update the consistency check and the crisp vs fuzzy weights preview."""
        results = self._calculate_weights()
        if results is None:
            self.preview_text.setHtml("<p>No criteria found.</p>")
            return

        ahp_result, fuzzy_result = results
        status_color = "#15803d" if ahp_result.is_consistent else "#b91c1c"
        status = "Consistent" if ahp_result.is_consistent else "Inconsistent: CR &gt; 0.10"
        html_lines = [
            f"<p><b style='color: {status_color};'>{status}</b><br/>",
            f"&lambda;max = {ahp_result.lambda_max:.4f}<br/>",
            f"CI = {ahp_result.ci:.4f}<br/>",
            f"CR = {ahp_result.cr:.4f}</p>",
            "<table width='100%' cellpadding='3'>",
            "<tr><th align='left'>#</th><th align='left'>Criterion</th><th align='right'>AHP</th>"
            "<th align='right'>GM</th><th align='right'>Fuzzy</th><th align='right'>Method</th>"
            "<th align='right'>Fuzzy shift</th><th align='right'>Total</th></tr>",
        ]
        for row in fuzzy_result.comparison_df.itertuples(index=False):
            html_lines.append(
                f"<tr><td>{row.Rank}</td><td>{row.Criterion}</td><td align='right'>{row.AHP_Weight:.4f}</td>"
                f"<td align='right'>{row.GM_Weight:.4f}</td><td align='right'>{row.Fuzzy_Weight:.4f}</td>"
                f"<td align='right'>{row.Method_Shift:+.4f}</td><td align='right'>{row.Fuzzy_Shift:+.4f}</td>"
                f"<td align='right'>{row.Shift:+.4f}</td></tr>"
            )
        html_lines.append("</table>")
        html_lines.append("<p>GM = geometric mean of the same judgments. Method = GM - AHP. Fuzzy shift = Fuzzy - GM.</p>")
        self.preview_text.setHtml("".join(html_lines))

    def save_scheme(self) -> None:
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Validation Error", "Weight scheme name cannot be empty.")
            return

        results = self._calculate_weights()
        if results is None:
            return

        ahp_result, fuzzy_result = results
        if not ahp_result.is_consistent:
            QMessageBox.warning(
                self,
                "Inconsistent Matrix",
                f"The pairwise matrix is inconsistent (CR = {ahp_result.cr:.4f} > 0.10). "
                "Revise the judgments before saving this scheme.",
            )
            return

        try:
            # Save the final Fuzzy AHP weights
            self.weight_manager.save_scheme(self.entity_type, name, fuzzy_result.weights)
            QMessageBox.information(self, "Success", f"Weight scheme '{name}' saved successfully.")
            
            self.name_input.clear()
            # Reset matrix
            self._is_updating = True
            n = len(self.criteria_names)
            for i in range(n):
                for j in range(n):
                    widget = self.matrix_table.cellWidget(i, j)
                    if widget:
                        widget.setValue(1.0)
            self._is_updating = False
            self.update_preview()
            self.refresh_schemes_list()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save weight scheme: {e}")

    # -------- View Tab --------
    def _setup_view_tab(self) -> None:
        tab = QWidget()
        tab_layout = QHBoxLayout(tab)
        tab_layout.setContentsMargins(14, 14, 14, 14)

        list_pane = QWidget()
        list_layout = QVBoxLayout(list_pane)
        self.schemes_list = QListWidget()
        self.schemes_list.currentItemChanged.connect(self.show_scheme_details)
        list_layout.addWidget(self.schemes_list)

        action_layout = QHBoxLayout()
        self.delete_btn = QPushButton("Delete Selected")
        self.delete_btn.setProperty("class", "danger")
        self.delete_btn.style().unpolish(self.delete_btn)
        self.delete_btn.style().polish(self.delete_btn)
        self.delete_btn.clicked.connect(self.delete_selected_scheme)
        self.refresh_btn = QPushButton("Refresh List")
        self.refresh_btn.setProperty("class", "flat")
        self.refresh_btn.style().unpolish(self.refresh_btn)
        self.refresh_btn.style().polish(self.refresh_btn)
        self.refresh_btn.clicked.connect(self.refresh_schemes_list)
        action_layout.addWidget(self.delete_btn)
        action_layout.addStretch()
        action_layout.addWidget(self.refresh_btn)
        list_layout.addLayout(action_layout)
        tab_layout.addWidget(list_pane, 3)

        details_pane = QFrame()
        details_pane.setProperty("role", "card")
        details_pane.style().unpolish(details_pane)
        details_pane.style().polish(details_pane)
        details_layout = QVBoxLayout(details_pane)
        details_title = QLabel("Scheme Weights Profile")
        details_title.setProperty("role", "subheader")
        details_title.style().unpolish(details_title)
        details_title.style().polish(details_title)
        details_layout.addWidget(details_title)
        self.details_text = QTextBrowser()
        self.details_text.setFrameShape(QFrame.Shape.NoFrame)
        details_layout.addWidget(self.details_text)
        tab_layout.addWidget(details_pane, 2)

        self.tab_widget.addTab(tab, "View / Delete")

    def refresh_schemes_list(self) -> None:
        self.schemes_list.clear()
        self.details_text.clear()
        try:
            schemes = self.weight_manager.list_schemes(self.entity_type)
            for s in schemes:
                item = QListWidgetItem(s)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Unchecked)
                self.schemes_list.addItem(item)
        except Exception as e:
            pass

    def show_scheme_details(self) -> None:
        current_item = self.schemes_list.currentItem()
        if not current_item:
            self.details_text.clear()
            return
        scheme_name = current_item.text()
        try:
            norm_weights = self.weight_manager.load_scheme(self.entity_type, scheme_name)
            html_lines = [f"<p><b>Scheme Name:</b> {scheme_name}</p><hr/>"]
            html_lines.append("<table width='100%' cellpadding='3'>")
            html_lines.append("<tr><th>Criterion</th><th align='right'>Ratio</th></tr>")
            for name in self.criteria_names:
                norm_w = norm_weights.get(name, 0.0)
                html_lines.append(f"<tr><td>{name}</td><td align='right'>{norm_w * 100:.1f}%</td></tr>")
            html_lines.append("</table>")
            self.details_text.setHtml("".join(html_lines))
        except Exception as e:
            self.details_text.setPlainText(str(e))

    def delete_selected_scheme(self) -> None:
        checked = [self.schemes_list.item(i).text() for i in range(self.schemes_list.count()) if self.schemes_list.item(i).checkState() == Qt.CheckState.Checked]
        if not checked:
            curr = self.schemes_list.currentItem()
            if curr: checked.append(curr.text())
        if not checked: return

        ans = QMessageBox.question(self, "Confirm Delete", f"Delete {len(checked)} schemes?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if ans == QMessageBox.StandardButton.Yes:
            for s in checked:
                try: self.weight_manager.delete_scheme(self.entity_type, s)
                except: pass
            self.refresh_schemes_list()

    # -------- Expert Averages Tab --------
    def _setup_experts_tab(self) -> None:
        tab = QWidget()
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(14, 14, 14, 14)
        tab_layout.setSpacing(10)

        note = QLabel(
            "Average of the experts' AHP weights per criterion, the same values as the AHP_Weights_Avg sheet "
            "of the generated dataset for this seed. Shown for reference: it doesn't change any saved scheme."
        )
        note.setWordWrap(True)
        tab_layout.addWidget(note)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Seed:"))
        self.experts_seed_input = QSpinBox()
        self.experts_seed_input.setRange(0, 2_147_483_647)
        self.experts_seed_input.setValue(42)
        self.experts_seed_input.setKeyboardTracking(False)
        self.experts_seed_input.valueChanged.connect(lambda _value: self._load_expert_scenarios())
        controls.addWidget(self.experts_seed_input)
        controls.addWidget(QLabel("Year:"))
        self.experts_year_input = QComboBox()
        self.experts_year_input.addItems([str(year) for year in YEARS])
        self.experts_year_input.currentIndexChanged.connect(lambda _index: self._show_expert_scenario())
        controls.addWidget(self.experts_year_input)
        controls.addWidget(QLabel("Industry:"))
        self.experts_industry_input = QComboBox()
        self.experts_industry_input.addItems(EXPERT_INDUSTRIES)
        self.experts_industry_input.currentIndexChanged.connect(lambda _index: self._show_expert_scenario())
        controls.addWidget(self.experts_industry_input)
        controls.addStretch()
        tab_layout.addLayout(controls)

        self.experts_table = QTableWidget()
        self.experts_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.experts_table.verticalHeader().setVisible(False)
        tab_layout.addWidget(self.experts_table)

        self._expert_scenarios: dict[tuple[int, str], dict] = {}
        self.experts_tab_index = self.tab_widget.addTab(tab, "Expert Averages")
        self.tab_widget.currentChanged.connect(self._on_tab_changed)

    def _on_tab_changed(self, index: int) -> None:
        # Generated on first open, so the dialog itself opens without waiting for it
        if index == self.experts_tab_index and not self._expert_scenarios:
            self._load_expert_scenarios()

    def _load_expert_scenarios(self) -> None:
        scenarios = expert_weight_scenarios(self.experts_seed_input.value(), self.entity_type)
        self._expert_scenarios = {(s["year"], s["industry"]): s for s in scenarios}
        self._show_expert_scenario()

    def _show_expert_scenario(self) -> None:
        key = (int(self.experts_year_input.currentText()), self.experts_industry_input.currentText())
        scenario = self._expert_scenarios.get(key)
        if scenario is None:
            return

        experts = [expert["expert_id"] for expert in scenario["experts"]]
        rows = scenario["rows"]
        labels = ["Criterion", *[f"{e['expert_id']}\n{e['role']}" for e in scenario["experts"]], "Average", "Experts"]
        table = self.experts_table
        table.setColumnCount(len(labels))
        table.setHorizontalHeaderLabels(labels)
        table.setRowCount(len(rows) + 1)

        def set_cell(row: int, column: int, text: str) -> None:
            item = QTableWidgetItem(text)
            if column > 0:
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row, column, item)

        for r, row in enumerate(rows):
            set_cell(r, 0, row["criterion"])
            for c, expert in enumerate(experts, start=1):
                set_cell(r, c, f"{row['expert_weights'][expert]:.4f}")
            set_cell(r, len(experts) + 1, f"{row['avg_ahp_weight']:.5f}")
            set_cell(r, len(experts) + 2, str(row["expert_count"]))

        set_cell(len(rows), 0, "Total")
        for c, expert in enumerate(experts, start=1):
            set_cell(len(rows), c, f"{sum(row['expert_weights'][expert] for row in rows):.4f}")
        set_cell(len(rows), len(experts) + 1, f"{sum(row['avg_ahp_weight'] for row in rows):.5f}")
        set_cell(len(rows), len(experts) + 2, "")

        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
