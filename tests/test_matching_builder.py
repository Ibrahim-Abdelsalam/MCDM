"""Matching input builder tests: O3a scoring, D1 multi-year averaging, low-degree errors,
strict preference orders with the R8-1 data-driven tie-break, and the frozen MatchingInstance."""

from __future__ import annotations

from dataclasses import FrozenInstanceError, replace

import numpy as np
import pandas as pd
import pytest

from app.core.data_generator import generate_sheets
from app.core.fuzzy_topsis import FuzzyTOPSISSolver
from app.core.matching import (
    LOW_DEGREE_CODE,
    METHODS,
    LowDegreeAcceptableSetError,
    MatchingInstance,
    TieDiagnostics,
    TieGroup,
    build_matching_instance,
    build_matching_instances,
    criterion_priority,
    order_with_tiebreak,
)
from app.core.matching.builder import _make_tie_vector
from app.core.topsis import TOPSISSolver
from app.core.vikor import VIKORSolver
from app.core.workbook_inputs import aggregated_ratings


def _all_acceptable(sheets: dict[str, pd.DataFrame]) -> pd.DataFrame:
    frame = sheets["Matching_Acceptable_Pairs"].copy()
    for column in ("buyer_consents", "supplier_consents", "is_acceptable"):
        frame[column] = True
    return frame


def _supplier_criteria(sheets: dict[str, pd.DataFrame]) -> tuple[tuple[str, ...], dict[str, str]]:
    criteria = sheets["Criteria"]
    criteria = criteria[criteria["entity_type"] == "supplier"]
    names = tuple(criteria["criterion"])
    types = {
        str(row.criterion): str(row.direction).split()[0].lower()
        for row in criteria.itertuples(index=False)
    }
    return names, types


@pytest.fixture(scope="module")
def automotive_instance(standard_sheets):
    return build_matching_instance(
        standard_sheets, 2023, "TOPSIS", industry="Automotive", weight_source="crisp_ahp"
    )


def test_builds_frozen_instances_for_all_methods_on_the_consent_set(standard_sheets):
    instances = build_matching_instances(
        standard_sheets, 2023, industry="Automotive", weight_source="crisp_ahp"
    )
    assert tuple(instances) == METHODS

    first = instances["TOPSIS"]
    buyers, suppliers = first.buyers, first.suppliers
    assert buyers == ("BUY-00001", "BUY-00002", "BUY-00003", "BUY-00004", "BUY-00005")
    assert len(suppliers) == 15
    assert first.industry == "Automotive" and first.year == 2023
    assert first.scored_years == (2021, 2022, 2023)
    assert first.year_weights == pytest.approx((0.2, 0.3, 0.5))
    assert first.weight_source == "crisp_ahp"
    assert first.vikor_v == 0.5 and first.omega == 0.5 and first.score_floor == 1e-4

    pairs = standard_sheets["Matching_Acceptable_Pairs"]
    market_pairs = pairs[
        pairs["buyer_id"].isin(buyers) & pairs["supplier_id"].isin(suppliers)
    ]
    assert int(first.acceptable.sum()) == 47
    assert int(first.acceptable.sum()) == int(market_pairs["is_acceptable"].sum())
    accepted = market_pairs[market_pairs["is_acceptable"]]
    expected = np.zeros_like(first.acceptable)
    for row in accepted.itertuples(index=False):
        expected[buyers.index(row.buyer_id), suppliers.index(row.supplier_id)] = True
    np.testing.assert_array_equal(first.acceptable, expected)

    buyer_capacities = standard_sheets["Buyers"].set_index("entity_id").loc[list(buyers), "capacity"]
    supplier_capacities = standard_sheets["Suppliers"].set_index("entity_id").loc[list(suppliers), "capacity"]
    assert first.q_b == tuple(int(value) for value in buyer_capacities)
    assert first.q_s == tuple(int(value) for value in supplier_capacities)
    assert all(2 <= value <= 5 for value in first.q_b)
    assert all(1 <= value <= 4 for value in first.q_s)

    for method, instance in instances.items():
        assert instance.method == method
        assert instance.year_weights == pytest.approx(first.year_weights)
        np.testing.assert_array_equal(instance.acceptable, first.acceptable)
        assert instance.q_b == first.q_b and instance.q_s == first.q_s
        assert (instance.u[~instance.acceptable] == 0).all()
        assert (instance.v[~instance.acceptable] == 0).all()
        assert (instance.u[instance.acceptable] > 0).all() and (instance.v[instance.acceptable] > 0).all()
        assert instance.u.max() <= 1 and instance.v.max() <= 1
        np.testing.assert_allclose(instance.w, instance.omega * instance.u + (1 - instance.omega) * instance.v)
        assert (instance.w[~instance.acceptable] == 0).all()
        assert isinstance(instance.tie_diagnostics, TieDiagnostics)
        assert set(instance.tie_diagnostics.to_dict()) == {
            "score_tolerance", "total_tied_groups", "buyer_tied_groups",
            "supplier_tied_groups", "entity_id_fallbacks", "groups",
        }

        for b_index, order in enumerate(instance.buyer_order):
            assert set(order) == set(np.flatnonzero(instance.acceptable[b_index]).tolist())
            scores = [instance.u[b_index, s_index] for s_index in order]
            assert all(left >= right - 1e-12 for left, right in zip(scores, scores[1:]))
            for position, s_index in enumerate(order):
                assert instance.buyer_rank[b_index, s_index] == position
                assert instance.strictly_preferred_suppliers(b_index, s_index) == tuple(order[:position])
            for s_index in range(len(suppliers)):
                if not instance.acceptable[b_index, s_index]:
                    assert instance.buyer_rank[b_index, s_index] == -1
                    assert instance.strictly_preferred_suppliers(b_index, s_index) == ()
        for s_index, order in enumerate(instance.supplier_order):
            assert set(order) == set(np.flatnonzero(instance.acceptable[:, s_index]).tolist())
            scores = [instance.v[b_index, s_index] for b_index in order]
            assert all(left >= right - 1e-12 for left, right in zip(scores, scores[1:]))
            for position, b_index in enumerate(order):
                assert instance.supplier_rank[b_index, s_index] == position
                assert instance.strictly_preferred_buyers(s_index, b_index) == tuple(order[:position])
            for b_index in range(len(buyers)):
                if not instance.acceptable[b_index, s_index]:
                    assert instance.supplier_rank[b_index, s_index] == -1
                    assert instance.strictly_preferred_buyers(s_index, b_index) == ()

    # Solving separately per method really gives different preference vectors.
    assert not np.allclose(instances["TOPSIS"].u, instances["VIKOR"].u)
    assert not np.allclose(instances["TOPSIS"].u, instances["FUZZY_TOPSIS"].u)
    expected_indices = tuple(
        (b_index, s_index)
        for b_index in range(len(buyers))
        for s_index in range(len(suppliers))
        if first.acceptable[b_index, s_index]
    )
    assert first.acceptable_indices == expected_indices

    again = build_matching_instances(
        standard_sheets, 2023, industry="Automotive", weight_source="crisp_ahp"
    )
    for method in METHODS:
        np.testing.assert_allclose(again[method].u, instances[method].u)
        np.testing.assert_allclose(again[method].v, instances[method].v)

    default = build_matching_instance(standard_sheets, 2023, "TOPSIS", industry="Automotive")
    assert default.weight_source == "fuzzy_ahp"
    assert not np.allclose(default.u, instances["TOPSIS"].u, atol=1e-8)


