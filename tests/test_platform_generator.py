"""Tests for the 16-sheet synthetic platform dataset generator."""

from __future__ import annotations

import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from app.core.synthetic import PlatformDatasetGenerator
from app.core.synthetic import config
from app.core.ahp import AHPSolver

EXPECTED_COLUMNS = {
    "Metadata": ["Table", "Description", "Rows"],
    "Suppliers": [
        "entity_id", "company_name", "entity_type", "industry", "country", "region", "company_size",
        "annual_revenue_band", "employee_count", "years_in_operation", "strategic_segment", "risk_segment",
        "creation_year", "active_status", "operational_capability", "business_maturity", "compliance_posture",
        "commercial_competitiveness", "deactivation_year",
    ],
    "Buyers": [
        "entity_id", "company_name", "entity_type", "industry", "country", "region", "company_size",
        "annual_revenue_band", "employee_count", "years_in_operation", "strategic_segment", "risk_segment",
        "creation_year", "active_status", "financial_health", "operational_maturity", "strategic_positioning",
        "compliance_culture", "deactivation_year",
    ],
    "Supplier_Ratings": [
        "entity_id", "year", "criterion", "rating_scale", "scenario_id", "raw_value", "normalized_rating",
        "gate_status", "data_source", "is_qualified",
    ],
    "Events_Log": [
        "entity_id", "year", "event_type", "impact_magnitude", "affected_criterion", "raw_value_shift",
        "impact_magnitude_original",
    ],
    "Direct_Weights": [
        "expert_id", "industry", "organization_type", "role", "entity_type", "scenario_id", "year", "criterion",
        "direct_weight", "interpretation", "normalized_weight",
    ],
    "AHP_Pairwise": [
        "expert_id", "industry", "role", "entity_type", "scenario_id", "year", "criterion_i", "criterion_j",
        "comparison_value",
    ],
    "AHP_Weights": [
        "expert_id", "industry", "role", "entity_type", "scenario_id", "year", "criterion", "ahp_weight",
        "lambda_max", "CI", "RI", "CR", "consistency_status", "original_cr", "final_cr", "repaired",
        "repair_iterations", "target_band", "final_band",
    ],
    "Relationships": [
        "relationship_id", "buyer_id", "supplier_id", "start_date", "end_date", "relationship_quality",
        "relationship_status", "contract_type", "annual_contract_value", "order_frequency", "agreed_lead_time",
        "actual_lead_time", "delivery_performance", "quality_performance", "payment_terms",
        "actual_payment_days", "dispute_count", "order_change_frequency", "collaboration_score",
        "relationship_risk", "relationship_satisfaction",
    ],
    "Supplier_Business_Vars": [
        "entity_id", "year", "defect_rate", "first_pass_yield", "on_time_delivery_rate",
        "average_lead_time_days", "lead_time_variability_days", "production_capacity_units", "MOQ_units",
        "capacity_utilization", "unit_cost_index", "cost_variability", "financial_risk_score",
        "years_experience", "flexibility_score", "ERP_integration_level", "technical_capability_cpk",
        "ESG_compliance", "HSE_compliance", "quality_certification_status",
    ],
    "Buyer_Business_Vars": [
        "entity_id", "year", "annual_order_volume_usd", "order_frequency_per_year", "forecast_accuracy",
        "forecast_error", "average_payment_days", "payment_delay_days", "credit_limit_usd", "overdue_ratio",
        "revenue_usd_m", "revenue_growth", "financial_risk_score", "communication_response_time_hours",
        "ERP_integration_level", "compliance_status", "reputation_score",
    ],
    "Experts": [
        "expert_id", "industry", "organization_type", "role", "entity_type", "years_of_experience",
        "judgment_noise",
    ],
    "Weights_Comparison": [
        "expert_id", "industry", "role", "entity_type", "scenario_id", "year", "spearman_rank_corr",
        "mean_abs_weight_diff", "max_abs_weight_diff", "top3_overlap", "direct_vs_ahp_agreement",
    ],
    "Validation": ["check", "result", "detail"],
    "Change_Log": ["audit_item", "sheet", "problem", "fix_applied", "rows_affected"],
}
EXPECTED_COLUMNS["Buyer_Ratings"] = EXPECTED_COLUMNS["Supplier_Ratings"]


