"""
Workbook documentation sheets: Validation, Change_Log and Metadata.

Every Validation result is computed from the generated sheets themselves; nothing is
written as PASS without checking it. The AHP checks rebuild each matrix from
AHP_Pairwise and recompute it here, independently of the generator's own path.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config

RECIPROCAL_TOL = 5e-4      # 4-decimal reciprocals: |a_ij * a_ji - 1| <= 9 * 5e-5
SUM_TOL = 1e-3             # 9 weights rounded to 4 decimals
EPS = 1e-9


def _check(name: str, ok: bool, detail: str | None = None) -> dict:
    return {"check": name, "result": "PASS" if bool(ok) else "FAIL", "detail": detail}


def _criteria_types() -> dict[str, str]:
    return {c["name"]: c["type"] for c in config.SUPPLIER_CRITERIA + config.BUYER_CRITERIA}


def _gated_criteria() -> set[str]:
    return {g["linked_criterion"] for g in config.SUPPLIER_GATES + config.BUYER_GATES}


def _cr_band(cr: float) -> str:
    for band, (_, hi) in config.CR_BANDS.items():
        if cr <= hi:
            return band
    return "strongly_inconsistent"


def _saaty_values() -> np.ndarray:
    return np.array(sorted({float(k) for k in range(1, 10)} | {round(1.0 / k, 4) for k in range(2, 10)}))


def rebuild_ahp(pairwise: pd.DataFrame, weights: pd.DataFrame) -> pd.DataFrame:
    """
    Rebuild every matrix from AHP_Pairwise (values exactly as stored) and recompute the
    principal eigenvector, lambda_max, CI and CR. One row per expert-year with the max
    deviations from the stored AHP_Weights values.
    """
    pw_groups = dict(tuple(pairwise.groupby(["expert_id", "year"], sort=False)))
    rows = []
    for key, w_sub in weights.groupby(["expert_id", "year"], sort=False):
        crit = list(w_sub["criterion"])
        idx = {c: i for i, c in enumerate(crit)}
        n = len(crit)
        p_sub = pw_groups[key]
        A = np.full((n, n), np.nan)
        for r in p_sub.itertuples(index=False):
            A[idx[r.criterion_i], idx[r.criterion_j]] = r.comparison_value
        evals, evecs = np.linalg.eig(A)
        k = int(np.argmax(np.real(evals)))
        lam = float(np.real(evals[k]))
        w = np.real(evecs[:, k])
        w = w / w.sum()
        ci = max(0.0, (lam - n) / (n - 1))
        ri = config.SAATY_RI.get(n, 1.45)
        cr = max(0.0, ci / ri)
        first = w_sub.iloc[0]
        upper = A[np.triu_indices(n, 1)]
        lower = A.T[np.triu_indices(n, 1)]
        rows.append({
            "expert_id": key[0], "year": key[1], "n_cells": len(p_sub),
            "complete": not np.isnan(A).any(),
            "diag_ok": bool(np.all(np.diag(A) == 1.0)),
            "recip_dev": float(np.max(np.abs(upper * lower - 1.0))),
            "weight_dev": float(np.max(np.abs(np.round(w, 4) - w_sub["ahp_weight"].to_numpy(float)))),
            "lambda_dev": abs(round(lam, 4) - first["lambda_max"]),
            "ci_dev": abs(round(ci, 4) - first["CI"]),
            "cr_dev": abs(round(cr, 4) - first["CR"]),
            "cr_raw_dev": abs(cr - first["CR"]),
            "cr": cr,
        })
    return pd.DataFrame(rows)


def build_validation(sheets: dict[str, pd.DataFrame], start_year: int, end_year: int) -> pd.DataFrame:
    sup, buy = sheets["Suppliers"], sheets["Buyers"]
    sr, br = sheets["Supplier_Ratings"], sheets["Buyer_Ratings"]
    ev = sheets["Events_Log"]
    dw, pw, aw = sheets["Direct_Weights"], sheets["AHP_Pairwise"], sheets["AHP_Weights"]
    rel = sheets["Relationships"]
    sbv, bbv = sheets["Supplier_Business_Vars"], sheets["Buyer_Business_Vars"]

    entities = pd.concat([sup, buy], ignore_index=True)
    ratings = pd.concat([sr, br], ignore_index=True)
    ctypes = _criteria_types()
    gated = _gated_criteria()
    checks = []

    # 0 Duplicate IDs
    ok = entities["entity_id"].is_unique and rel["relationship_id"].is_unique
    checks.append(_check("Duplicate entity / relationship IDs", ok))

    # 1 creation_year + years_in_operation
    ok = (entities["creation_year"] + entities["years_in_operation"] == start_year).all()
    checks.append(_check(f"creation_year + years_in_operation consistent (={start_year} reference)", ok))

    # 2 Raw range
    raw = ratings["raw_value"].astype(float)
    ok = raw.between(config.SCORE_MIN, config.SCORE_MAX).all()
    checks.append(_check("Raw values within 1.0-10.0", ok, f"min {raw.min():.2f}, max {raw.max():.2f}"))

    # 3 Normalized formula
    span = config.SCORE_MAX - config.SCORE_MIN
    is_cost = ratings["criterion"].map(ctypes).eq("cost")
    expected = np.where(is_cost, (config.SCORE_MAX - raw) / span, (raw - config.SCORE_MIN) / span).round(4)
    ok = np.allclose(ratings["normalized_rating"].astype(float), expected, atol=EPS, rtol=0)
    checks.append(_check("Normalized rating formula (benefit & cost inversion)", ok))

    # 4 Gate status
    is_gated = ratings["criterion"].isin(gated)
    exp_gate = np.where(raw < config.GATE_PASS_THRESHOLD, "fail", "pass")
    ok = (ratings.loc[is_gated, "gate_status"] == exp_gate[is_gated.to_numpy()]).all() \
        and ratings.loc[~is_gated, "gate_status"].isna().all()
    checks.append(_check("Gate status = fail exactly when raw < 4.0 (gated criteria only)", ok))

    # 5 is_qualified
    fails = ratings["gate_status"].eq("fail")
    ey = ratings.assign(_fail=fails).groupby(["entity_id", "year"])
    per_ey = ey.agg(q_n=("is_qualified", "nunique"), q=("is_qualified", "first"), f=("_fail", "any"))
    ok = (per_ey["q_n"] == 1).all() and (per_ey["q"].astype(bool) == ~per_ey["f"]).all()
    n_disq = int((~per_ey["q"].astype(bool)).sum())
    checks.append(_check("is_qualified = no failed gate, identical across all criteria rows of an entity-year",
                         ok, f"{n_disq} entity-years disqualified"))

    # 6 Year-over-year jumps
    srt = ratings.sort_values(["entity_id", "criterion", "year"])
    jump = srt.groupby(["entity_id", "criterion"])["raw_value"].diff().abs()
    max_jump = float(jump.max()) if jump.notna().any() else 0.0
    checks.append(_check("Year-over-year rating jumps <= 3 points",
                         max_jump <= config.MAX_YOY_RATING_CHANGE + EPS, f"max {max_jump:.2f}"))

    # 7 Rating completeness
    ok = True
    counts = ratings.groupby(["entity_id", "year"])["criterion"].nunique()
    rows_per = ratings.groupby(["entity_id", "year"]).size()
    for e in entities.itertuples(index=False):
        first = max(start_year, int(e.creation_year))
        last = end_year if pd.isna(e.deactivation_year) else int(e.deactivation_year)
        exp_years = list(range(first, last + 1))
        got = sorted(rows_per.loc[e.entity_id].index) if e.entity_id in rows_per.index.get_level_values(0) else []
        if got != exp_years or not (rows_per.loc[e.entity_id] == 9).all() or not (counts.loc[e.entity_id] == 9).all():
            ok = False
            break
    checks.append(_check("Rating completeness (9 criteria x active years)", ok))

    # 8 Scenario IDs
    ind = ratings["entity_id"].map(entities.set_index("entity_id")["industry"])
    exp_scn = "SCN-" + ratings["year"].astype(str) + "-" + ind.str[:3].str.upper()
    checks.append(_check("Scenario ID matches entity industry and year", (ratings["scenario_id"] == exp_scn).all()))

    # 9 Event criteria by entity type and event-type map
    is_sup_ev = ev["entity_id"].str.startswith("SUP")
    ok_sup = [c in config.SUPPLIER_EVENT_CRITERIA[t] for t, c in
              zip(ev.loc[is_sup_ev, "event_type"], ev.loc[is_sup_ev, "affected_criterion"])]
    ok_buy = [c in config.BUYER_EVENT_CRITERIA[t] for t, c in
              zip(ev.loc[~is_sup_ev, "event_type"], ev.loc[~is_sup_ev, "affected_criterion"])]
    checks.append(_check("Events use criteria of the correct entity type", all(ok_sup) and all(ok_buy),
                         f"{len(ev)} events, all from the event-type map"))

    # 10 Event signs (+ raw_value_shift inversion for cost, original == impact)
    harm = ev["event_type"].isin(config.HARM_EVENTS)
    bene = ev["event_type"].isin(config.BENE_EVENTS)
    ev_cost = ev["affected_criterion"].map(ctypes).eq("cost")
    exp_shift = np.where(ev_cost, -ev["impact_magnitude"], ev["impact_magnitude"])
    ok = (ev.loc[harm, "impact_magnitude"] <= 0).all() and (ev.loc[bene, "impact_magnitude"] >= 0).all() \
        and np.allclose(ev["raw_value_shift"], exp_shift, atol=EPS) \
        and np.allclose(ev["impact_magnitude_original"], ev["impact_magnitude"], atol=EPS)
    checks.append(_check("Harmful events <= 0 impact, beneficial events >= 0 impact", ok,
                         f"{int(harm.sum())} harmful, {int(bene.sum())} beneficial"))

    # 11 No events after deactivation
    deact = ev["entity_id"].map(entities.set_index("entity_id")["deactivation_year"])
    ok = (deact.isna() | (ev["year"] <= deact)).all()
    checks.append(_check("No events after supplier deactivation", ok))

    # 12 Orphans
    ids = set(entities["entity_id"])
    ok = set(ratings["entity_id"]) <= ids and set(ev["entity_id"]) <= ids \
        and set(sbv["entity_id"]) <= set(sup["entity_id"]) and set(bbv["entity_id"]) <= set(buy["entity_id"]) \
        and set(rel["buyer_id"]) <= set(buy["entity_id"]) and set(rel["supplier_id"]) <= set(sup["entity_id"])
    checks.append(_check("Orphan check (ratings, events, relationships, business vars)", ok))

    # 13-18 AHP matrices, rebuilt from AHP_Pairwise
    rb = rebuild_ahp(pw, aw)
    checks.append(_check("AHP matrices reciprocal (a_ij x a_ji = 1)",
                         rb["complete"].all() and (rb["recip_dev"] <= RECIPROCAL_TOL).all(),
                         f"max |a_ij*a_ji - 1| = {rb['recip_dev'].max():.5f} (4-decimal reciprocals)"))
    checks.append(_check("AHP diagonal = 1", rb["diag_ok"].all()))
    vals = pw["comparison_value"].astype(float).to_numpy()
    on_scale = np.isclose(vals[:, None], _saaty_values()[None, :], atol=EPS, rtol=0).any(axis=1)
    checks.append(_check("AHP values on Saaty scale (1-9 and reciprocals)", on_scale.all() and (rb["n_cells"] == 81).all()))
    ok = (rb[["weight_dev", "lambda_dev", "ci_dev", "cr_dev"]] <= 5e-5 + EPS).all().all()
    checks.append(_check("Stored CR equals CR recomputed from the pairwise matrix", ok,
                         f"max abs diff {rb['cr_raw_dev'].max():.5f}"))

    per_m = aw.groupby(["expert_id", "year"], sort=False).first()
    max_cr = float(per_m["CR"].max())
    checks.append(_check("Every accepted AHP matrix has CR <= 0.10",
                         max_cr <= config.CR_THRESHOLD and (per_m["consistency_status"] == "consistent").all(),
                         f"max CR {max_cr:.4f}"))

    const = aw.groupby(["expert_id", "year"])[
        ["CR", "original_cr", "final_cr", "repaired", "repair_iterations", "target_band", "final_band"]
    ].nunique().max().max() == 1
    rep = per_m["repaired"].astype(bool)
    ok = const and (rep == (per_m["original_cr"] > config.CR_THRESHOLD)).all() \
        and (rep == (per_m["repair_iterations"] > 0)).all() \
        and (per_m["final_cr"] == per_m["CR"]).all() \
        and (per_m["final_band"] == per_m["final_cr"].map(_cr_band)).all()
    checks.append(_check("Repair bookkeeping (original_cr > 0.10 <=> repaired, iterations stored)", ok,
                         f"{int(rep.sum())} matrices repaired"))

    # 19 Weight sums
    s_dir = dw.groupby(["expert_id", "year"])["normalized_weight"].sum()
    s_ahp = aw.groupby(["expert_id", "year"])["ahp_weight"].sum()
    ok = ((s_dir - 1).abs() <= SUM_TOL).all() and ((s_ahp - 1).abs() <= SUM_TOL).all()
    checks.append(_check("Direct and AHP weights each sum to 1.0 per expert-year", ok))

    # 20 Interpretation labels
    ok = (dw["interpretation"] == dw["direct_weight"].map(config.get_weight_interpretation)).all()
    checks.append(_check("Direct weight interpretation labels follow 1-10 scale", ok))

    # 21 Coverage
    roles = {"supplier": set(config.SUPPLIER_EVAL_ROLE_NAMES), "buyer": set(config.BUYER_EVAL_ROLE_NAMES)}
    cov = dw.groupby(["scenario_id", "entity_type"])["role"].agg(set)
    n_scn = len(config.INDUSTRY_NAMES) * (end_year - start_year + 1)
    ok = len(cov) == n_scn * 2 and all(cov[k] == roles[k[1]] for k in cov.index)
    checks.append(_check(f"Weighting coverage: all {n_scn} scenarios x 2 entity types x 5 roles", ok,
                         f"{len(cov)} scenario/entity-type combinations"))

    # 22 Scenario IDs exist in ratings
    missing = set(dw["scenario_id"]) - set(ratings["scenario_id"])
    checks.append(_check("Weight scenario IDs exist in rating scenarios", not missing,
                         f"missing: {sorted(missing)}" if missing else None))

    # 23 Industry differences
    ok = True
    for et, grp in dw.groupby("entity_type"):
        prof = grp.groupby(["industry", "criterion"])["normalized_weight"].mean().unstack()
        diffs = [np.abs(prof.iloc[a] - prof.iloc[b]).max()
                 for a in range(len(prof)) for b in range(a + 1, len(prof))]
        ok = ok and min(diffs) > 0.001
    checks.append(_check("Direct weights differ between industries (not one copied vector)", ok))

    # 24-32 Relationships
    start = pd.to_datetime(rel["start_date"])
    end = pd.to_datetime(rel["end_date"])
    term = rel["relationship_status"].eq("Terminated")
    checks.append(_check("Terminated <=> end_date present", (term == end.notna()).all()))

    dur = (end - start).dt.days
    horizon = pd.Timestamp(end_year, 12, 31)
    ok = (dur[term] >= config.MIN_RELATIONSHIP_DAYS).all() and (end[term] <= horizon).all()
    checks.append(_check(f"end_date >= start_date + {config.MIN_RELATIONSHIP_DAYS} days, within horizon ({horizon.date()})",
                         ok, f"min duration {int(dur.min())} days" if term.any() else None))

    by_year = start.dt.year.value_counts().reindex(range(start_year, end_year + 1), fill_value=0)
    share = by_year / max(1, len(rel))
    ok = 0.25 <= share.iloc[0] <= 0.40 and (share.iloc[1:] >= 0.05).all()
    checks.append(_check(f"Start dates spread over {start_year}-{end_year}", ok,
                         str({str(y): int(c) for y, c in by_year.items()})))

    inactive = sup[sup["active_status"] == "Inactive"].set_index("entity_id")["deactivation_year"]
    r_in = rel[rel["supplier_id"].isin(inactive.index)]
    limit = pd.to_datetime(r_in["supplier_id"].map(inactive).astype(int).astype(str) + "-12-31")
    ok = r_in["relationship_status"].eq("Terminated").all() and r_in["relationship_quality"].eq("Terminated").all() \
        and (pd.to_datetime(r_in["end_date"]) <= limit).all()
    checks.append(_check("Inactive suppliers: all relationships Terminated, end on/before deactivation year-end",
                         ok, f"{len(r_in)} relationships of {len(inactive)} inactive suppliers"))

    ok = (rel["buyer_id"] != rel["supplier_id"]).all() and not rel.duplicated(["buyer_id", "supplier_id"]).any()
    checks.append(_check("No self-reference / duplicate buyer-supplier pairs", ok))

    last = ratings[ratings["year"] == end_year]
    disq = set(last.loc[~last["is_qualified"].astype(bool), "entity_id"])
    active = rel["relationship_status"].eq("Active")
    ok = not (active & (rel["buyer_id"].isin(disq) | rel["supplier_id"].isin(disq))).any()
    checks.append(_check(f"No Active relationship with a counterparty disqualified in {end_year}", ok))

    ratio = rel["actual_lead_time"] / rel["agreed_lead_time"]
    dp = rel["delivery_performance"]
    corr = float(ratio.corr(dp))
    ok = corr <= -0.7 and (dp[ratio <= 1.0] >= 4.0).all() and (dp[ratio > 1.3] <= 4.5).all()
    checks.append(_check("Delivery performance consistent with lead times", ok,
                         f"corr(ratio, delivery_performance) = {corr:.2f}"))

    exc = rel["relationship_quality"].eq("Excellent")
    checks.append(_check("Excellent relationships have <= 2 disputes", (rel.loc[exc, "dispute_count"] <= 2).all()))

    pairs = {"Active": {"Acceptable", "Excellent"}, "Under Review": {"Weak"}, "Terminated": {"Failed", "Terminated"}}
    ok = all(q in pairs.get(s, set()) for s, q in zip(rel["relationship_status"], rel["relationship_quality"]))
    checks.append(_check("Status/quality pairing (Active=Acceptable/Excellent, Under Review=Weak, Terminated=Failed/Terminated)", ok))

    # 33 Region taxonomy
    country_region = {c: r for r, cs in config.REGIONS.items() for c in cs}
    ok = (entities["region"] == entities["country"].map(country_region)).all() \
        and entities.loc[entities["country"] == "Egypt", "region"].eq("Africa").all()
    checks.append(_check("Region taxonomy: Egypt mapped to Africa", ok,
                         f"{int(entities['country'].eq('Egypt').sum())} Egypt entities"))

    # 34 Deactivation year
    ok = (sup["deactivation_year"].notna() == sup["active_status"].eq("Inactive")).all() \
        and buy["active_status"].eq("Active").all() and buy["deactivation_year"].isna().all()
    checks.append(_check("Deactivation year only for inactive suppliers", ok,
                         f"{int(sup['deactivation_year'].notna().sum())} inactive suppliers"))

    # 35 Business vars follow ratings
    def _rho(bv: pd.DataFrame, col: str, rating: pd.DataFrame, crit: str) -> float:
        r = rating[rating["criterion"] == crit][["entity_id", "year", "raw_value"]]
        m = bv.merge(r, on=["entity_id", "year"])
        return float(m[col].rank().corr(m["raw_value"].rank()))
    rho_q = _rho(sbv, "defect_rate", sr, "Quality Performance")
    rho_p = _rho(bbv, "payment_delay_days", br, "Payment Performance")
    checks.append(_check("Business vars follow ratings (defect_rate falls as Quality rises; delay rises as Payment falls)",
                         rho_q < -0.5 and rho_p < -0.5, f"Spearman {rho_q:.2f} / {rho_p:.2f}"))

    # 36 Business vars rows and ranges
    def _keys(df: pd.DataFrame) -> set:
        return set(zip(df["entity_id"], df["year"]))
    ok = _keys(sbv) == _keys(sr) and _keys(bbv) == _keys(br) \
        and not sbv.duplicated(["entity_id", "year"]).any() and not bbv.duplicated(["entity_id", "year"]).any()
    unit = ["defect_rate", "first_pass_yield", "on_time_delivery_rate", "capacity_utilization", "cost_variability"]
    pct = ["financial_risk_score", "flexibility_score", "ESG_compliance", "HSE_compliance"]
    ok = ok and all(sbv[c].between(0, 1).all() for c in unit) and all(sbv[c].between(0, 100).all() for c in pct) \
        and sbv["ERP_integration_level"].between(0, 4).all() \
        and (sbv["years_experience"] == sbv["year"] - sbv["entity_id"].map(sup.set_index("entity_id")["creation_year"])).all()
    ok = ok and all(bbv[c].between(0, 1).all() for c in ["forecast_accuracy", "forecast_error", "overdue_ratio"]) \
        and np.allclose(bbv["forecast_accuracy"] + bbv["forecast_error"], 1.0, atol=1e-6) \
        and bbv["financial_risk_score"].between(0, 100).all() and bbv["reputation_score"].between(0, 100).all() \
        and bbv["ERP_integration_level"].between(0, 4).all() and (bbv["payment_delay_days"] >= 0).all()
    checks.append(_check("Business vars: rows per entity-year match ratings; ranges valid", ok,
                         f"{len(sbv)} supplier + {len(bbv)} buyer rows"))

    return pd.DataFrame(checks, columns=["check", "result", "detail"])


def build_change_log(sheets: dict[str, pd.DataFrame], stats: dict[str, int],
                     start_year: int, end_year: int) -> pd.DataFrame:
    sup = sheets["Suppliers"]
    sr, br = sheets["Supplier_Ratings"], sheets["Buyer_Ratings"]
    ev, rel = sheets["Events_Log"], sheets["Relationships"]
    aw = sheets["AHP_Weights"]
    entities = pd.concat([sup, sheets["Buyers"]], ignore_index=True)
    per_m = aw.groupby(["expert_id", "year"]).first()
    inactive = sup[sup["active_status"] == "Inactive"]
    term = rel["relationship_status"].eq("Terminated")
    n_events_rows = len(ev.drop_duplicates(["entity_id", "year", "affected_criterion"]))
    deact_list = ", ".join(f"{r.entity_id}={int(r.deactivation_year)}" for r in inactive.itertuples())

    rows = [
        ("#1", "Relationships", "End date before start date",
         f"Every Terminated end_date is >= {config.MIN_RELATIONSHIP_DAYS} days after start_date and within the data horizon ({end_year}-12-31)",
         int(term.sum())),
        ("#2", "Events_Log", "Harmful events (quality incident, regulatory penalty, supply disruption, financial downturn) with positive impact",
         "Harmful events always have impact_magnitude <= 0 (impact_magnitude = effect on criterion PERFORMANCE)",
         int(ev["event_type"].isin(config.HARM_EVENTS).sum())),
        ("#2/#3", "Supplier_Ratings/Buyer_Ratings", "Ratings had been generated with the wrong-signed event effects (and Cost raw shifted the wrong way)",
         "Each event's raw_value_shift (impact inverted for cost) is added to the affected criterion in the event year and decays through persistence; raw_value clipped to 1-10; normalized_rating computed from the final raw value",
         n_events_rows),
        ("#3", "Events_Log", "Beneficial events (market/capacity expansion, technology upgrade, new certification) with negative impact",
         "Beneficial events always have impact_magnitude >= 0",
         int(ev["event_type"].isin(config.BENE_EVENTS).sum())),
        ("#4", "Supplier_Ratings", "Gate = fail but is_qualified = True; values just above 4.0 flagged fail",
         "gate_status computed on the yearly raw value: fail exactly when raw < 4.0; is_qualified = no failed gate in that entity-year, identical on all 9 criteria rows",
         int(sr["gate_status"].eq("fail").sum())),
        ("#5", "Buyer_Ratings", "Gate = fail but is_qualified = True; values just above 4.0 flagged fail",
         "Same rule as #4 applied to buyers", int(br["gate_status"].eq("fail").sum())),
        ("#6", "Relationships", "Inactive suppliers had Active and Under Review relationships",
         "All relationships of an inactive supplier are Terminated (quality = Terminated), end_date on or before the supplier deactivation year-end",
         stats.get("inactive_terminated")),
        ("#7", "AHP_Weights", "Matrices with CR > 0.10 were kept",
         "Each matrix is generated aimed at a target band (80% highly consistent, 15% acceptable, 5% moderately inconsistent); any matrix with CR > 0.10 is repaired step by step (repaired, repair_iterations, original_cr, final_cr stored); final CR <= 0.10 for all matrices",
         int(per_m["repaired"].astype(bool).sum())),
        ("#8", "Relationships", f"All relationships started in {start_year}",
         f"start_date spread over {start_year}-{end_year} (about {config.FIRST_YEAR_START_SHARE:.0%} in {start_year}, the rest evenly over later years) to simulate network growth",
         len(rel)),
        ("#9", "Direct_Weights/AHP_Pairwise/AHP_Weights", "Expert weighting existed for only a few scenarios",
         f"Full coverage: {len(config.INDUSTRY_NAMES)} industries x 2 entity types x 5 roles x {end_year - start_year + 1} years; scenario ids match the rating scenarios SCN-YYYY-XXX",
         len(per_m)),
        ("#10", "Relationships", "delivery_performance contradicted lead times",
         "delivery_performance is a function of actual/agreed lead time with hard limits (on-time or early >= 4.0, more than 30% late <= 4.5)",
         len(rel)),
        ("#11", "Suppliers", "Egypt mapped to Middle East (other African countries are Africa)",
         "region taken from the country taxonomy; Egypt is in Africa",
         int(entities["country"].eq("Egypt").sum())),
        ("#12", "Relationships", "Excellent relationships with more than 2 disputes",
         "dispute_count capped at 2 for all Excellent relationships", stats.get("excellent_disputes_capped")),
        ("#13", "Suppliers/Buyers", "No deactivation year for inactive suppliers",
         "deactivation_year column (last year of operation); blank for active entities; buyers always Active",
         len(inactive)),
        ("#13", "Supplier_Ratings/Events_Log", "Inactive suppliers had full ratings (and events) with no deactivation year",
         f"Ratings and events are only generated up to the deactivation year ({deact_list or 'none'})" , None),
        ("extra", "Events_Log", "Event type affected an illogical criterion (e.g. quality incident hitting Flexibility)",
         "Event type drawn first; affected criterion drawn only from the event-type to criterion map", len(ev)),
        ("extra", "Relationships", f"Active relationships with a counterparty that fails a qualification gate in {end_year}",
         "Set to Under Review / Weak (risk Medium)", stats.get("disqualified_under_review")),
        ("extra", "Supplier_Business_Vars / Buyer_Business_Vars", "Only final scores existed, not the underlying business variables",
         "Yearly raw business variables for every supplier and buyer entity-year with ratings, tied to the ratings (incl. first_pass_yield, years_experience, forecast_error)",
         len(sheets["Supplier_Business_Vars"]) + len(sheets["Buyer_Business_Vars"])),
    ]
    df = pd.DataFrame(rows, columns=["audit_item", "sheet", "problem", "fix_applied", "rows_affected"])
    df["rows_affected"] = df["rows_affected"].astype("Int64")
    return df


def build_metadata(sheets: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = [
        {"Table": name, "Description": config.SHEET_DESCRIPTIONS[name],
         "Rows": len(sheets) if name == "Metadata" else len(df)}
        for name, df in sheets.items()
    ]
    return pd.DataFrame(rows, columns=["Table", "Description", "Rows"])