def test_wrapper_matches_the_multi_method_builder(standard_sheets, automotive_instance):
    single = build_matching_instance(
        standard_sheets, 2023, "TOPSIS", industry="Automotive", weight_source="crisp_ahp"
    )
    for field in ("buyers", "suppliers", "q_b", "q_s", "scored_years", "year_weights"):
        assert getattr(single, field) == getattr(automotive_instance, field)
    np.testing.assert_allclose(single.u, automotive_instance.u)
    np.testing.assert_allclose(single.v, automotive_instance.v)
    assert single.buyer_order == automotive_instance.buyer_order
    assert single.supplier_order == automotive_instance.supplier_order


@pytest.mark.parametrize("method", ["TOPSIS", "VIKOR", "FUZZY_TOPSIS"])
def test_o3a_scores_only_over_mutually_acceptable_partners(standard_sheets, method):
    instance = build_matching_instance(
        standard_sheets, 2023, method, industry="Automotive",
        weight_source="crisp_ahp", n_years=1,
    )
    criteria, types = _supplier_criteria(standard_sheets)
    average = standard_sheets["AHP_Weights_Avg"].set_index(["company_id", "year"])
    b_index = instance.buyers.index("BUY-00001")
    order = list(instance.buyer_order[b_index])
    alternatives = [instance.suppliers[s_index] for s_index in order]
    got = instance.u[b_index, order]

    raw = standard_sheets["Supplier_Ratings"]
    raw = raw[raw["year"] == 2023].pivot(index="entity_id", columns="criterion", values="raw_value")
    table = raw.loc[alternatives, list(criteria)].rename_axis("ID").reset_index()
    weights = average.loc[("BUY-00001", 2023)].set_index("criterion")["avg_ahp_weight"].to_dict()
    if method == "TOPSIS":
        expected = TOPSISSolver().solve(weights, table, criteria_types=types).set_index("ID").loc[alternatives, "TOPSIS_Score"]
    elif method == "VIKOR":
        expected = VIKORSolver().solve(weights, table, v=0.5, criteria_types=types).set_index("ID").loc[alternatives, "VIKOR_Score"]
    else:
        expert_ids = standard_sheets["Experts"].loc[
            standard_sheets["Experts"]["company_id"] == "BUY-00001", "expert_id"
        ]
        ratings = standard_sheets["Fuzzy_TOPSIS_Ratings"]
        ratings = ratings[(ratings["year"] == 2023) & (ratings["expert_id"].isin(expert_ids))]
        fuzzy = aggregated_ratings(ratings, alternatives, list(criteria))
        expected = (
            FuzzyTOPSISSolver().analyze(
                fuzzy, weights, types, alternative_ids=alternatives, criteria_names=list(criteria)
            ).result_df.set_index("ID").loc[alternatives, "Fuzzy_TOPSIS_Score"]
        )
    expected = np.clip(expected.to_numpy(dtype=float), 1e-4, 1.0)
    assert got == pytest.approx(expected, abs=2e-3)

    # The same ratings scored against the whole market give different O3a values.
    full_table = raw.loc[list(instance.suppliers), list(criteria)].rename_axis("ID").reset_index()
    if method == "TOPSIS":
        full = TOPSISSolver().solve(weights, full_table, criteria_types=types).set_index("ID").loc[alternatives, "TOPSIS_Score"]
        full = full.to_numpy(dtype=float)
        assert np.max(np.abs(full - expected)) > 1e-3
        non_acceptable = [s for s in instance.suppliers if not instance.acceptable[b_index, instance.suppliers.index(s)]]
        assert non_acceptable
        for supplier in non_acceptable[:3]:
            assert instance.u[b_index, instance.suppliers.index(supplier)] == 0.0

    if method == "TOPSIS":
        # Supplier side as well: a supplier scores only its acceptable buyers.
        buyer_criteria = standard_sheets["Criteria"]
        buyer_criteria = buyer_criteria[buyer_criteria["entity_type"] == "buyer"]
        buyer_names = tuple(buyer_criteria["criterion"])
        buyer_types = {
            str(row.criterion): str(row.direction).split()[0].lower()
            for row in buyer_criteria.itertuples(index=False)
        }
        s_index = instance.suppliers.index("SUP-00001")
        buyer_order = list(instance.supplier_order[s_index])
        buyer_alternatives = [instance.buyers[b] for b in buyer_order]
        got_v = instance.v[buyer_order, s_index]
        raw_buyers = standard_sheets["Buyer_Ratings"]
        raw_buyers = raw_buyers[raw_buyers["year"] == 2023].pivot(
            index="entity_id", columns="criterion", values="raw_value"
        )
        buyer_table = raw_buyers.loc[buyer_alternatives, list(buyer_names)].rename_axis("ID").reset_index()
        buyer_weights = average.loc[("SUP-00001", 2023)].set_index("criterion")["avg_ahp_weight"].to_dict()
        expected_v = TOPSISSolver().solve(
            buyer_weights, buyer_table, criteria_types=buyer_types
        ).set_index("ID").loc[buyer_alternatives, "TOPSIS_Score"].to_numpy(dtype=float)
        assert got_v == pytest.approx(np.clip(expected_v, 1e-4, 1.0), abs=2e-3)