@pytest.fixture(scope="module")
def generated_platform_data():
    """Generates a small test dataset across 3 years."""
    gen = PlatformDatasetGenerator(seed=42)
    return gen.generate_all(n_suppliers=30, n_buyers=10, start_year=2021, end_year=2023)


def test_platform_16_sheets_present(generated_platform_data):
    """Ensure all 16 sheets are present in canonical order."""
    assert list(generated_platform_data.keys()) == config.PLATFORM_SHEETS
    assert len(config.PLATFORM_SHEETS) == 16
    for removed in ("Notes", "Removed_Columns", "Criteria", "Qualification", "AHP_Consistency",
                    "AHP_Pairwise_Fuzzy", "Fuzzy_Rules"):
        assert removed not in generated_platform_data


def test_sheet_columns_match_preview(generated_platform_data):
    for name, cols in EXPECTED_COLUMNS.items():
        assert list(generated_platform_data[name].columns) == cols, name


def test_entities(generated_platform_data):
    sup_df = generated_platform_data["Suppliers"]
    buy_df = generated_platform_data["Buyers"]
    assert len(sup_df) == 30 and len(buy_df) == 10
    assert (sup_df["years_in_operation"] == 2021 - sup_df["creation_year"]).all()
    assert (buy_df["active_status"] == "Active").all()
    assert buy_df["deactivation_year"].isna().all()
    assert (sup_df["deactivation_year"].notna() == (sup_df["active_status"] == "Inactive")).all()


def test_ratings_rules(generated_platform_data):
    gated = {g["linked_criterion"] for g in config.SUPPLIER_GATES + config.BUYER_GATES}
    for name in ("Supplier_Ratings", "Buyer_Ratings"):
        df = generated_platform_data[name]
        assert (df.groupby(["entity_id", "year"]).size() == 9).all()
        assert (df["rating_scale"] == "1-10").all()
        g = df["criterion"].isin(gated)
        assert df.loc[~g, "gate_status"].isna().all()
        assert (df.loc[g, "gate_status"] == np.where(df.loc[g, "raw_value"] < 4.0, "fail", "pass")).all()
        assert (df.groupby(["entity_id", "year"])["is_qualified"].nunique() == 1).all()
        cost = df["criterion"] == "Cost / Price Competitiveness"
        exp = np.where(cost, (10 - df["raw_value"]) / 9, (df["raw_value"] - 1) / 9).round(4)
        np.testing.assert_allclose(df["normalized_rating"], exp, atol=1e-12)


def test_events_rules(generated_platform_data):
    ev = generated_platform_data["Events_Log"]
    assert (ev.loc[ev["event_type"].isin(config.HARM_EVENTS), "impact_magnitude"] <= 0).all()
    assert (ev.loc[ev["event_type"].isin(config.BENE_EVENTS), "impact_magnitude"] >= 0).all()
    assert (ev["impact_magnitude_original"] == ev["impact_magnitude"]).all()
    for r in ev.itertuples():
        mapping = config.SUPPLIER_EVENT_CRITERIA if r.entity_id.startswith("SUP") else config.BUYER_EVENT_CRITERIA
        assert r.affected_criterion in mapping[r.event_type]
        sign = -1 if r.affected_criterion == "Cost / Price Competitiveness" else 1
        assert r.raw_value_shift == pytest.approx(sign * r.impact_magnitude)


