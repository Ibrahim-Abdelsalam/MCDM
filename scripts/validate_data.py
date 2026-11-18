#!/usr/bin/env python3
"""Independently check a generated MCDM workbook against the data rules.

Nothing from the generator or the solvers is imported: the workbook is only the thing being tested,
and every derived value is recomputed here from its inputs with the rules written out below.

    python scripts/validate_data.py --workbook datasets/syn_data_seed42.xlsx
    python scripts/validate_data.py --seeds 1 42 123

The second form runs scripts/generate_data.py as a separate process for each seed, checks each file,
runs one seed twice to compare the two files byte by byte, and prints a pass/fail table.
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook

EXPECTED_COUNTS = {'supplier': {'industry': {'Automotive': 14,
                           'Consumer Goods': 15,
                           'FMCG': 14,
                           'Food & Beverage': 16,
                           'Industrial Manufacturing': 14,
                           'Packaging': 13,
                           'Pharmaceutical': 14},
              'country': {'Brazil': 1,
                          'Canada': 11,
                          'Chile': 1,
                          'China': 2,
                          'Egypt': 2,
                          'France': 1,
                          'Germany': 6,
                          'India': 2,
                          'Italy': 1,
                          'Japan': 5,
                          'Jordan': 2,
                          'Kenya': 1,
                          'Mexico': 8,
                          'Netherlands': 1,
                          'Nigeria': 2,
                          'Poland': 2,
                          'Saudi Arabia': 1,
                          'Singapore': 3,
                          'South Africa': 1,
                          'South Korea': 4,
                          'Spain': 3,
                          'Sweden': 3,
                          'Switzerland': 4,
                          'Taiwan': 9,
                          'Thailand': 3,
                          'Turkey': 2,
                          'UAE': 4,
                          'UK': 1,
                          'USA': 9,
                          'Vietnam': 5},
              'company_size': {'Enterprise': 15, 'Large': 33, 'Medium': 31, 'Small': 21},
              'strategic_segment': {'Bottleneck': 19, 'Leverage': 17, 'Routine': 27, 'Strategic': 37},
              'risk_segment': {'Critical': 18, 'High': 26, 'Low': 22, 'Medium': 34}},
 'buyer': {'industry': {'Automotive': 4,
                        'Consumer Goods': 2,
                        'FMCG': 4,
                        'Food & Beverage': 4,
                        'Industrial Manufacturing': 3,
                        'Packaging': 3,
                        'Pharmaceutical': 5},
           'country': {'Brazil': 1,
                       'Canada': 2,
                       'Chile': 2,
                       'France': 1,
                       'India': 1,
                       'Jordan': 2,
                       'Mexico': 1,
                       'Netherlands': 1,
                       'Nigeria': 1,
                       'Poland': 1,
                       'Singapore': 1,
                       'Switzerland': 2,
                       'Thailand': 1,
                       'Turkey': 1,
                       'UK': 3,
                       'USA': 2,
                       'Vietnam': 2},
           'company_size': {'Enterprise': 4, 'Large': 7, 'Medium': 5, 'Small': 9},
           'strategic_segment': {'Bottleneck': 7, 'Leverage': 7, 'Routine': 8, 'Strategic': 3},
           'risk_segment': {'Critical': 6, 'High': 3, 'Low': 7, 'Medium': 9}}}

EXPECTED_EVENT_COUNTS = {'buyer': {'capacity_expansion': 7,
           'financial_downturn': 3,
           'management_change': 3,
           'market_expansion': 7,
           'merger_acquisition': 8,
           'new_certification': 3,
           'quality_incident': 7,
           'regulatory_penalty': 8,
           'supply_disruption': 8,
           'technology_upgrade': 6},
 'supplier': {'capacity_expansion': 20,
              'financial_downturn': 19,
              'management_change': 18,
              'market_expansion': 20,
              'merger_acquisition': 19,
              'new_certification': 19,
              'quality_incident': 22,
              'regulatory_penalty': 18,
              'supply_disruption': 22,
              'technology_upgrade': 19}}

EVENT_CRITERIA = {'buyer': {'capacity_expansion': ['Demand Stability & Predictability', 'Long-Term Strategic Value', 'Order Volume & Growth Potential'],
           'financial_downturn': ['Order Volume & Growth Potential', 'Payment Performance'],
           'management_change': ['Long-Term Strategic Value', 'Responsiveness & Collaboration'],
           'market_expansion': ['Long-Term Strategic Value', 'Market Reputation & Brand Impact', 'Order Volume & Growth Potential'],
           'merger_acquisition': ['Financial Stability & Creditworthiness', 'Long-Term Strategic Value', 'Market Reputation & Brand Impact',
                                  'Technical Sophistication (Systems)'],
           'new_certification': ['Compliance & Regulatory Standards', 'Technical Sophistication (Systems)'],
           'quality_incident': ['Compliance & Regulatory Standards', 'Market Reputation & Brand Impact'],
           'regulatory_penalty': ['Financial Stability & Creditworthiness', 'Market Reputation & Brand Impact'],
           'supply_disruption': ['Demand Stability & Predictability', 'Order Volume & Growth Potential', 'Responsiveness & Collaboration'],
           'technology_upgrade': ['Responsiveness & Collaboration', 'Technical Sophistication (Systems)']},
 'supplier': {'capacity_expansion': ['Cost / Price Competitiveness', 'Delivery Performance', 'Flexibility'],
              'financial_downturn': ['Cost / Price Competitiveness', 'Financial Stability', 'Flexibility'],
              'management_change': ['Compliance and Sustainability', 'Flexibility', 'Systems Integration'],
              'market_expansion': ['Cost / Price Competitiveness', 'Experience and Track Record', 'Financial Stability', 'Flexibility'],
              'merger_acquisition': ['Cost / Price Competitiveness', 'Experience and Track Record', 'Financial Stability', 'Systems Integration'],
              'new_certification': ['Compliance and Sustainability', 'Quality Performance'],
              'quality_incident': ['Compliance and Sustainability', 'Quality Performance', 'Technical Capability / Process Capability'],
              'regulatory_penalty': ['Compliance and Sustainability', 'Financial Stability'],
              'supply_disruption': ['Cost / Price Competitiveness', 'Delivery Performance', 'Flexibility'],
              'technology_upgrade': ['Quality Performance', 'Systems Integration', 'Technical Capability / Process Capability']}}

RELATIONSHIP_COUNTS = {'relationship_quality': {'Acceptable': 117, 'Excellent': 32, 'Failed': 37, 'Terminated': 42, 'Weak': 117},
 'contract_type': {'Annual': 80, 'Framework': 84, 'Multi-Year': 97, 'Spot': 84},
 'order_frequency': {'Bi-Weekly': 84, 'Monthly': 83, 'Quarterly': 88, 'Weekly': 90},
 'payment_terms': {'Net 15': 66, 'Net 30': 72, 'Net 45': 61, 'Net 60': 71, 'Net 90': 75},
 'start_year': {'2018': 121, '2019': 52, '2020': 39, '2021': 60, '2022': 45, '2023': 28}}

CRITERIA = [['supplier', 'Compliance and Sustainability', 'benefit (higher raw is better)', 'yes (fail if raw < 4.0)'],
 ['supplier', 'Cost / Price Competitiveness', 'cost (lower raw is better)', 'no'],
 ['supplier', 'Delivery Performance', 'benefit (higher raw is better)', 'no'],
 ['supplier', 'Experience and Track Record', 'benefit (higher raw is better)', 'no'],
 ['supplier', 'Financial Stability', 'benefit (higher raw is better)', 'no'],
 ['supplier', 'Flexibility', 'benefit (higher raw is better)', 'yes (fail if raw < 4.0)'],
 ['supplier', 'Quality Performance', 'benefit (higher raw is better)', 'yes (fail if raw < 4.0)'],
 ['supplier', 'Systems Integration', 'benefit (higher raw is better)', 'no'],
 ['supplier', 'Technical Capability / Process Capability', 'benefit (higher raw is better)', 'no'],
 ['buyer', 'Compliance & Regulatory Standards', 'benefit (higher raw is better)', 'yes (fail if raw < 4.0)'],
 ['buyer', 'Demand Stability & Predictability', 'benefit (higher raw is better)', 'no'],
 ['buyer', 'Financial Stability & Creditworthiness', 'benefit (higher raw is better)', 'yes (fail if raw < 4.0)'],
 ['buyer', 'Long-Term Strategic Value', 'benefit (higher raw is better)', 'no'],
 ['buyer', 'Market Reputation & Brand Impact', 'benefit (higher raw is better)', 'no'],
 ['buyer', 'Order Volume & Growth Potential', 'benefit (higher raw is better)', 'no'],
 ['buyer', 'Payment Performance', 'benefit (higher raw is better)', 'no'],
 ['buyer', 'Responsiveness & Collaboration', 'benefit (higher raw is better)', 'no'],
 ['buyer', 'Technical Sophistication (Systems)', 'benefit (higher raw is better)', 'no']]

EXPERT_INDUSTRIES = ['FMCG', 'Automotive', 'Industrial Manufacturing', 'Pharmaceutical', 'Food & Beverage', 'Consumer Goods', 'Packaging']

EXPERT_ROLES = {'supplier': ['Procurement', 'Quality', 'Supply Chain', 'Operations', 'Finance'],
 'buyer': ['Sales', 'Customer Management', 'Finance', 'Commercial', 'Account Management']}

YEARS = [2018, 2019, 2020, 2021, 2022, 2023]
SHEET_COLUMNS = {
    "Criteria": ["entity_type", "criterion", "direction", "qualification_gate"],
    "Suppliers": ["entity_id", "industry", "country", "company_size", "strategic_segment", "risk_segment", "creation_year", "active_status", "deactivation_year"],
    "Buyers": ["entity_id", "industry", "country", "company_size", "strategic_segment", "risk_segment", "creation_year", "active_status", "deactivation_year"],
    "Supplier_Ratings": ["entity_id", "year", "criterion", "scenario_id", "raw_value", "gate_status"],
    "Buyer_Ratings": ["entity_id", "year", "criterion", "scenario_id", "raw_value", "gate_status"],
    "Qualification": ["entity_id", "year", "is_qualified"],
    "Events_Log": ["entity_id", "year", "event_type", "impact_magnitude", "affected_criterion"],
    "Experts": ["expert_id", "industry", "organization_type", "role", "entity_type", "years_of_experience"],
    "AHP_Pairwise": ["expert_id", "scenario_id", "year", "criterion_i", "criterion_j", "comparison_value", "linguistic_value"],
    "AHP_Pairwise_Fuzzy": ["expert_id", "scenario_id", "year", "criterion_i", "criterion_j", "l", "m", "u"],
    "AHP_Weights": ["expert_id", "scenario_id", "year", "criterion", "ahp_weight"],
    "AHP_Weights_Avg": ["scenario_id", "year", "entity_type", "criterion", "avg_ahp_weight", "expert_count"],
    "AHP_Consistency": ["expert_id", "scenario_id", "year", "lambda_max", "CI", "RI", "CR"],
    "Supplier_Business_Vars": ["entity_id", "year", "defect_rate", "on_time_delivery_rate", "average_lead_time_days", "lead_time_variability_days", "production_capacity_units", "MOQ_units", "capacity_utilization", "unit_cost_index", "cost_variability", "financial_risk_score", "flexibility_score", "ERP_integration_level", "technical_capability_cpk", "ESG_compliance", "HSE_compliance", "quality_certification_status"],
    "Buyer_Business_Vars": ["entity_id", "year", "annual_order_volume_usd", "order_frequency_per_year", "forecast_accuracy", "average_payment_days", "payment_delay_days", "credit_limit_usd", "overdue_ratio", "revenue_usd_m", "revenue_growth", "financial_risk_score", "communication_response_time_hours", "ERP_integration_level", "compliance_status", "reputation_score"],
    "Relationships": ["relationship_id", "buyer_id", "supplier_id", "start_date", "end_date", "relationship_quality", "relationship_status", "contract_type", "annual_contract_value", "order_frequency", "agreed_lead_time", "actual_lead_time", "delivery_performance", "quality_performance", "payment_terms", "actual_payment_days", "dispute_count", "order_change_frequency", "collaboration_score", "relationship_risk", "relationship_satisfaction"],
    "Config": ["parameter", "value", "description"],
    "DEMATEL_Direct": ["expert_id", "scenario_id", "year", "criterion_i", "criterion_j", "influence_value", "linguistic"],
    "Fuzzy_TOPSIS_Scale": ["linguistic_rating", "l", "m", "u"],
    "Fuzzy_TOPSIS_Ratings": ["expert_id", "scenario_id", "year", "entity_id", "criterion", "linguistic_rating", "l", "m", "u"],
}
# Row counts that do not depend on the number of companies
FIXED_ROW_COUNTS = {
    "Criteria": 18, "Experts": 70, "AHP_Pairwise": 15120, "AHP_Pairwise_Fuzzy": 15120, "AHP_Weights": 3780, "AHP_Weights_Avg": 756, "AHP_Consistency": 420,
    "DEMATEL_Direct": 34020, "Fuzzy_TOPSIS_Scale": 5,
}
# The expected counts above are for the standard workbook. Any other number of companies keeps their proportions.
STANDARD_SUPPLIERS, STANDARD_BUYERS = 100, 25
RELATIONSHIPS_PER_BUYER = {"Small": (3, 8), "Medium": (5, 12), "Large": (10, 22), "Enterprise": (27, 41)}
DEACTIVATION_YEARS = (2020, 2021, 2022)
RI = {1: 0.0, 2: 0.0, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45, 10: 1.49}
SAATY = {1: "Equal", 2: "Intermediate (2)", 3: "Moderate", 4: "Intermediate (4)", 5: "Strong", 6: "Intermediate (6)", 7: "Very strong", 8: "Intermediate (8)", 9: "Extreme"}
SCALE = {"Very Low": (1, 1, 3), "Low": (1, 3, 5), "Average": (3, 5, 7), "High": (5, 7, 9), "Very High": (7, 9, 9)}
BANDS = ["Very Low", "Low", "Average", "High", "Very High"]
INFLUENCE = {0: "No influence", 1: "Low", 2: "Medium", 3: "High", 4: "Very high"}
HARM = {"financial_downturn", "quality_incident", "regulatory_penalty", "supply_disruption"}
BENEFIT = {"capacity_expansion", "market_expansion", "new_certification", "technology_upgrade"}
EITHER = {"management_change", "merger_acquisition"}
STATUS = {"Excellent": "Active", "Acceptable": "Active", "Weak": "Under Review", "Failed": "Terminated", "Terminated": "Terminated"}
CONTRACT_BASE = {"Small": 50000, "Medium": 250000, "Large": 1000000, "Enterprise": 5000000}
GATE = 4.0
TOLERANCE = 1e-4


class Report:
    def __init__(self) -> None:
        self.rows: list[tuple[str, bool, str]] = []

    def check(self, name: str, passed, detail: str = "") -> None:
        self.rows.append((name, bool(passed), detail))


def full_matrix(group: pd.DataFrame) -> tuple[list[str], np.ndarray]:
    """Rebuild the reciprocal matrix from the stored upper triangle."""
    order = list(dict.fromkeys(list(group.criterion_i) + list(group.criterion_j)))
    index = {c: i for i, c in enumerate(order)}
    matrix = np.ones((len(order), len(order)))
    for r in group.itertuples(index=False):
        matrix[index[r.criterion_i], index[r.criterion_j]] = r.comparison_value
        matrix[index[r.criterion_j], index[r.criterion_i]] = 1.0 / r.comparison_value
    return order, matrix


def principal(matrix: np.ndarray) -> tuple[np.ndarray, float]:
    values, vectors = np.linalg.eig(matrix)
    i = int(np.argmax(values.real))
    weights = np.abs(vectors[:, i].real)
    return weights / weights.sum(), float(values[i].real)


def expected_tfn(value: float, delta: float) -> tuple[float, float, float]:
    k = int(round(value if value >= 1 else 1 / value))
    low, up = (k, k) if k in (1, 9) else (max(1, k - delta), min(9, k + delta))
    return (low, k, up) if value >= 1 else (1 / up, 1 / k, 1 / low)


def band_of(raw: float) -> str:
    axis = 1 + (raw - 1) * 8 / 9
    return BANDS[int(np.clip(np.rint((axis - 1) / 2), 0, 4))]


def scaled(counts: dict[str, int], total: int) -> dict[str, int]:
    """Counts in the same proportions that sum to total: each is rounded down and the largest remainders get the units left. Zeros are left out."""
    base = sum(counts.values())
    out = {k: v * total // base for k, v in counts.items()}
    for k in sorted(counts, key=lambda k: -(counts[k] * total % base))[: total - sum(out.values())]:
        out[k] += 1
    return {k: v for k, v in out.items() if v}


def value_counts(column: pd.Series) -> dict[str, int]:
    return {str(k): int(v) for k, v in column.value_counts().items()}


def expected_row_counts(su: pd.DataFrame, bu: pd.DataFrame) -> dict[str, int]:
    """Row counts of every sheet except Fuzzy_TOPSIS_Ratings, worked out from the Suppliers and Buyers sheets."""
    supplier_years = int((su.deactivation_year.fillna(2023) - 2017).sum())
    buyer_years = len(bu) * len(YEARS)
    events = sum(round(sum(EXPECTED_EVENT_COUNTS[k].values()) * n / standard) for k, n, standard in (("supplier", len(su), STANDARD_SUPPLIERS), ("buyer", len(bu), STANDARD_BUYERS)))
    # A buyer has between the two numbers for its size, and never more relationships than there are suppliers
    bounds = [[min(v, len(su)) for v in RELATIONSHIPS_PER_BUYER[s]] for s in bu.company_size]
    relationships = round(sum(RELATIONSHIP_COUNTS["relationship_quality"].values()) * len(bu) / STANDARD_BUYERS)
    relationships = int(np.clip(relationships, sum(b[0] for b in bounds), sum(b[1] for b in bounds)))
    standard_size = (len(su), len(bu)) == (STANDARD_SUPPLIERS, STANDARD_BUYERS)
    return {
        **FIXED_ROW_COUNTS,
        "Supplier_Ratings": 9 * supplier_years, "Buyer_Ratings": 9 * buyer_years, "Qualification": supplier_years + buyer_years,
        "Supplier_Business_Vars": supplier_years, "Buyer_Business_Vars": buyer_years,
        "Events_Log": events, "Relationships": relationships, "Config": 2 if standard_size else 4,
    }


def validate(path: Path) -> tuple[Report, dict]:
    report = Report()
    x = pd.read_excel(path, sheet_name=None)
    formulas = load_workbook(path, read_only=True)
    extras: dict = {}

    # Structure
    report.check("Sheets and column names", list(x) == list(SHEET_COLUMNS) and all(list(x[s].columns) == c for s, c in SHEET_COLUMNS.items()), f"{len(x)} sheets")
    if report.rows[0][1] is False:   # the remaining checks assume this structure
        formulas.close()
        return report, {"agreement": float("nan"), "raw": np.array([])}
    n_suppliers, n_buyers = len(x["Suppliers"]), len(x["Buyers"])
    standard_size = (n_suppliers, n_buyers) == (STANDARD_SUPPLIERS, STANDARD_BUYERS)
    wrong = {s: len(x[s]) for s, n in expected_row_counts(x["Suppliers"], x["Buyers"]).items() if len(x[s]) != n}
    report.check("Row counts", not wrong, str(wrong) if wrong else f"all counts match for {n_suppliers} suppliers and {n_buyers} buyers")
    if wrong:
        formulas.close()
        return report, {"agreement": float("nan"), "raw": np.array([])}

    cr, su, bu, sr, br, q, ev, ex = (x[k] for k in ("Criteria", "Suppliers", "Buyers", "Supplier_Ratings", "Buyer_Ratings", "Qualification", "Events_Log", "Experts"))
    pw, fz, aw, ac = (x[k] for k in ("AHP_Pairwise", "AHP_Pairwise_Fuzzy", "AHP_Weights", "AHP_Consistency"))
    sv, bv, rl, cfg, dm, sc, rt = (x[k] for k in ("Supplier_Business_Vars", "Buyer_Business_Vars", "Relationships", "Config", "DEMATEL_Direct", "Fuzzy_TOPSIS_Scale", "Fuzzy_TOPSIS_Ratings"))
    ratings = pd.concat([sr, br], ignore_index=True)
    direction = {r.criterion: r.direction.split()[0] for r in cr.itertuples()}
    gated = {r.criterion for r in cr.itertuples() if r.qualification_gate.startswith("yes")}
    entities = pd.concat([su, bu], ignore_index=True).set_index("entity_id")

    report.check("Criteria sheet", cr.values.tolist() == CRITERIA)
    ok = (su.entity_id == [f"SUP-{i:05d}" for i in range(1, n_suppliers + 1)]).all() and (bu.entity_id == [f"BUY-{i:05d}" for i in range(1, n_buyers + 1)]).all() and (ex.expert_id == [f"EXP-{i:05d}" for i in range(1, 71)]).all() and (rl.relationship_id == [f"REL-{i:06d}" for i in range(1, len(rl) + 1)]).all()
    report.check("ID formats", ok)
    m = ratings.merge(entities[["industry"]], left_on="entity_id", right_index=True)
    # 7 industries x 6 years. A workbook with few companies can miss an industry, so only the standard one must have all 42
    scenarios_ok = m.scenario_id.nunique() == 42 if standard_size else m.scenario_id.nunique() <= 42
    report.check("Scenario IDs", (m.scenario_id == "SCN-" + m.year.astype(str) + "-" + m.industry.str[:3].str.upper()).all() and scenarios_ok and sorted(m.year.unique()) == YEARS, f"{m.scenario_id.nunique()} scenarios")

    label_ok = True
    for name, frame, kind in (("suppliers", su, "supplier"), ("buyers", bu, "buyer")):
        for col, want in EXPECTED_COUNTS[kind].items():
            label_ok &= value_counts(frame[col]) == scaled(want, len(frame))
    report.check("Company label counts", label_ok)
    # 3 of every 100 suppliers stop operating, in 2020, 2021 and 2022 in turn
    stopped = sorted(DEACTIVATION_YEARS[i % 3] for i in range(round(3 * n_suppliers / STANDARD_SUPPLIERS)))
    status_ok = ((su.active_status == "Inactive") == su.deactivation_year.notna()).all() and sorted(su.deactivation_year.dropna().astype(int)) == stopped and bu.active_status.eq("Active").all() and (su.creation_year <= 2017).all() and (bu.creation_year <= 2017).all()
    report.check("Active status and years", status_ok, f"{len(stopped)} inactive suppliers")

    # raw_value
    span = ratings.groupby("entity_id").year.agg(["min", "max", "nunique"])
    last = entities.deactivation_year.fillna(2023).reindex(span.index)
    coverage = ((span["min"] == 2018) & (span["max"] == last) & (span["nunique"] == span["max"] - span["min"] + 1)).all() and ratings.groupby(["entity_id", "year"]).size().eq(9).all()
    change = ratings.sort_values(["entity_id", "criterion", "year"]).groupby(["entity_id", "criterion"]).raw_value.diff().abs()
    two_decimals = np.allclose(ratings.raw_value, ratings.raw_value.round(2), atol=1e-9)
    report.check("raw_value range, decimals, year change", coverage and ratings.raw_value.between(1, 10).all() and two_decimals and change.max() <= 3 + 1e-9, f"range {ratings.raw_value.min()}-{ratings.raw_value.max()}, largest change {change.max():.2f}")

    # Gates and qualification
    g = ratings.assign(gated=ratings.criterion.isin(gated))
    gate_ok = g[~g.gated].gate_status.isna().all() and ((g[g.gated].gate_status == "fail") == (g[g.gated].raw_value < GATE)).all() and ((g[g.gated].gate_status == "pass") == (g[g.gated].raw_value >= GATE)).all()
    report.check("gate_status follows Criteria", gate_ok, f"{int((g.gate_status == 'fail').sum())} failed gates")
    fail = g.assign(f=g.raw_value.lt(GATE) & g.gated).groupby(["entity_id", "year"]).f.any()
    qq = q.set_index(["entity_id", "year"]).is_qualified
    report.check("Qualification follows gates", not q.duplicated(["entity_id", "year"]).any() and set(qq.index) == set(fail.index) and (qq == ~fail.reindex(qq.index)).all(), f"{int((~qq).sum())} of {len(qq)} company-years fail")

    # Events
    kinds = ev.entity_id.str[:3].map({"SUP": "supplier", "BUY": "buyer"})
    sign_ok = ev[ev.event_type.isin(HARM)].impact_magnitude.lt(0).all() and ev[ev.event_type.isin(BENEFIT)].impact_magnitude.gt(0).all() and ev.event_type.isin(HARM | BENEFIT | EITHER).all()
    target_ok = all(c in EVENT_CRITERIA[k][t] for k, t, c in zip(kinds, ev.event_type, ev.affected_criterion))
    active = set(map(tuple, ratings[["entity_id", "year"]].drop_duplicates().values))
    in_years = all(t in active for t in map(tuple, ev[["entity_id", "year"]].values))
    count_ok = all(
        value_counts(ev[kinds == k].event_type) == scaled(EXPECTED_EVENT_COUNTS[k], round(sum(EXPECTED_EVENT_COUNTS[k].values()) * n / standard))
        for k, n, standard in (("supplier", n_suppliers, STANDARD_SUPPLIERS), ("buyer", n_buyers, STANDARD_BUYERS))
    )
    report.check("Event signs, targets, years, counts", sign_ok and target_ok and in_years and count_ok and np.allclose(ev.impact_magnitude, ev.impact_magnitude.round(2)) and ev.impact_magnitude.abs().max() <= 3, f"impact {ev.impact_magnitude.min()} to {ev.impact_magnitude.max()}")

    # Experts
    expect = [(i, r, e) for e in ("supplier", "buyer") for i in EXPERT_INDUSTRIES for r in EXPERT_ROLES[e]]
    report.check("Experts", list(zip(ex.industry, ex.role, ex.entity_type)) == expect and ex.years_of_experience.between(4, 25).all() and (ex.organization_type == ex.entity_type.map({"supplier": "Buyer", "buyer": "Supplier"})).all())

    # AHP
    key = ["expert_id", "scenario_id", "year"]
    weights = aw.set_index(key + ["criterion"]).ahp_weight
    cons = ac.set_index(key)
    gaps = {"w": 0.0, "sum": 0.0, "lambda": 0.0, "ci": 0.0, "cr": 0.0}; ri_ok = True; max_cr = 0.0; n = 0
    for k, group in pw.groupby(key, sort=False):
        order, matrix = full_matrix(group)
        w, lam = principal(matrix)
        ci = max(0.0, (lam - len(order)) / (len(order) - 1))
        ri = RI[len(order)]
        cr_value = ci / ri
        stored = np.array([weights[k + (c,)] for c in order])
        row = cons.loc[k]
        gaps["w"] = max(gaps["w"], float(np.abs(stored - w).max())); gaps["sum"] = max(gaps["sum"], abs(float(stored.sum()) - 1))
        gaps["lambda"] = max(gaps["lambda"], abs(row.lambda_max - lam)); gaps["ci"] = max(gaps["ci"], abs(row.CI - ci)); gaps["cr"] = max(gaps["cr"], abs(row.CR - cr_value))
        ri_ok &= row.RI == ri; max_cr = max(max_cr, cr_value); n += 1
    report.check("AHP weights match eigenvector (1e-4)", gaps["w"] <= TOLERANCE and n == 420, f"largest gap {gaps['w']:.6f}")
    report.check("AHP weights sum to 1", gaps["sum"] <= 1e-9, f"largest gap {gaps['sum']:.1e}")
    avg_key = ["scenario_id", "year", "entity_type", "criterion"]
    per_group = aw.merge(ex[["expert_id", "entity_type"]], on="expert_id").groupby(avg_key).agg(total=("ahp_weight", "sum"), experts=("expert_id", "nunique"))
    stored_avg = x["AHP_Weights_Avg"].set_index(avg_key)
    same_groups = stored_avg.index.is_unique and set(stored_avg.index) == set(per_group.index)
    avg_gap = float((stored_avg.avg_ahp_weight.reindex(per_group.index) - per_group.total / per_group.experts).abs().max()) if same_groups else float("inf")
    report.check("AHP_Weights_Avg is the average of the experts", same_groups and avg_gap <= 1e-9 and per_group.experts.eq(5).all() and (stored_avg.expert_count.reindex(per_group.index) == per_group.experts).all(), f"largest gap {avg_gap:.1e}, 5 experts per row")
    avg_sum_gap = float((stored_avg.groupby(["scenario_id", "entity_type"]).avg_ahp_weight.sum() - 1).abs().max())
    report.check("AHP_Weights_Avg sums to 1 per scenario and entity type", avg_sum_gap <= 1e-9, f"largest gap {avg_sum_gap:.1e}")
    report.check("lambda_max, CI, RI, CR match", gaps["lambda"] <= TOLERANCE and gaps["ci"] <= TOLERANCE and gaps["cr"] <= TOLERANCE and ri_ok, f"gaps {gaps['lambda']:.1e}, {gaps['ci']:.1e}, {gaps['cr']:.1e}")
    report.check("Every CR <= 0.10", max_cr <= 0.10 and ac.CR.max() <= 0.10, f"largest CR {max_cr:.4f}")
    report.check("Data reaches the CR limit (largest CR >= 0.08)", max_cr >= 0.08, f"{int((ac.CR > 0.08).sum())} matrices above 0.08")
    allowed = {float(k) for k in SAATY} | {1 / k for k in SAATY}
    report.check("Comparison values on Saaty's scale", all(any(abs(v - a) < 1e-12 for a in allowed) for v in pw.comparison_value.unique()) and pw.groupby(key).size().eq(36).all())
    terms = pw.comparison_value.map(lambda v: SAATY[int(round(v))] if v >= 1 else "Inverse of " + SAATY[int(round(1 / v))])
    report.check("linguistic_value matches Saaty term", (terms == pw.linguistic_value).all())

    # TFNs
    settings = cfg.set_index("parameter").value
    delta = settings["tfn_delta"]
    # The standard workbook has two rows. Any other size also records its company numbers, which must match the sheets
    if standard_size:
        config_ok = list(cfg.parameter) == ["tfn_delta", "seed"]
    else:
        config_ok = list(cfg.parameter) == ["tfn_delta", "seed", "n_suppliers", "n_buyers"] and (int(settings["n_suppliers"]), int(settings["n_buyers"])) == (n_suppliers, n_buyers)
    report.check("Config holds seed and tfn_delta", config_ok and float(delta) > 0, f"tfn_delta={delta}, seed={settings['seed']}" + ("" if standard_size else f", {n_suppliers} suppliers, {n_buyers} buyers"))
    keys = ["expert_id", "scenario_id", "year", "criterion_i", "criterion_j"]
    expected = np.array([expected_tfn(float(v), float(delta)) for v in pw.comparison_value])
    stored = fz[["l", "m", "u"]].to_numpy(float)
    aligned = (fz[keys].values == pw[keys].values).all()
    report.check("TFNs follow the tfn_delta rule", aligned and np.allclose(stored, expected, atol=1e-9))
    report.check("TFNs within 1-9, l <= m <= u", (stored[:, 0] <= stored[:, 1] + 1e-12).all() and (stored[:, 1] <= stored[:, 2] + 1e-12).all() and stored.min() >= 1 / 9 - 1e-12 and stored.max() <= 9)
    small = pw.comparison_value.to_numpy(float) < 1
    forward = np.array([expected_tfn(1 / float(v), float(delta)) for v in pw.comparison_value[small]])
    report.check("Reciprocals use the inverse TFN", np.allclose(stored[small], 1 / forward[:, ::-1], atol=1e-9), f"{int(small.sum())} reciprocal judgments")
    sheet = formulas["AHP_Pairwise_Fuzzy"]
    sample = [c.value for c in next(sheet.iter_rows(min_row=2, max_row=2, min_col=6, max_col=8))]
    formulas.close()
    report.check("TFN formulas read tfn_delta from Config", all(isinstance(s, str) and s.startswith("=") for s in sample) and "Config!$B$2" in sample[0] and "Config!$B$2" in sample[2])

    # DEMATEL
    dkey = ["expert_id", "scenario_id", "year"]
    d_ok = set(map(tuple, dm[dkey].drop_duplicates().values)) == set(map(tuple, pw[dkey].drop_duplicates().values)) and dm.groupby(dkey).size().eq(81).all()
    diag = dm[dm.criterion_i == dm.criterion_j]
    report.check("DEMATEL diagonal is 0", d_ok and len(diag) == 3780 and diag.influence_value.eq(0).all())
    report.check("DEMATEL values are integers 0-4", (dm.influence_value == dm.influence_value.round()).all() and dm.influence_value.between(0, 4).all() and (dm.influence_value.map(INFLUENCE) == dm.linguistic).all())
    symmetric = 0
    for _, group in dm.groupby(dkey, sort=False):
        z = group.pivot(index="criterion_i", columns="criterion_j", values="influence_value").to_numpy()
        symmetric += int(np.array_equal(z, z.T))
    report.check("No DEMATEL matrix is symmetric", symmetric == 0, f"{symmetric} symmetric")

    # Fuzzy TOPSIS
    report.check("Fuzzy_TOPSIS_Scale", [tuple(r) for r in sc.values] == [(k, *v) for k, v in SCALE.items()])
    tfn_ok = (rt[["l", "m", "u"]].to_numpy().tolist() == [list(SCALE[n_]) for n_ in rt.linguistic_rating])
    report.check("Rating l/m/u match Scale", tfn_ok)
    qualified = set(map(tuple, q.loc[q.is_qualified, ["entity_id", "year"]].values))
    rk = ["entity_id", "year", "criterion"]
    items = ratings[[(e, y) in qualified for e, y in zip(ratings.entity_id, ratings.year)]]
    per = rt.groupby(rk).size()
    panel_k = int(per.iloc[0]) if len(per) > 0 else 5
    n_crit = 9
    expected_rows = panel_k * n_crit * len(qualified)
    report.check(f"Only qualified companies rated, by {panel_k} experts", set(per.index) == set(map(tuple, items[rk].values)) and per.eq(panel_k).all() and not rt.duplicated(["expert_id"] + rk).any() and len(rt) == expected_rows, f"{len(rt)} rows = {panel_k * n_crit} x {len(qualified)} qualified")
    panels = rt.assign(t=rt.entity_id.str[:3]).groupby(["scenario_id", "t"]).expert_id.nunique()
    report.check(f"{panel_k} experts per scenario and entity type", panels.eq(panel_k).all(), f"{len(panels)} panels")
    j = rt.merge(items[rk + ["raw_value"]], on=rk)
    expected_band = j.raw_value.map(band_of)
    agreement = float((expected_band == j.linguistic_rating).mean()) * 100
    level = j.linguistic_rating.map(BANDS.index); base = expected_band.map(BANDS.index)
    extras["agreement"] = agreement
    extras["rating_rows"], extras["failing"], extras["max_cr"] = len(rt), int((~q.is_qualified).sum()), max_cr
    report.check("Ratings agree with raw_value banding", agreement >= 80 and (level - base).abs().max() <= 1, f"{agreement:.1f}% exact, the rest one band away")

    # Direction
    cost_criteria = [c for c, d in direction.items() if d == "cost"]
    cost_rt = j[j.criterion.isin(cost_criteria)]
    rating_dir = cost_rt.m.corr(cost_rt.raw_value, method="spearman")
    uci = sr[sr.criterion == "Cost / Price Competitiveness"].merge(sv[["entity_id", "year", "unit_cost_index"]], on=["entity_id", "year"])
    uci_dir = uci.raw_value.corr(uci.unit_cost_index, method="spearman")
    cost_ev = ev[ev.affected_criterion.isin(cost_criteria)].rename(columns={"affected_criterion": "criterion"})
    diffs = sr.sort_values(["entity_id", "criterion", "year"]).assign(delta=lambda d: d.groupby(["entity_id", "criterion"]).raw_value.diff())
    joined = cost_ev.merge(diffs, on=["entity_id", "year", "criterion"]).dropna(subset=["delta"])
    event_dir = joined.impact_magnitude.corr(joined.delta)
    # The limits are set for the standard workbook. Other company numbers can leave too little data to reach them, so only the
    # sign is checked there, and the event link only when at least 10 events are there to judge it by
    if standard_size:
        direction_ok = rating_dir > 0.9 and uci_dir > 0.8 and event_dir < -0.5
    else:
        direction_ok = rating_dir > 0 and uci_dir > 0 and (event_dir < 0 or len(joined) < 10)
    note = "" if standard_size or len(joined) >= 10 else f" (only {len(joined)} events, too few to judge)"
    report.check("Cost criteria keep their cost direction", cost_criteria == ["Cost / Price Competitiveness"] and direction_ok, f"rating vs raw {rating_dir:.2f}, cost index vs raw {uci_dir:.2f}, positive event vs raw {event_dir:.2f}{note}")

    # Business variables
    s_years = set(map(tuple, sr[["entity_id", "year"]].drop_duplicates().values)); b_years = set(map(tuple, br[["entity_id", "year"]].drop_duplicates().values))
    pivot_s = sr.pivot(index=["entity_id", "year"], columns="criterion", values="raw_value")
    cert = sv.set_index(["entity_id", "year"]).quality_certification_status
    quality_raw = pivot_s["Quality Performance"].reindex(cert.index)
    want_cert = quality_raw.map(lambda v: "Not certified / lapsed" if v < 4 else "In progress" if v < 5.5 else "ISO 9001" if v < 7.5 else "ISO 9001 + industry standard")
    pivot_b = br.pivot(index=["entity_id", "year"], columns="criterion", values="raw_value")
    comp = bv.set_index(["entity_id", "year"]).compliance_status
    want_comp = pivot_b["Compliance & Regulatory Standards"].reindex(comp.index).map(lambda v: "Non-compliant" if v < 4 else "Minor findings" if v < 6.5 else "Compliant")
    linked = [(sv.set_index(["entity_id", "year"]).flexibility_score, pivot_s["Flexibility"]), (sv.set_index(["entity_id", "year"]).ESG_compliance, pivot_s["Compliance and Sustainability"]), (bv.set_index(["entity_id", "year"]).reputation_score, pivot_b["Market Reputation & Brand Impact"])]
    rho = min(a.corr(b.reindex(a.index), method="spearman") for a, b in linked)
    ranges = sv.defect_rate.between(0, 1).all() and sv.on_time_delivery_rate.between(0, 1).all() and sv.ERP_integration_level.between(0, 4).all() and bv.ERP_integration_level.between(0, 4).all() and sv.ESG_compliance.between(0, 100).all() and bv.overdue_ratio.between(0, 1).all()
    report.check("Business variables follow ratings", set(map(tuple, sv[["entity_id", "year"]].values)) == s_years and set(map(tuple, bv[["entity_id", "year"]].values)) == b_years and (cert == want_cert).all() and (comp == want_comp).all() and rho > 0.9 and ranges, f"smallest link rho {rho:.2f}")

    # Relationships
    start, end = pd.to_datetime(rl.start_date), pd.to_datetime(rl.end_date)
    inactive = rl.supplier_id.map(su.set_index("entity_id").deactivation_year)
    status_ok = (rl.relationship_status == rl.relationship_quality.map(STATUS)).all() and (end.notna() == (rl.relationship_status == "Terminated")).all()
    date_ok = ((end - start).dt.days.dropna() >= 121).all() and start.dt.year.between(2018, 2023).all() and (end.dropna() <= pd.Timestamp("2023-12-31")).all()
    inact_ok = (rl.relationship_status[inactive.notna()] == "Terminated").all() and (end.dt.year[inactive.notna()] <= inactive[inactive.notna()]).all()
    counts_ok = all(value_counts(rl[c]) == scaled(RELATIONSHIP_COUNTS[c], len(rl)) for c in ("contract_type", "order_frequency", "payment_terms"))
    # Relationships with an inactive supplier have all ended. If there are more of them than ended relationships, the largest other class gives up the difference
    quality = {k: 0 for k in RELATIONSHIP_COUNTS["relationship_quality"]} | scaled(RELATIONSHIP_COUNTS["relationship_quality"], len(rl))
    for _ in range(int(inactive.notna().sum()) - quality["Failed"] - quality["Terminated"]):
        quality[max(("Weak", "Acceptable", "Excellent"), key=lambda k: quality[k])] -= 1
        quality["Terminated"] += 1
    counts_ok = counts_ok and value_counts(rl.relationship_quality) == {k: v for k, v in quality.items() if v}
    base = rl.buyer_id.map(bu.set_index("entity_id").company_size).map(CONTRACT_BASE)
    other = rl.actual_lead_time.between(1, 105).all() and rl.delivery_performance.between(1, 10).all() and rl.quality_performance.between(1, 10).all() and rl.relationship_satisfaction.between(1, 10).all() and (rl[rl.relationship_quality == "Excellent"].dispute_count <= 2).all() and (rl[rl.relationship_quality == "Failed"].relationship_risk == "High").all() and rl.annual_contract_value.between(base * 0.5, base * 1.6).all()
    pairs_ok = not rl.duplicated(["buyer_id", "supplier_id"]).any() and rl.buyer_id.isin(bu.entity_id).all() and rl.supplier_id.isin(su.entity_id).all()
    report.check("Relationship rules", pairs_ok and status_ok and date_ok and inact_ok and counts_ok and other, f"{int(inactive.notna().sum())} with inactive suppliers")
    extras["raw"] = ratings.sort_values(["entity_id", "year", "criterion"]).raw_value.to_numpy()
    return report, extras


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_seeds(seeds: list[int], repeat_seed: int, suppliers: int = STANDARD_SUPPLIERS, buyers: int = STANDARD_BUYERS) -> int:
    generator = Path(__file__).with_name("generate_data.py")
    results: dict[int, Report] = {}
    extras: dict[int, dict] = {}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        files = {}

        def build(seed: int, name: str) -> Path:
            target = Path(folder) / name
            command = [sys.executable, str(generator), "--seed", str(seed), "--suppliers", str(suppliers), "--buyers", str(buyers), "--output", str(target)]
            subprocess.run(command, check=True, capture_output=True, text=True)
            return target

        for seed in seeds:
            files[seed] = build(seed, f"seed{seed}.xlsx")
            results[seed], extras[seed] = validate(files[seed])
        again = build(repeat_seed, f"seed{repeat_seed}_again.xlsx")
        same = digest(files[repeat_seed]) == digest(again)
        different = all(not np.array_equal(extras[a]["raw"], extras[b]["raw"]) if len(extras[a]["raw"]) == len(extras[b]["raw"]) else True for a in seeds for b in seeds if a < b) and len({digest(f) for f in files.values()}) == len(seeds)

    names = list(dict.fromkeys(r[0] for seed in seeds for r in results[seed].rows))
    outcome = {seed: {r[0]: r[1] for r in results[seed].rows} for seed in seeds}
    width = max(len(n) for n in names) + 2
    print("Check".ljust(width) + "".join(f"seed {s}".ljust(9) for s in seeds))
    print("-" * (width + 9 * len(seeds)))
    failed = 0
    for name in names:
        line = name.ljust(width)
        for seed in seeds:
            passed = outcome[seed].get(name, False)
            failed += not passed
            line += ("PASS" if passed else "FAIL" if name in outcome[seed] else "not run").ljust(9)
        print(line)
    print("-" * (width + 9 * len(seeds)))
    print("Rating agreement with raw_value bands: " + ", ".join(f"seed {s}: {extras[s]['agreement']:.1f}%" for s in seeds))
    print("Fuzzy_TOPSIS_Ratings rows: " + ", ".join(f"seed {s}: {extras[s].get('rating_rows', 0)}" for s in seeds))
    print("Failing company-years: " + ", ".join(f"seed {s}: {extras[s].get('failing', 0)}" for s in seeds))
    print("Largest CR: " + ", ".join(f"seed {s}: {extras[s].get('max_cr', float('nan')):.4f}" for s in seeds))
    print(f"Seed {repeat_seed} generated twice gives identical files: {'PASS' if same else 'FAIL'}")
    print(f"Different seeds give different values: {'PASS' if different else 'FAIL'}")
    for seed in seeds:
        for name, passed, detail in results[seed].rows:
            if not passed:
                print(f"  FAIL seed {seed}: {name}: {detail}")
    failed += (not same) + (not different)
    print("RESULT: " + ("ALL CHECKS PASSED" if not failed else f"{failed} FAILED"))
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Independently validate a generated MCDM workbook.")
    parser.add_argument("--workbook", type=Path, help="Workbook to check")
    parser.add_argument("--seeds", type=int, nargs="+", help="Generate and check these seeds, and run one of them twice")
    parser.add_argument("--repeat-seed", type=int, default=42, help="Seed generated twice to compare the files (default: 42)")
    parser.add_argument("--suppliers", type=int, default=STANDARD_SUPPLIERS, help=f"With --seeds: number of suppliers to generate (default: {STANDARD_SUPPLIERS})")
    parser.add_argument("--buyers", type=int, default=STANDARD_BUYERS, help=f"With --seeds: number of buyers to generate (default: {STANDARD_BUYERS})")
    args = parser.parse_args()
    if args.seeds:
        return run_seeds(args.seeds, args.repeat_seed if args.repeat_seed in args.seeds else args.seeds[0], args.suppliers, args.buyers)
    if not args.workbook:
        parser.error("give --workbook or --seeds")
    report, extras = validate(args.workbook)
    for name, passed, detail in report.rows:
        print(f"{'PASS' if passed else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
    failed = sum(not r[1] for r in report.rows)
    print("RESULT: " + ("ALL CHECKS PASSED" if not failed else f"{failed} FAILED"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
