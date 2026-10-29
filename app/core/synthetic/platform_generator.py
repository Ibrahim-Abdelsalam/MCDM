"""
Platform Dataset Generator.

Orchestrates full synthetic generation of the 16-sheet MCDM platform workbook
(layout of syn_data_corrected_1.xlsx).
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd

from .company_factory import CompanyFactory
from .rating_engine import RatingEngine
from .ahp_generator import AHPGenerator
from .matching_engine import MatchingEngine
from .business_vars_engine import BusinessVarsEngine
from . import audit
from . import config


class PlatformDatasetGenerator:
    """End-to-end generator for the 16-sheet platform workbook."""

    def __init__(self, seed: int = config.DEFAULT_SEED) -> None:
        self.seed = seed
        self.cf = CompanyFactory(seed=seed)
        self.re = RatingEngine(seed=seed)
        self.ahp = AHPGenerator(seed=seed)
        self.me = MatchingEngine(seed=seed)
        self.bve = BusinessVarsEngine(seed=seed)

    def generate_all(
        self,
        n_suppliers: int = 100,
        n_buyers: int = 25,
        start_year: int = config.DEFAULT_YEAR_START,
        end_year: int = config.DEFAULT_YEAR_END,
    ) -> dict[str, pd.DataFrame]:
        """
        Executes generation for all 16 sheets and returns them as a dictionary of DataFrames.
        """
        eval_years = list(range(start_year, end_year + 1))

        # 1. Entities
        suppliers_full = self.cf.generate("supplier", n_suppliers, start_year=start_year, end_year=end_year)
        buyers_full = self.cf.generate("buyer", n_buyers, start_year=start_year, end_year=end_year)

        # 2. Ratings & Events
        sup_ratings_raw, sup_events = self.re.generate(
            suppliers_full, "supplier", start_year=start_year, end_year=end_year
        )
        buy_ratings_raw, buy_events = self.re.generate(
            buyers_full, "buyer", start_year=start_year, end_year=end_year
        )
        self.re.yoy_capped = 0
        sup_yearly = self.re.aggregate_yearly(sup_ratings_raw, "supplier")
        buy_yearly = self.re.aggregate_yearly(buy_ratings_raw, "buyer")
        events_log = pd.concat([sup_events, buy_events], ignore_index=True)

        # 3. Expert panel: direct weights, AHP matrices and weights
        ahp_pack = self.ahp.generate_panel(years=eval_years)

        # 4. Relationships (Bipartite capacity-constrained matching)
        final_year = pd.concat([sup_yearly, buy_yearly], ignore_index=True)
        final_year = final_year[final_year["year"] == end_year]
        disqualified = set(final_year.loc[~final_year["is_qualified"].astype(bool), "entity_id"])
        relationships_df = self.me.generate_relationships(
            buyers_full, suppliers_full, start_year=start_year, end_year=end_year,
            disqualified_ids=disqualified,
        )

        # 5. Business Variables (Operational metrics)
        sup_bus_vars = self.bve.generate_supplier_vars(suppliers_full, sup_yearly)
        buy_bus_vars = self.bve.generate_buyer_vars(buyers_full, buy_yearly)

        sheets = {
            "Metadata": pd.DataFrame(),
            "Suppliers": self.cf.to_public(suppliers_full, "supplier"),
            "Buyers": self.cf.to_public(buyers_full, "buyer"),
            "Supplier_Ratings": sup_yearly,
            "Buyer_Ratings": buy_yearly,
            "Events_Log": events_log,
            "Direct_Weights": ahp_pack["Direct_Weights"],
            "AHP_Pairwise": ahp_pack["AHP_Pairwise"],
            "AHP_Weights": ahp_pack["AHP_Weights"],
            "Relationships": relationships_df,
            "Supplier_Business_Vars": sup_bus_vars,
            "Buyer_Business_Vars": buy_bus_vars,
            "Experts": ahp_pack["Experts"],
            "Weights_Comparison": ahp_pack["Weights_Comparison"],
            "Validation": pd.DataFrame(),
            "Change_Log": pd.DataFrame(),
        }

        # 6. Documentation sheets, computed from the generated data
        stats = {**self.me.stats, "yoy_capped": self.re.yoy_capped}
        sheets["Validation"] = audit.build_validation(sheets, start_year, end_year)
        sheets["Change_Log"] = audit.build_change_log(sheets, stats, start_year, end_year)
        sheets["Metadata"] = audit.build_metadata(sheets)
        return sheets

    def export_to_excel(
        self,
        sheets_dict: dict[str, pd.DataFrame],
        output_path: str | Path,
    ) -> None:
        """Export all generated sheets into a single multi-tab Excel workbook."""
        out_path = Path(output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
            for sheet_name, df in sheets_dict.items():
                df.to_excel(writer, sheet_name=sheet_name, index=False)

    def export_to_csv_dir(
        self,
        sheets_dict: dict[str, pd.DataFrame],
        output_dir: str | Path,
    ) -> None:
        """Export all generated tables into individual CSV files."""
        out_dir = Path(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        for name, df in sheets_dict.items():
            df.to_csv(out_dir / f"{name}.csv", index=False)