def test_removing_or_adding_consent_changes_the_acceptable_set_and_scores(standard_sheets):
    original_sheet = standard_sheets["Matching_Acceptable_Pairs"]
    original_copy = original_sheet.copy()

    removed = original_sheet.copy()
    mask = (removed["buyer_id"] == "BUY-00001") & (removed["supplier_id"] == "SUP-00001")
    assert mask.sum() == 1 and bool(removed.loc[mask, "is_acceptable"].iloc[0])
    for column in ("buyer_consents", "supplier_consents", "is_acceptable"):
        removed.loc[mask, column] = False
    altered = build_matching_instance(
        standard_sheets, 2023, "TOPSIS", industry="Automotive",
        weight_source="crisp_ahp", acceptable_pairs=removed,
    )
    base = build_matching_instance(
        standard_sheets, 2023, "TOPSIS", industry="Automotive",
        weight_source="crisp_ahp", acceptable_pairs=original_sheet,
    )
    assert int(altered.acceptable.sum()) == 46
    assert not altered.acceptable[0, 0]
    assert altered.u[0, 0] == 0.0 and altered.v[0, 0] == 0.0
    assert altered.buyer_rank[0, 0] == -1 and altered.supplier_rank[0, 0] == -1
    b_index = altered.buyers.index("BUY-00001")
    assert max(
        abs(altered.u[b_index, s] - base.u[b_index, s])
        for s in np.flatnonzero(altered.acceptable[b_index])
    ) > 1e-6
    s_index = altered.suppliers.index("SUP-00001")
    assert max(
        abs(altered.v[b, s_index] - base.v[b, s_index])
        for b in np.flatnonzero(altered.acceptable[:, s_index])
    ) > 1e-6
    pd.testing.assert_frame_equal(original_sheet, original_copy)

    added = original_sheet.copy()
    mask = (added["buyer_id"] == "BUY-00001") & (added["supplier_id"] == "SUP-00004")
    assert mask.sum() == 1 and not bool(added.loc[mask, "is_acceptable"].iloc[0])
    for column in ("buyer_consents", "supplier_consents", "is_acceptable"):
        added.loc[mask, column] = True
    expanded = build_matching_instance(
        standard_sheets, 2023, "TOPSIS", industry="Automotive",
        weight_source="crisp_ahp", acceptable_pairs=added,
    )
    assert int(expanded.acceptable.sum()) == 48
    new_b = expanded.buyers.index("BUY-00001")
    new_s = expanded.suppliers.index("SUP-00004")
    assert expanded.acceptable[new_b, new_s]
    assert expanded.u[new_b, new_s] > 0 and expanded.v[new_b, new_s] > 0
    pd.testing.assert_frame_equal(original_sheet, original_copy)


