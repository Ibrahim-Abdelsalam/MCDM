"""Matching inputs built from the generated workbook: pair scores u and v, and terminated pairs."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.core import data_generator as dg
from app.core.matching import qualified_companies, yearly_scores
from app.core.matching.scores import MIN_COMPANIES

STREAM = 11               # the stream number the project plan reserves for matching
TERMINATED_RATE = 0.05    # assumption: share of same-industry pairs that have ended
ASSUMPTIONS = {
    "ranking_method": "TOPSIS, ratings of the matching year only",
    "weights": "AHP weights of each company's own expert, as on Partner Rankings",
    "scope": "same-industry pairs only",
    "capacities": "default 2 per buyer and 2 per supplier from Matching_Capacities, editable per company or uniformly on Gurobi Matching",
    "terminated_rate": TERMINATED_RATE,
}


def _terminated_pairs(seed: int, buyers: pd.DataFrame, suppliers: pd.DataFrame) -> list[dict]:
    """Drawn for every industry, so choosing one industry does not change its pairs."""
    rng = np.random.default_rng(np.random.SeedSequence([seed, STREAM]))
    ended = []
    for industry, group in buyers.groupby("industry"):
        possible = [(b, s) for b in group.entity_id for s in suppliers[suppliers.industry == industry].entity_id]
        if not possible:
            continue
        for i in sorted(rng.choice(len(possible), size=max(1, round(TERMINATED_RATE * len(possible))), replace=False)):
            ended.append({"industry": industry, "buyer_id": possible[i][0], "supplier_id": possible[i][1],
                          "end_year": int(rng.integers(dg.YEARS[0], dg.YEARS[-1] + 1))})
    return ended


def build_inputs(sheets: dict[str, pd.DataFrame], seed: int, year: int, industry: str | None = None) -> dict:
    """Everything the model needs, as plain lists that can be stored with the run."""
    if year not in dg.YEARS:
        raise ValueError(f"Year must be from {dg.YEARS[0]} to {dg.YEARS[-1]} (got {year}).")
    known = sorted(set(sheets["Buyers"].industry))
    if industry and industry not in known:
        raise ValueError(f"Unknown industry {industry!r}. Choose one of: {', '.join(known)}.")
    scope = [industry] if industry else known

    cap_df = sheets.get("Matching_Capacities")
    if cap_df is not None:
        capacity_of = {r.entity_id: int(r.capacity) for r in cap_df[["entity_id", "capacity"]].itertuples(index=False)}
    else:
        capacity_of = {
            r.entity_id: int(dg.DEFAULT_CAPACITY)
            for table in ("Buyers", "Suppliers")
            for r in sheets[table][["entity_id"]].itertuples(index=False)
        }

    companies, qualified = {"buyer": [], "supplier": []}, {}
    for name in scope:
        found = qualified_companies(sheets, name, [year])
        qualified[name] = {side: set(found[side, year]) for side in companies}
        for side, table in (("buyer", "Buyers"), ("supplier", "Suppliers")):
            frame = sheets[table][["entity_id", "industry", "country", "company_size"]]
            frame = frame[frame.industry == name]
            caps = [int(capacity_of.get(eid, dg.DEFAULT_CAPACITY)) for eid in frame.entity_id]
            companies[side] += frame.assign(
                qualified=frame.entity_id.isin(qualified[name][side]),
                capacity=caps,
            ).to_dict("records")

    skipped = [i for i in scope if min(map(len, qualified[i].values())) < MIN_COMPANIES]   # a ranking compares at least two
    if len(skipped) == len(scope):
        raise ValueError(f"TOPSIS needs at least {MIN_COMPANIES} qualified buyers and {MIN_COMPANIES} qualified suppliers in {', '.join(scope)} in {year}.")

    ended = _terminated_pairs(seed, sheets["Buyers"], sheets["Suppliers"])
    barred = {(t["buyer_id"], t["supplier_id"]) for t in ended if t["end_year"] <= year}
    pairs = []
    for name in scope:
        if name in skipped:
            continue
        market = yearly_scores(sheets, year, name, n_years=1, weight_source="crisp_ahp")
        u, v = market.satisfaction("TOPSIS", [1])
        pairs += [{"buyer_id": b, "supplier_id": s, "u": round(float(u[i, j]), 6), "v": round(float(v[i, j]), 6), "terminated": (b, s) in barred}
                  for i, b in enumerate(market.buyers) for j, s in enumerate(market.suppliers)]
    scored = {p[side] for p in pairs for side in ("buyer_id", "supplier_id")}
    weights = sheets["AHP_Weights_Avg"]
    weights = weights[(weights.year == year) & weights.company_id.isin(scored)]
    return {
        "year": year,
        "industries": [i for i in scope if i not in skipped],
        "skipped_industries": skipped,
        "buyers": companies["buyer"],
        "suppliers": companies["supplier"],
        "capacities": {
            "buyer": {c["entity_id"]: int(c["capacity"]) for c in companies["buyer"]},
            "supplier": {c["entity_id"]: int(c["capacity"]) for c in companies["supplier"]},
        },
        "pairs": sorted(pairs, key=lambda p: (p["buyer_id"], p["supplier_id"])),
        "terminated_pairs": [t for t in ended if t["industry"] in scope],
        "company_weights": {c: dict(zip(g.criterion, g.avg_ahp_weight.astype(float))) for c, g in weights.groupby("company_id")},
        "assumptions": ASSUMPTIONS,
    }