def test_ahp_pairwise_full_matrix(generated_platform_data):
    """Full 9x9 matrices: 81 rows per expert-year, diagonal 1, reciprocal, Saaty 1-9."""
    pw = generated_platform_data["AHP_Pairwise"]
    assert len(pw) == 70 * 3 * 81
    assert (pw.groupby(["expert_id", "year"]).size() == 81).all()
    assert (pw.loc[pw["criterion_i"] == pw["criterion_j"], "comparison_value"] == 1.0).all()
    merged = pw.merge(pw, left_on=["expert_id", "year", "criterion_i", "criterion_j"],
                      right_on=["expert_id", "year", "criterion_j", "criterion_i"])
    np.testing.assert_allclose(merged["comparison_value_x"] * merged["comparison_value_y"], 1.0, atol=5e-4)
    saaty = {float(k) for k in range(1, 10)} | {round(1 / k, 4) for k in range(2, 10)}
    assert set(pw["comparison_value"].astype(float)) <= saaty


def test_ahp_consistency_bounds(generated_platform_data):
    """Ensure all generated AHP matrices satisfy the consistency threshold CR <= 0.10."""
    per_m = generated_platform_data["AHP_Weights"].groupby(["expert_id", "year"]).first()
    assert len(per_m) == 70 * 3
    assert (per_m["CR"] <= 0.10).all()
    assert (per_m["CR"] >= 0.0).all()
    assert (per_m["consistency_status"] == "consistent").all()
    assert (per_m["repaired"] == (per_m["original_cr"] > 0.10)).all()
    assert (per_m["final_cr"] == per_m["CR"]).all()


def test_ahp_solver_with_full_matrix(generated_platform_data):
    """Ensure AHPSolver solves a stored 81-row crisp matrix."""
    pw = generated_platform_data["AHP_Pairwise"]
    sub_df = pw[(pw["expert_id"] == "EXP-00001") & (pw["year"] == 2021)]
    assert len(sub_df) == 81

    derived = AHPSolver().derive_weights(sub_df)

    assert len(derived) == 9
    assert abs(sum(derived.values()) - 1.0) < 1e-4
    for w in derived.values():
        assert 0.0 < w < 1.0


def test_weights_comparison(generated_platform_data):
    wc = generated_platform_data["Weights_Comparison"]
    assert len(wc) == 70 * 3
    assert wc["spearman_rank_corr"].between(-1, 1).all()
    assert wc["top3_overlap"].between(0, 3).all()
    exp = np.where(wc["spearman_rank_corr"] >= 0.80, "high",
                   np.where(wc["spearman_rank_corr"] >= 0.60, "moderate", "low"))
    assert (wc["direct_vs_ahp_agreement"] == exp).all()


def test_relationships_rules(generated_platform_data):
    rel = generated_platform_data["Relationships"]
    term = rel["relationship_status"] == "Terminated"
    assert (term == rel["end_date"].notna()).all()
    dur = (pd.to_datetime(rel["end_date"]) - pd.to_datetime(rel["start_date"])).dt.days
    assert (dur[term] >= 120).all()
    assert (pd.to_datetime(rel.loc[term, "end_date"]) <= pd.Timestamp(2023, 12, 31)).all()
    assert not rel.duplicated(["buyer_id", "supplier_id"]).any()
    assert (rel.loc[rel["relationship_quality"] == "Excellent", "dispute_count"] <= 2).all()


def test_metadata_row_counts(generated_platform_data):
    meta = generated_platform_data["Metadata"].set_index("Table")["Rows"]
    assert list(meta.index) == config.PLATFORM_SHEETS
    for name, df in generated_platform_data.items():
        if name != "Metadata":
            assert meta[name] == len(df), name


def test_same_seed_same_output():
    a = PlatformDatasetGenerator(seed=7).generate_all(12, 5, 2021, 2022)
    b = PlatformDatasetGenerator(seed=7).generate_all(12, 5, 2021, 2022)
    for name in a:
        pd.testing.assert_frame_equal(a[name], b[name])