def test_consent_sheet_validation(standard_sheets):
    pairs = standard_sheets["Matching_Acceptable_Pairs"]

    mismatch = pairs.copy()
    mismatch.loc[0, "is_acceptable"] = not bool(mismatch.loc[0, "is_acceptable"])
    with pytest.raises(ValueError, match="inconsistent consent flags"):
        build_matching_instance(
            standard_sheets, 2023, industry="Automotive", acceptable_pairs=mismatch
        )

    missing_column = pairs.drop(columns=["supplier_consents"])
    with pytest.raises(ValueError, match="missing column"):
        build_matching_instance(
            standard_sheets, 2023, industry="Automotive", acceptable_pairs=missing_column
        )

    duplicate = pd.concat([pairs, pairs.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="duplicate pair"):
        build_matching_instance(
            standard_sheets, 2023, industry="Automotive", acceptable_pairs=duplicate
        )

    bad_bool = pairs.copy()
    bad_bool["buyer_consents"] = bad_bool["buyer_consents"].astype(object)
    bad_bool.loc[0, "buyer_consents"] = "yes"
    with pytest.raises(ValueError, match="only true/false"):
        build_matching_instance(
            standard_sheets, 2023, industry="Automotive", acceptable_pairs=bad_bool
        )

    no_sheet = {name: frame for name, frame in standard_sheets.items() if name != "Matching_Acceptable_Pairs"}
    with pytest.raises(ValueError, match="no Matching_Acceptable_Pairs sheet"):
        build_matching_instance(no_sheet, 2023, industry="Automotive")


def test_d1_renormalises_only_qualified_pair_years_without_zero_fill(standard_sheets):
    full_overrides = _all_acceptable(standard_sheets)
    qualification = standard_sheets["Qualification"].copy()
    qualification.loc[
        (qualification["entity_id"] == "BUY-00001") & (qualification["year"] == 2021), "is_qualified"
    ] = False
    qualification.loc[
        (qualification["entity_id"] == "SUP-00003") & (qualification["year"] == 2022), "is_qualified"
    ] = False
    sheets = {**standard_sheets, "Qualification": qualification}
    instance = build_matching_instance(
        sheets, 2023, "TOPSIS", industry="Automotive", weight_source="crisp_ahp",
        acceptable_pairs=full_overrides,
    )
    assert int(instance.acceptable.sum()) == 75

    criteria, types = _supplier_criteria(standard_sheets)
    average = standard_sheets["AHP_Weights_Avg"].set_index(["company_id", "year"])

    def year_score(rated_sheet: str, criteria_names: tuple[str, ...], judge: str, year: int, side_sheet: str) -> pd.Series:
        sheet = standard_sheets[side_sheet]
        other = "Buyers" if side_sheet == "Buyers" else "Suppliers"
        # Only target-market qualified companies that also passed the gate in this year are rated.
        validated = {
            str(row.entity_id)
            for row in qualification.itertuples(index=False)
            if bool(row.is_qualified) and int(row.year) == year
        }
        judged = [
            str(entity_id)
            for entity_id in standard_sheets[other]["entity_id"]
            if str(entity_id) in validated
        ]
        raw = standard_sheets[rated_sheet]
        table = raw[raw["year"] == year].pivot(index="entity_id", columns="criterion", values="raw_value")
        table = table.loc[judged, list(criteria_names)].rename_axis("ID").reset_index()
        weights = average.loc[(judge, year)].set_index("criterion")["avg_ahp_weight"].to_dict()
        types_for_side = types
        if side_sheet == "Buyers":
            buyer_criteria = standard_sheets["Criteria"]
            buyer_criteria = buyer_criteria[buyer_criteria["entity_type"] == "buyer"]
            types_for_side = {
                str(row.criterion): str(row.direction).split()[0].lower()
                for row in buyer_criteria.itertuples(index=False)
            }
        return TOPSISSolver().solve(weights, table, criteria_types=types_for_side).set_index("ID")["TOPSIS_Score"]

    # BUY-00001 was unqualified in 2021, so its pair score uses 2022 and 2023 with weights 3/8 and 5/8.
    score_22 = year_score("Supplier_Ratings", criteria, "BUY-00001", 2022, "Suppliers")["SUP-00002"]
    score_23 = year_score("Supplier_Ratings", criteria, "BUY-00001", 2023, "Suppliers")["SUP-00002"]
    expected_u = (0.3 * score_22 + 0.5 * score_23) / 0.8
    b_index = instance.buyers.index("BUY-00001")
    s_index = instance.suppliers.index("SUP-00002")
    assert instance.u[b_index, s_index] == pytest.approx(expected_u, abs=1e-3)

    # SUP-00003 failed in 2022, so its score from BUY-00002 uses 2021 and 2023 with weights 2/7 and 5/7.
    score_21 = year_score("Supplier_Ratings", criteria, "BUY-00002", 2021, "Suppliers")["SUP-00003"]
    score_23b = year_score("Supplier_Ratings", criteria, "BUY-00002", 2023, "Suppliers")["SUP-00003"]
    expected_u2 = (0.2 * score_21 + 0.5 * score_23b) / 0.7
    b2 = instance.buyers.index("BUY-00002")
    s3 = instance.suppliers.index("SUP-00003")
    assert instance.u[b2, s3] == pytest.approx(expected_u2, abs=1e-3)

    # Supplier side: SUP-00001 judges BUY-00001 using 2022 and 2023 only.
    buyer_criteria = standard_sheets["Criteria"]
    buyer_criteria = buyer_criteria[buyer_criteria["entity_type"] == "buyer"]
    buyer_names = tuple(buyer_criteria["criterion"])
    v22 = year_score("Buyer_Ratings", buyer_names, "SUP-00001", 2022, "Buyers")["BUY-00001"]
    v23 = year_score("Buyer_Ratings", buyer_names, "SUP-00001", 2023, "Buyers")["BUY-00001"]
    expected_v = (0.3 * v22 + 0.5 * v23) / 0.8
    b1 = instance.buyers.index("BUY-00001")
    s1 = instance.suppliers.index("SUP-00001")
    assert instance.v[b1, s1] == pytest.approx(expected_v, abs=1e-3)


def test_multi_year_window_weights_and_settings(standard_sheets):
    default_two = build_matching_instance(
        standard_sheets, 2023, "TOPSIS", industry="Automotive",
        weight_source="crisp_ahp", n_years=2,
    )
    assert default_two.scored_years == (2022, 2023)
    assert default_two.year_weights == pytest.approx((0.375, 0.625))

    custom = build_matching_instance(
        standard_sheets, 2023, "VIKOR", industry="Automotive",
        n_years=2, year_weights=(1, 3), weight_source="crisp_ahp",
        vikor_v=0.25, omega=0.7, score_floor=1e-3,
    )
    assert custom.scored_years == (2022, 2023)
    assert custom.year_weights == pytest.approx((0.25, 0.75))
    assert custom.method == "VIKOR" and custom.vikor_v == 0.25
    assert custom.omega == 0.7 and custom.score_floor == 1e-3
    assert custom.weight_source == "crisp_ahp"
    assert custom.u[custom.acceptable].min() >= 1e-3
    np.testing.assert_allclose(custom.w, 0.7 * custom.u + 0.3 * custom.v)

    one_year = build_matching_instance(
        standard_sheets, 2023, "TOPSIS", industry="Automotive",
        weight_source="crisp_ahp", n_years=1,
    )
    assert one_year.scored_years == (2023,) and one_year.year_weights == pytest.approx((1.0,))

    equal = build_matching_instance(
        standard_sheets, 2023, "TOPSIS", industry="Automotive",
        weight_source="crisp_ahp", year_weights=(2, 3, 5),
    )
    default_three = build_matching_instance(
        standard_sheets, 2023, "TOPSIS", industry="Automotive", weight_source="crisp_ahp",
    )
    np.testing.assert_allclose(equal.u, default_three.u)
    np.testing.assert_allclose(equal.v, default_three.v)


def test_vikor_v_and_omega_are_respected(standard_sheets):
    scores = {}
    for v in (0.0, 0.5, 1.0):
        instance = build_matching_instance(
            standard_sheets, 2023, "VIKOR", industry="Automotive",
            weight_source="crisp_ahp", vikor_v=v,
        )
        assert instance.vikor_v == v
        scores[v] = instance.u
    assert not np.allclose(scores[0.0], scores[0.5])
    assert not np.allclose(scores[0.5], scores[1.0])

    capsule_low = build_matching_instance(
        standard_sheets, 2023, "TOPSIS", industry="Automotive",
        weight_source="crisp_ahp", omega=0.0,
    )
    capsule_high = build_matching_instance(
        standard_sheets, 2023, "TOPSIS", industry="Automotive",
        weight_source="crisp_ahp", omega=1.0,
    )
    np.testing.assert_allclose(capsule_low.w, capsule_low.v)
    np.testing.assert_allclose(capsule_high.w, capsule_high.u)


def test_low_degree_error_is_structured_and_dynamic(standard_sheets):
    sheets = generate_sheets(seed=42, consent_probability=0.75)
    pairs = sheets["Matching_Acceptable_Pairs"]
    accepted = pairs[pairs["is_acceptable"]]
    supplier_ids = sorted(sheets["Suppliers"]["entity_id"])
    buyer_ids = sorted(sheets["Buyers"]["entity_id"])
    accepted_by_supplier = accepted.groupby("supplier_id").size().reindex(supplier_ids, fill_value=0)
    low_degree = {
        supplier: int(count) for supplier, count in accepted_by_supplier.items() if count < 2
    }
    assert low_degree == {"SUP-00008": 0, "SUP-00011": 0, "SUP-00013": 1}
    assert int(accepted.shape[0]) == 36

    with pytest.raises(LowDegreeAcceptableSetError) as caught:
        build_matching_instance(sheets, 2023, "TOPSIS", industry="Automotive")
    error = caught.value
    assert error.code == LOW_DEGREE_CODE == "LOW_DEGREE_ACCEPTABLE_SET"
    details = error.to_dict()
    assert details["code"] == "LOW_DEGREE_ACCEPTABLE_SET"
    assert details["industry"] == "Automotive" and details["target_year"] == 2023
    assert details["scored_years"] == [2021, 2022, 2023]
    assert details["required"] == 2
    assert details["consent_summary"] == {"accepted_pairs": 36, "total_pairs": 75}
    assert len(error.issues) == 9
    expected_issues = []
    for year in (2021, 2022, 2023):
        for supplier, count in low_degree.items():
            partners = sorted(
                accepted.loc[accepted["supplier_id"] == supplier, "buyer_id"].tolist()
            )
            expected_issues.append({
                "side": "supplier",
                "company_id": supplier,
                "scored_year": year,
                "acceptable_count": count,
                "required": 2,
                "acceptable_partners": partners,
            })
    expected_issues.sort(key=lambda issue: (issue["side"], issue["scored_year"], issue["company_id"]))
    assert list(error.issues) == expected_issues
    assert all(issue["side"] == "supplier" for issue in error.issues)

    message = str(error)
    assert "Cannot score 2023 Automotive with O3a" in message
    assert "3 suppliers have fewer than 2 mutually acceptable qualified buyers in 2023, 2022, 2021" in message
    assert "SUP-00008 has 0 acceptable buyers" in message
    assert "SUP-00011 has 0 acceptable buyers" in message
    assert "SUP-00013 has 1 acceptable buyer" in message
    assert "Current consent table: 36/75 eligible pairs accepted" in message

    fixes = {fix["type"]: fix for fix in error.recommended_fixes}
    assert "raise_consent_probability" in fixes
    probability_fix = fixes["raise_consent_probability"]
    assert probability_fix["consent_probability"] == pytest.approx(0.85)
    assert probability_fix["accepted_pairs"] == 47 and probability_fix["total_pairs"] == 75
    fixed_sheets = generate_sheets(seed=42, consent_probability=probability_fix["consent_probability"])
    fixed = build_matching_instance(
        fixed_sheets, 2023, "TOPSIS", industry="Automotive", weight_source="crisp_ahp"
    )
    assert int(fixed.acceptable.sum()) == 47
    assert "Raise consent probability p to 0.85" in message

    assert "edit_acceptable_pairs" in fixes
    edit_fix = fixes["edit_acceptable_pairs"]
    edited = pairs.copy()
    for pair in edit_fix["pairs"]:
        row = (edited["buyer_id"] == pair["buyer_id"]) & (edited["supplier_id"] == pair["supplier_id"])
        assert row.sum() == 1
        for column in ("buyer_consents", "supplier_consents", "is_acceptable"):
            edited.loc[row, column] = True
    assert int(edited["is_acceptable"].sum()) == 41
    repaired = build_matching_instance(
        sheets, 2023, "TOPSIS", industry="Automotive",
        weight_source="crisp_ahp", acceptable_pairs=edited,
    )
    assert int(repaired.acceptable.sum()) == 41
    assert "Edit Matching_Acceptable_Pairs" in message
    assert any(fix["type"] == "change_workbook_or_seed" for fix in error.recommended_fixes)


def test_low_degree_buyer_side_message_and_repair(standard_sheets):
    overrides = _all_acceptable(standard_sheets)
    mask = overrides["buyer_id"] == "BUY-00001"
    for column in ("buyer_consents", "supplier_consents", "is_acceptable"):
        overrides.loc[mask, column] = False
    with pytest.raises(LowDegreeAcceptableSetError) as caught:
        build_matching_instance(
            standard_sheets, 2023, "TOPSIS", industry="Automotive",
            weight_source="crisp_ahp", acceptable_pairs=overrides,
        )
    error = caught.value
    assert all(issue["side"] == "buyer" for issue in error.issues)
    assert {issue["company_id"] for issue in error.issues} == {"BUY-00001"}
    assert all(issue["acceptable_count"] == 0 for issue in error.issues)
    message = str(error)
    assert "1 buyer has fewer than 2 mutually acceptable qualified suppliers" in message
    assert "BUY-00001 has 0 acceptable suppliers" in message
    edit_fix = next(fix for fix in error.recommended_fixes if fix["type"] == "edit_acceptable_pairs")
    assert len(edit_fix["pairs"]) == 2
    assert all(pair["buyer_id"] == "BUY-00001" for pair in edit_fix["pairs"])
    assert {pair["supplier_id"] for pair in edit_fix["pairs"]} == {"SUP-00001", "SUP-00002"}
    repaired = overrides.copy()
    for pair in edit_fix["pairs"]:
        row = (repaired["buyer_id"] == pair["buyer_id"]) & (repaired["supplier_id"] == pair["supplier_id"])
        for column in ("buyer_consents", "supplier_consents", "is_acceptable"):
            repaired.loc[row, column] = True
    instance = build_matching_instance(
        standard_sheets, 2023, "TOPSIS", industry="Automotive",
        weight_source="crisp_ahp", acceptable_pairs=repaired,
    )
    assert int(instance.acceptable.sum()) == 62


def test_low_degree_in_a_historical_scored_year_only(standard_sheets):
    overrides = _all_acceptable(standard_sheets)
    drop = (overrides["buyer_id"] == "BUY-00001") & ~overrides["supplier_id"].isin(["SUP-00001", "SUP-00002"])
    for column in ("buyer_consents", "supplier_consents", "is_acceptable"):
        overrides.loc[drop, column] = False
    qualification = standard_sheets["Qualification"].copy()
    qualification.loc[
        (qualification["entity_id"] == "SUP-00002") & (qualification["year"] == 2022), "is_qualified"
    ] = False
    sheets = {**standard_sheets, "Qualification": qualification}

    with pytest.raises(LowDegreeAcceptableSetError) as caught:
        build_matching_instance(
            sheets, 2023, "TOPSIS", industry="Automotive",
            weight_source="crisp_ahp", acceptable_pairs=overrides,
        )
    error = caught.value
    assert error.scored_years == (2021, 2022, 2023)
    assert list(error.issues) == [{
        "side": "buyer",
        "company_id": "BUY-00001",
        "scored_year": 2022,
        "acceptable_count": 1,
        "required": 2,
        "acceptable_partners": ["SUP-00001"],
    }]
    message = str(error)
    assert "1 buyer has fewer than 2 mutually acceptable qualified suppliers in 2022" in message
    assert "BUY-00001 has 1 acceptable supplier" in message
    # The same buyer is fine in 2021 and 2023, so building for target year 2023 still fails only on 2022.
    assert "in 2023" not in message.split("Recommended fixes:")[0]


def test_target_year_industry_and_capacities_are_taken_from_the_workbook(standard_sheets):
    buyers = standard_sheets["Buyers"].copy()
    buyers.loc[buyers["entity_id"] == "BUY-00005", "industry"] = "Packaging"
    buyers.loc[buyers["entity_id"] == "BUY-00001", "capacity"] = 0
    suppliers = standard_sheets["Suppliers"].copy()
    suppliers.loc[suppliers["entity_id"] == "SUP-00001", "capacity"] = 7
    sheets = {**standard_sheets, "Buyers": buyers, "Suppliers": suppliers}
    instance = build_matching_instance(
        sheets, 2023, "TOPSIS", industry="Automotive",
        weight_source="crisp_ahp", n_years=1, acceptable_pairs=_all_acceptable(sheets),
    )
    assert instance.buyers == ("BUY-00001", "BUY-00002", "BUY-00003", "BUY-00004")
    assert len(instance.suppliers) == 15
    assert instance.acceptable.shape == (4, 15) and instance.acceptable.all()
    assert instance.q_b == (0, 4, 5, 3)
    assert instance.q_s[0] == 7 and len(instance.q_s) == 15

    for mutate, message in (
        (lambda frame: frame.drop(columns=["capacity"]), "no capacity column"),
        (lambda frame: frame.assign(capacity=frame["capacity"].astype(float).where(frame.index != 0, 1.5)), "whole number"),
        (lambda frame: frame.assign(capacity=frame["capacity"].where(frame.index != 0, -1)), "whole number"),
    ):
        modified = sheets.copy()
        modified["Buyers"] = mutate(buyers.copy())
        with pytest.raises(ValueError, match=message):
            build_matching_instance(
                modified, 2023, "TOPSIS", industry="Automotive",
                weight_source="crisp_ahp", n_years=1,
                acceptable_pairs=_all_acceptable(modified),
            )


def test_order_with_tiebreak_is_weighted_direction_aware_and_falls_back_to_id():
    criteria = ("C1", "C2", "C3")
    types = {"C1": "benefit", "C2": "cost", "C3": "benefit"}
    weights = {"C1": 0.5, "C2": 0.3, "C3": 0.2}
    vectors = {
        "A": (9.0, 5.0, 0.0),
        "B": (9.0, 4.0, 0.0),   # better cost on C2
        "C": (8.0, 1.0, 9.0),   # worse C1 despite best C2/C3
    }
    order, groups = order_with_tiebreak(
        "J1", "buyer", ["A", "B", "C"], [0.7, 0.7, 0.7],
        criteria, types, weights, lambda partner: vectors[partner],
    )
    assert order == ("B", "A", "C")
    assert len(groups) == 1
    group = groups[0]
    assert group.judge_id == "J1" and group.judge_side == "buyer"
    assert group.score == pytest.approx(0.7)
    assert group.tied_partners == ("A", "B", "C")
    assert group.resolved_order == ("B", "A", "C")
    assert group.criteria_order == ("C1", "C2", "C3")
    assert group.criteria_vectors == (
        (9.0, 4.0, 0.0),
        (9.0, 5.0, 0.0),
        (8.0, 1.0, 9.0),
    )
    assert group.resolved_by == "criteria"

    # Equal criterion weights keep the Criteria sheet order in the priority list.
    assert criterion_priority(criteria, {"C1": 0.4, "C2": 0.4, "C3": 0.2}) == ("C1", "C2", "C3")
    assert criterion_priority(criteria, {"C1": 0.2, "C2": 0.4, "C3": 0.4}) == ("C2", "C3", "C1")

    # Scores equal within 1e-12 are tied and use criteria; 1e-9 is already a different score.
    tied_order, tied_groups = order_with_tiebreak(
        "J2", "supplier", ["A", "B"], [0.5, 0.5 + 1e-13],
        criteria, types, weights, lambda partner: vectors[partner],
    )
    assert tied_order == ("B", "A") and len(tied_groups) == 1
    distinct_order, distinct_groups = order_with_tiebreak(
        "J2", "supplier", ["A", "B"], [0.5, 0.5 + 1e-9],
        criteria, types, weights, lambda partner: vectors[partner],
    )
    assert distinct_order == ("B", "A") and distinct_groups == ()

    # All criteria identical -> final entity_id ascending fallback.
    identical = {"Z": (1.0, 1.0, 1.0), "A": (1.0, 1.0, 1.0)}
    fallback_order, fallback_groups = order_with_tiebreak(
        "J3", "buyer", ["Z", "A"], [0.9, 0.9],
        criteria, types, weights, lambda partner: identical[partner],
    )
    assert fallback_order == ("A", "Z")
    assert fallback_groups[0].resolved_by == "entity_id_fallback"

    with pytest.raises(ValueError, match="Missing criterion weights"):
        criterion_priority(criteria, {"C1": 1.0})
    with pytest.raises(ValueError, match="unique"):
        order_with_tiebreak("J", "buyer", ["A", "A"], [0.5, 0.6], criteria, types, weights, lambda p: (0, 0, 0))
    with pytest.raises(ValueError, match="finite"):
        order_with_tiebreak("J", "buyer", ["A"], [np.nan], criteria, types, weights, lambda p: (0, 0, 0))
    with pytest.raises(ValueError, match="benefit"):
        order_with_tiebreak("J", "buyer", ["A"], [0.5], criteria, {"C1": "other", "C2": "cost", "C3": "benefit"}, weights, lambda p: (0, 0, 0))

    diagnostics = TieDiagnostics(groups=tuple(groups) + tuple(fallback_groups))
    assert diagnostics.buyer_tied_groups == 2 and diagnostics.supplier_tied_groups == 0
    assert diagnostics.entity_id_fallbacks == 1
    assert diagnostics.to_dict()["total_tied_groups"] == 2


def test_tie_vectors_use_d1_renormalised_weighted_raw_values():
    def table(values: dict[str, tuple[float, ...]]) -> pd.DataFrame:
        return pd.DataFrame.from_dict(values, orient="index", columns=["C1", "C2"])

    raw_by_year = {
        2021: table({"P1": (10.0, 1.0), "P2": (99.0, 99.0)}),
        2022: table({"P1": (20.0, 2.0), "P2": (99.0, 99.0)}),
        2023: table({"P1": (30.0, 3.0), "P2": (5.0, 6.0)}),
    }
    qualified = {("J", 2021), ("J", 2023), ("P1", 2021), ("P1", 2022), ("P1", 2023), ("P2", 2023)}
    vector = _make_tie_vector(
        raw_by_year=raw_by_year,
        years=(2021, 2022, 2023),
        base_weights=(0.2, 0.3, 0.5),
        qualified=qualified,
        judge_id="J",
    )
    # P1 contributes 2021 and 2023 only for this judge: weights 2/7 and 5/7.
    np.testing.assert_allclose(vector("P1"), [(2 / 7) * 10 + (5 / 7) * 30, (2 / 7) * 1 + (5 / 7) * 3])
    # P2 only has a qualified scored year in 2023.
    np.testing.assert_allclose(vector("P2"), [5.0, 6.0])


def test_builder_records_ties_and_orders_with_judge_criteria(standard_sheets, monkeypatch):
    def constant_topsis(self, weight_vector, scores_df, criteria_types=None):
        return pd.DataFrame({
            "ID": scores_df["ID"].astype(str),
            "TOPSIS_Score": 0.6,
            "TOPSIS_Rank": 1,
        })

    monkeypatch.setattr(TOPSISSolver, "solve", constant_topsis)
    instance = build_matching_instance(
        standard_sheets, 2023, "TOPSIS", industry="Automotive", weight_source="crisp_ahp"
    )
    diagnostics = instance.tie_diagnostics
    assert diagnostics.buyer_tied_groups == len(instance.buyers) == 5
    assert diagnostics.supplier_tied_groups == len(instance.suppliers) == 15
    assert len(diagnostics.groups) == 20
    assert diagnostics.entity_id_fallbacks == 0

    criteria, types = _supplier_criteria(standard_sheets)
    directions = {name: types[name] for name in criteria}
    raw = standard_sheets["Supplier_Ratings"]
    pivots = {
        year: raw[raw["year"] == year].pivot(index="entity_id", columns="criterion", values="raw_value")
        for year in instance.scored_years
    }

    def raw_vector(supplier: str) -> np.ndarray:
        values = sum(
            weight * pivots[year].loc[supplier, list(criteria)].to_numpy(dtype=float)
            for year, weight in zip(instance.scored_years, instance.year_weights)
        )
        return values

    group = next(
        g for g in diagnostics.groups
        if g.judge_side == "buyer" and g.judge_id == "BUY-00001"
    )
    assert group.criteria_order == criterion_priority(
        criteria,
        standard_sheets["AHP_Weights_Avg"].set_index(["company_id", "year"])
        .loc[("BUY-00001", 2023)]
        .set_index("criterion")["avg_ahp_weight"]
        .to_dict(),
    )
    # Verify vectors are stored in the same order as criteria_order.
    for partner, stored in zip(group.resolved_order, group.criteria_vectors):
        expected = raw_vector(partner)
        index = [criteria.index(name) for name in group.criteria_order]
        np.testing.assert_allclose(stored, expected[index], atol=1e-12)

    priority = [criteria.index(name) for name in group.criteria_order]

    def key(partner: str):
        values = np.round(raw_vector(partner)[priority], 12)
        return tuple(-value if directions[name] == "benefit" else value for value, name in zip(values, group.criteria_order))

    expected_order = tuple(sorted(group.tied_partners, key=lambda partner: (key(partner), partner)))
    assert group.resolved_order == expected_order
    b_index = instance.buyers.index("BUY-00001")
    assert tuple(instance.suppliers[s] for s in instance.buyer_order[b_index]) == expected_order


def test_frozen_instance_helpers_and_validation(standard_sheets, automotive_instance):
    instance = automotive_instance
    with pytest.raises(FrozenInstanceError):
        instance.omega = 0.2  # type: ignore[misc]
    with pytest.raises(ValueError):
        instance.u[0, 0] = 0.5  # read-only array
    with pytest.raises(ValueError):
        instance.acceptable[0, 0] = False

    b_index = 0
    order = instance.buyer_order[b_index]
    assert instance.strictly_preferred_suppliers(b_index, order[0]) == ()
    assert instance.strictly_preferred_suppliers(b_index, order[1]) == (order[0],)
    s_index = 0
    supplier_order = instance.supplier_order[s_index]
    assert instance.strictly_preferred_buyers(s_index, supplier_order[0]) == ()
    assert instance.strictly_preferred_buyers(s_index, supplier_order[-1]) == tuple(supplier_order[:-1])
    out_b, out_s = next((b, s) for b in range(len(instance.buyers)) for s in range(len(instance.suppliers)) if not instance.acceptable[b, s])
    assert instance.buyer_rank[out_b, out_s] == -1
    assert instance.supplier_rank[out_b, out_s] == -1
    assert instance.strictly_preferred_suppliers(out_b, out_s) == ()
    assert instance.strictly_preferred_buyers(out_s, out_b) == ()

    bad_u = np.array(instance.u, copy=True)
    acceptable_cells = np.argwhere(instance.acceptable)
    first_b, first_s = int(acceptable_cells[0][0]), int(acceptable_cells[0][1])
    bad_u[first_b, first_s] = 0.0
    with pytest.raises(ValueError, match="above 0"):
        replace(instance, u=bad_u)
    bad_u[first_b, first_s] = 1.1
    with pytest.raises(ValueError, match="at most 1"):
        replace(instance, u=bad_u)
    outside_u = np.array(instance.u, copy=True)
    outside_u[out_b, out_s] = 0.1
    with pytest.raises(ValueError, match="outside the acceptable pairs"):
        replace(instance, u=outside_u)
    with pytest.raises(ValueError, match="sum to 1"):
        replace(instance, year_weights=(0.5, 0.5, 0.5))
    with pytest.raises(ValueError, match="scored_years"):
        replace(instance, scored_years=(2021, 2022))
    with pytest.raises(ValueError, match="method must be one of"):
        replace(instance, method="BAD")
    with pytest.raises(ValueError, match="omega"):
        replace(instance, omega=1.5)
    with pytest.raises(ValueError, match="vikor_v"):
        replace(instance, vikor_v=-0.1)
    with pytest.raises(ValueError, match="score_floor"):
        replace(instance, score_floor=0.0)
    with pytest.raises(ValueError, match="whole number"):
        replace(instance, q_b=(0, 0, 0, 0, -1))
    with pytest.raises(ValueError, match="boolean matrix"):
        replace(instance, acceptable=instance.acceptable.astype(int))
    bad_order = list(instance.buyer_order)
    bad_order[0] = tuple(bad_order[0][1:])
    with pytest.raises(ValueError, match="buyer_order"):
        replace(instance, buyer_order=tuple(bad_order))
    with pytest.raises(ValueError, match="boolean matrix"):
        replace(instance, acceptable=np.zeros((2, 2), dtype=bool))
    with pytest.raises(ValueError, match="tie_diagnostics"):
        replace(instance, tie_diagnostics="bad")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="buyers|buyer"):
        replace(instance, buyers=("BUY-00001", "BUY-00001", "BUY-00003", "BUY-00004", "BUY-00005"))


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"n_years": 0}, "n_years must be a whole number from 1 to 3"),
        ({"n_years": 4}, "n_years must be a whole number from 1 to 3"),
        ({"year_weights": (1.0, 1.0)}, "Give one year weight"),
        ({"year_weights": (0.0, 0.0, 0.0)}, "not all 0"),
        ({"year_weights": (-0.1, 0.6, 0.5)}, "at least 0"),
        ({"year_weights": (np.nan, 0.5, 0.5)}, "finite"),
        ({"vikor_v": -0.1}, "vikor_v must be between 0 and 1"),
        ({"vikor_v": 1.1}, "vikor_v must be between 0 and 1"),
        ({"omega": 1.5}, "omega must be between 0 and 1"),
        ({"score_floor": 0.0}, "score_floor must be above 0"),
        ({"score_floor": 1.5}, "score_floor must be above 0"),
        ({"weight_source": "bad"}, "weight_source must be"),
        ({"min_degree": 1}, "min_degree must be a whole number of at least 2"),
        ({"year": 2019}, "needs data for"),
        ({"year": 2023.5}, "year must be a whole number"),
        ({"industry": "Packaging"}, "no qualified buyers"),
        ({"method": "BAD"}, "method must be one of"),
        ({"methods": ("TOPSIS", "BAD")}, "methods must be a non-empty subset"),
        ({"methods": ()}, "methods must be a non-empty subset"),
    ],
)
def test_builder_refuses_invalid_settings(standard_sheets, kwargs, message):
    if "method" in kwargs:
        args = dict(kwargs)
        method = args.pop("method")
        with pytest.raises(ValueError, match=message):
            build_matching_instance(standard_sheets, 2023, method, industry="Automotive", **args)
    elif "methods" in kwargs:
        args = dict(kwargs)
        methods = args.pop("methods")
        with pytest.raises(ValueError, match=message):
            build_matching_instances(standard_sheets, 2023, methods, industry="Automotive", **args)
    else:
        args = {"industry": "Automotive", **kwargs}
        year_value = args.pop("year", 2023)
        with pytest.raises(ValueError, match=message):
            build_matching_instance(standard_sheets, year_value, "TOPSIS", **args)
