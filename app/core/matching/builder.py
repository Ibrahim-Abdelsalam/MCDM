"""Turn one 18-sheet workbook into frozen matching inputs for a target year and industry.

The matching layer works on the mutually acceptable pairs that the two companies agreed on in
``Matching_Acceptable_Pairs``. Scoring happens after that consent filter (O3a): every buyer is
scored only against its mutually acceptable suppliers, and every supplier only against its mutually
acceptable buyers. A historical year is used for a pair only when both companies passed every gate
in that year; its year weight is renormalised over the years that actually contributed (D1), with
no zero-fill. Every judge must have at least two mutually acceptable qualified alternatives in
every scored year in which it is qualified; otherwise a structured L2 error is raised before any
scoring or solving happens.

The result is a :class:`MatchingInstance` with the final scores ``u``, ``v`` and
``w = omega*u + (1-omega)*v``, registered capacities, strict preference orders (R8-1 data-driven
tie-break), and the ``S_b+(s)`` / ``B_s+(b)`` sets used by the 0-1 IP and later solvers.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property, cmp_to_key
from typing import Any, Literal

import numpy as np
import pandas as pd

from app.core.fuzzy_topsis import FuzzyTOPSISSolver
from app.core.topsis import TOPSISSolver
from app.core.vikor import VIKORSolver
from app.core.workbook_inputs import aggregated_ratings, expert_matrix

from .scores import METHODS, YEAR_WEIGHTS, _company_weights

DEFAULT_WEIGHT_SOURCE = "fuzzy_ahp"
DEFAULT_OMEGA = 0.5
DEFAULT_VIKOR_V = 0.5
SCORE_FLOOR = 1e-4
MIN_DEGREE = 2
TIE_TOLERANCE = 1e-12
LOW_DEGREE_CODE = "LOW_DEGREE_ACCEPTABLE_SET"

WeightSource = Literal["fuzzy_ahp", "crisp_ahp"]


# ── Tie diagnostics and R8-1 data-driven preference ranking ────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class TieGroup:
    """One group of partners whose primary satisfaction score is equal after rounding."""

    judge_id: str
    judge_side: str
    score: float
    tied_partners: tuple[str, ...]
    resolved_order: tuple[str, ...]
    criteria_order: tuple[str, ...]
    criteria_vectors: tuple[tuple[float, ...], ...]
    resolved_by: str   # "criteria" or "entity_id_fallback"; criteria_vectors follow criteria_order

    def to_dict(self) -> dict[str, Any]:
        return {
            "judge_id": self.judge_id,
            "judge_side": self.judge_side,
            "score": self.score,
            "tied_partners": list(self.tied_partners),
            "resolved_order": list(self.resolved_order),
            "criteria_order": list(self.criteria_order),
            "criteria_vectors": [[float(value) for value in row] for row in self.criteria_vectors],
            "resolved_by": self.resolved_by,
        }


@dataclass(frozen=True)
class TieDiagnostics:
    """Every equal-score group found while building strict preference orders."""

    score_tolerance: float = TIE_TOLERANCE
    groups: tuple[TieGroup, ...] = ()

    @property
    def buyer_tied_groups(self) -> int:
        return sum(group.judge_side == "buyer" for group in self.groups)

    @property
    def supplier_tied_groups(self) -> int:
        return sum(group.judge_side == "supplier" for group in self.groups)

    @property
    def entity_id_fallbacks(self) -> int:
        return sum(group.resolved_by == "entity_id_fallback" for group in self.groups)

    def to_dict(self) -> dict[str, Any]:
        return {
            "score_tolerance": self.score_tolerance,
            "total_tied_groups": len(self.groups),
            "buyer_tied_groups": self.buyer_tied_groups,
            "supplier_tied_groups": self.supplier_tied_groups,
            "entity_id_fallbacks": self.entity_id_fallbacks,
            "groups": [group.to_dict() for group in self.groups],
        }


def criterion_priority(criteria: Sequence[str], weights: Mapping[str, float]) -> tuple[str, ...]:
    """Criteria from highest to lowest judge weight; equal weights keep their original sheet order."""
    original = {criterion: index for index, criterion in enumerate(criteria)}
    missing = [criterion for criterion in criteria if criterion not in weights]
    if missing:
        raise ValueError(f"Missing criterion weights for: {', '.join(missing)}.")
    return tuple(sorted(criteria, key=lambda criterion: (-float(weights[criterion]), original[criterion])))


def order_with_tiebreak(
    judge_id: str,
    judge_side: str,
    partner_ids: Sequence[str],
    scores: Sequence[float],
    criteria: Sequence[str],
    criteria_types: Mapping[str, str],
    judge_weights: Mapping[str, float],
    tie_vector: Callable[[str], Sequence[float]],
    *,
    tolerance: float = TIE_TOLERANCE,
) -> tuple[tuple[str, ...], tuple[TieGroup, ...]]:
    """Order partners best-first with the R8-1 primary score and data-driven tie-break.

    ``scores`` is aligned with ``partner_ids``. Partners whose scores are equal after rounding to
    ``tolerance`` are compared lexicographically on their multi-year raw criterion vectors in the
    judge's own criterion-weight order (benefit: higher is better; cost: lower is better). Only
    partners equal on every criterion fall back to ``entity_id`` ascending.
    """
    partner_ids = tuple(str(partner) for partner in partner_ids)
    score_array = np.asarray(scores, dtype=float)
    if len(partner_ids) != score_array.shape[0] or len(set(partner_ids)) != len(partner_ids):
        raise ValueError("partner_ids must be unique and have the same length as scores.")
    if not np.isfinite(score_array).all():
        raise ValueError("scores must all be finite.")
    if not partner_ids:
        return (), ()

    criteria = tuple(str(criterion) for criterion in criteria)
    index_of = {criterion: index for index, criterion in enumerate(criteria)}
    directions = {criterion: str(criteria_types[criterion]).lower() for criterion in criteria}
    if any(direction not in ("benefit", "cost") for direction in directions.values()):
        raise ValueError("Every criterion type must be 'benefit' or 'cost'.")
    priority = criterion_priority(criteria, judge_weights)

    decimals = max(0, int(round(-math.log10(tolerance)))) if tolerance > 0 else 12
    rounded_scores = [round(float(value), decimals) for value in score_array]
    resolved: list[str] = []
    groups: list[TieGroup] = []

    for score_key in sorted(set(rounded_scores), reverse=True):
        members = [index for index, value in enumerate(rounded_scores) if value == score_key]
        if len(members) == 1:
            resolved.append(partner_ids[members[0]])
            continue

        vectors = {}
        for member in members:
            partner = partner_ids[member]
            vector = np.asarray(tie_vector(partner), dtype=float)
            if vector.shape != (len(criteria),):
                raise ValueError(
                    f"Tie-break vector for {partner} must have {len(criteria)} criteria, got shape {vector.shape}."
                )
            vectors[partner] = vector

        def compare(left: str, right: str) -> int:
            left_vector, right_vector = vectors[left], vectors[right]
            for criterion in priority:
                column = index_of[criterion]
                a = round(float(left_vector[column]), decimals)
                b = round(float(right_vector[column]), decimals)
                if a == b:
                    continue
                better_left = a > b if directions[criterion] == "benefit" else a < b
                return -1 if better_left else 1
            # Only genuinely indistinguishable data reaches this final reproducible fallback.
            return (left > right) - (left < right)

        member_ids = sorted(partner_ids[i] for i in members)
        ordered_members = sorted(member_ids, key=cmp_to_key(compare))
        resolved.extend(ordered_members)

        fallback_pairs = any(
            all(
                round(float(vectors[left][index]), decimals) == round(float(vectors[right][index]), decimals)
                for index in range(len(criteria))
            )
            for i, left in enumerate(member_ids)
            for right in member_ids[i + 1:]
        )
        groups.append(
            TieGroup(
                judge_id=judge_id,
                judge_side=judge_side,
                score=float(score_array[members[0]]),
                tied_partners=tuple(member_ids),
                resolved_order=tuple(ordered_members),
                criteria_order=priority,
                criteria_vectors=tuple(
                    tuple(float(vectors[partner][index_of[criterion]]) for criterion in priority)
                    for partner in ordered_members
                ),
                resolved_by="entity_id_fallback" if fallback_pairs else "criteria",
            )
        )

    return tuple(resolved), tuple(groups)


# ── Low-degree L2 error and dynamic recommended fixes ────────────────────────────────────────────────────────────────────


class LowDegreeAcceptableSetError(ValueError):
    """L2 structured validation error raised before scoring when O3a has fewer than two alternatives."""

    code = LOW_DEGREE_CODE

    def __init__(
        self,
        message: str,
        *,
        industry: str,
        target_year: int,
        scored_years: Sequence[int],
        required: int,
        issues: Sequence[dict[str, Any]],
        consent_summary: Mapping[str, Any],
        recommended_fixes: Sequence[dict[str, Any]],
    ) -> None:
        super().__init__(message)
        self.industry = industry
        self.target_year = int(target_year)
        self.scored_years = tuple(int(year) for year in scored_years)
        self.required = int(required)
        self.issues = tuple(dict(issue) for issue in issues)
        self.consent_summary = dict(consent_summary)
        self.recommended_fixes = tuple(dict(fix) for fix in recommended_fixes)

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": str(self),
            "industry": self.industry,
            "target_year": self.target_year,
            "scored_years": list(self.scored_years),
            "required": self.required,
            "issues": [dict(issue) for issue in self.issues],
            "consent_summary": dict(self.consent_summary),
            "recommended_fixes": [dict(fix) for fix in self.recommended_fixes],
        }


def _low_degree_issues(
    buyers: Sequence[str],
    suppliers: Sequence[str],
    acceptable: np.ndarray,
    qualified: set[tuple[str, int]],
    years: Sequence[int],
    required: int,
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for scored_year in years:
        for b_index, buyer_id in enumerate(buyers):
            if (buyer_id, scored_year) not in qualified:
                continue
            partners = [
                supplier_id
                for s_index, supplier_id in enumerate(suppliers)
                if acceptable[b_index, s_index] and (supplier_id, scored_year) in qualified
            ]
            if len(partners) < required:
                issues.append({
                    "side": "buyer",
                    "company_id": buyer_id,
                    "scored_year": int(scored_year),
                    "acceptable_count": len(partners),
                    "required": int(required),
                    "acceptable_partners": partners,
                })
        for s_index, supplier_id in enumerate(suppliers):
            if (supplier_id, scored_year) not in qualified:
                continue
            partners = [
                buyer_id
                for b_index, buyer_id in enumerate(buyers)
                if acceptable[b_index, s_index] and (buyer_id, scored_year) in qualified
            ]
            if len(partners) < required:
                issues.append({
                    "side": "supplier",
                    "company_id": supplier_id,
                    "scored_year": int(scored_year),
                    "acceptable_count": len(partners),
                    "required": int(required),
                    "acceptable_partners": partners,
                })
    issues.sort(key=lambda issue: (issue["side"], issue["scored_year"], issue["company_id"]))
    return issues


def _suggested_edit_pairs(
    buyers: Sequence[str],
    suppliers: Sequence[str],
    qualified: set[tuple[str, int]],
    issues: Sequence[dict[str, Any]],
    required: int,
) -> list[tuple[str, str]]:
    """Concrete same-industry pairs to mark acceptable so every offending judge-year reaches the minimum."""
    suggested: set[tuple[str, str]] = set()
    for issue in issues:
        year = int(issue["scored_year"])
        already = set(issue["acceptable_partners"])
        need = required - len(already)
        if need <= 0:
            continue
        if issue["side"] == "buyer":
            candidates = sorted(supplier for supplier in suppliers if (supplier, year) in qualified and supplier not in already)
            for supplier in candidates[:need]:
                suggested.add((str(issue["company_id"]), supplier))
        else:
            candidates = sorted(buyer for buyer in buyers if (buyer, year) in qualified and buyer not in already)
            for buyer in candidates[:need]:
                suggested.add((buyer, str(issue["company_id"])))
    return sorted(suggested)


def _recommend_consent_probability(
    sheets: dict[str, pd.DataFrame],
    *,
    buyers: Sequence[str],
    suppliers: Sequence[str],
    qualified: set[tuple[str, int]],
    year: int,
    industry: str,
    years: Sequence[int],
    required: int,
    current_accepted: int,
) -> dict[str, Any] | None:
    """Search a deterministic p grid against this market's companies and qualification state."""
    try:
        config = sheets["Config"].set_index("parameter")["value"]
        seed = int(config["seed"])
        n_suppliers = int(config["n_suppliers"])
        n_buyers = int(config["n_buyers"])
        workbook_industry = str(config["industry"])
        tfn_delta = float(config["tfn_delta"])
        from app.core.data_generator import generate_sheets
    except Exception:
        return None

    total = max(1, len(buyers) * len(suppliers))
    estimate = math.sqrt(max(0.0, min(1.0, current_accepted / total)))
    start = max(0.05, math.ceil(estimate * 20 - 1e-9) / 20)
    grid = [round(start + 0.05 * step, 2) for step in range(int(round((1.0 - start) * 20)) + 1)]
    if not grid or grid[-1] < 1.0:
        grid.append(1.0)
    for probability in sorted({round(p, 2) for p in grid if p <= 1.0}):
        try:
            candidate_sheets = generate_sheets(
                seed=seed,
                tfn_delta=tfn_delta,
                n_suppliers=n_suppliers,
                n_buyers=n_buyers,
                industry=workbook_industry,
                consent_probability=float(probability),
            )
            candidate_acceptable, _ = _consent_inputs(candidate_sheets, None, buyers, suppliers)
            if _low_degree_issues(buyers, suppliers, candidate_acceptable, qualified, years, required):
                continue
            candidate_accepted = int(candidate_acceptable.sum())
            if candidate_accepted <= current_accepted:
                continue
        except Exception:
            continue
        return {
            "type": "raise_consent_probability",
            "consent_probability": float(probability),
            "accepted_pairs": candidate_accepted,
            "total_pairs": int(len(buyers) * len(suppliers)),
            "message": (
                f"Raise consent probability p to {probability:.2f} and regenerate the workbook "
                f"({candidate_accepted}/{len(buyers) * len(suppliers)} eligible pairs accepted; every judge reaches >= {required})."
            ),
        }
    return None


def _issue_summary_text(issues: Sequence[dict[str, Any]], required: int) -> str:
    years = sorted({int(issue["scored_year"]) for issue in issues}, reverse=True)
    groups: dict[tuple[str, tuple[tuple[str, int], ...]], list[int]] = defaultdict(list)
    for scored_year in years:
        for side in ("buyer", "supplier"):
            members = [issue for issue in issues if issue["scored_year"] == scored_year and issue["side"] == side]
            if not members:
                continue
            signature = tuple(sorted((issue["company_id"], int(issue["acceptable_count"])) for issue in members))
            groups[(side, signature)].append(scored_year)
    phrases = []
    for (side, signature), grouped_years in sorted(
        groups.items(), key=lambda item: (max(item[1]), 0 if item[0][0] == "buyer" else 1), reverse=True
    ):
        count = len(signature)
        if side == "buyer":
            role = "buyer" if count == 1 else "buyers"
            counterparts = "suppliers"
        else:
            role = "supplier" if count == 1 else "suppliers"
            counterparts = "buyers"
        counterpart_word = (
            ("supplier", "suppliers") if side == "buyer" else ("buyer", "buyers")
        )
        verb = "has" if count == 1 else "have"
        year_text = ", ".join(str(y) for y in grouped_years)
        detail = ", ".join(
            f"{company} has {acceptable_count} acceptable "
            f"{counterpart_word[0] if acceptable_count == 1 else counterpart_word[1]}"
            for company, acceptable_count in signature
        )
        phrases.append(
            f"{count} {role} {verb} fewer than {required} mutually acceptable qualified {counterparts} "
            f"in {year_text} ({detail})"
        )
    return "; ".join(phrases)


def _low_degree_error(
    sheets: dict[str, pd.DataFrame],
    *,
    buyers: Sequence[str],
    suppliers: Sequence[str],
    acceptable: np.ndarray,
    qualified: set[tuple[str, int]],
    year: int,
    industry: str,
    years: Sequence[int],
    required: int,
    issues: Sequence[dict[str, Any]],
) -> LowDegreeAcceptableSetError:
    total_market_pairs = len(buyers) * len(suppliers)
    accepted_market_pairs = int(acceptable.sum())
    consent_summary = {
        "accepted_pairs": accepted_market_pairs,
        "total_pairs": int(total_market_pairs),
    }
    fixes: list[dict[str, Any]] = []

    probability_fix = _recommend_consent_probability(
        sheets,
        buyers=buyers,
        suppliers=suppliers,
        qualified=qualified,
        year=year,
        industry=industry,
        years=years,
        required=required,
        current_accepted=accepted_market_pairs,
    )
    if probability_fix is not None:
        fixes.append(probability_fix)

    edit_pairs = _suggested_edit_pairs(buyers, suppliers, qualified, issues, required)
    if edit_pairs:
        pair_dicts = [{"buyer_id": buyer, "supplier_id": supplier} for buyer, supplier in edit_pairs]
        fixes.append({
            "type": "edit_acceptable_pairs",
            "pairs": pair_dicts,
            "message": (
                "Edit Matching_Acceptable_Pairs and set buyer_consents, supplier_consents and is_acceptable to true "
                f"for these {len(pair_dicts)} pair(s): "
                + ", ".join(f"({pair['buyer_id']}, {pair['supplier_id']})" for pair in pair_dicts[:8])
                + (" ..." if len(pair_dicts) > 8 else "")
                + "."
            ),
        })
    fixes.append({
        "type": "change_workbook_or_seed",
        "message": "Change the workbook or seed so every judge has at least 2 mutually acceptable qualified alternatives per scored year.",
    })

    summary = _issue_summary_text(issues, required)
    fixes_text = " ".join(f"({number}) {fix['message']}" for number, fix in enumerate(fixes, start=1))
    message = (
        f"Cannot score {year} {industry} with O3a: {summary}. "
        f"Current consent table: {accepted_market_pairs}/{total_market_pairs} eligible pairs accepted. "
        f"Recommended fixes: {fixes_text}"
    )
    return LowDegreeAcceptableSetError(
        message,
        industry=industry,
        target_year=year,
        scored_years=years,
        required=required,
        issues=issues,
        consent_summary=consent_summary,
        recommended_fixes=fixes,
    )


# ── Frozen matching instance ──────────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, eq=False)
class MatchingInstance:
    """Everything a many-to-many matching solver needs, with strict rankings and diagnostics."""

    industry: str
    year: int
    method: str
    weight_source: str
    vikor_v: float
    omega: float
    score_floor: float
    scored_years: tuple[int, ...]
    year_weights: tuple[float, ...]   # normalised over scored_years
    buyers: tuple[str, ...]
    suppliers: tuple[str, ...]
    acceptable: np.ndarray            # shape (|B|, |S|)
    u: np.ndarray                     # buyer satisfaction for supplier; 0 outside A
    v: np.ndarray                     # supplier satisfaction for buyer; 0 outside A
    q_b: tuple[int, ...]
    q_s: tuple[int, ...]
    buyer_order: tuple[tuple[int, ...], ...]      # acceptable supplier indices, best first
    supplier_order: tuple[tuple[int, ...], ...]   # acceptable buyer indices, best first
    buyer_rank: np.ndarray            # 0 = best, -1 outside A
    supplier_rank: np.ndarray         # 0 = best, -1 outside A
    tie_diagnostics: TieDiagnostics = field(default_factory=TieDiagnostics)

    def __post_init__(self) -> None:
        if self.method not in METHODS:
            raise ValueError(f"method must be one of {', '.join(METHODS)} (got {self.method!r}).")
        if self.weight_source not in ("fuzzy_ahp", "crisp_ahp"):
            raise ValueError(f"weight_source must be 'fuzzy_ahp' or 'crisp_ahp' (got {self.weight_source!r}).")
        if not (isinstance(self.vikor_v, (int, float)) and not isinstance(self.vikor_v, bool) and 0 <= self.vikor_v <= 1):
            raise ValueError(f"vikor_v must be between 0 and 1 (got {self.vikor_v}).")
        if not (isinstance(self.omega, (int, float)) and not isinstance(self.omega, bool) and 0 <= self.omega <= 1):
            raise ValueError(f"omega must be between 0 and 1 (got {self.omega}).")
        if not (isinstance(self.score_floor, (int, float)) and 0 < self.score_floor <= 1):
            raise ValueError(f"score_floor must be above 0 and at most 1 (got {self.score_floor}).")
        if isinstance(self.year, bool) or not isinstance(self.year, (int, np.integer)):
            raise ValueError(f"year must be a whole number (got {self.year!r}).")
        year = int(self.year)
        scored_years = tuple(self.scored_years)
        if not scored_years or any(
            isinstance(y, bool) or not isinstance(y, (int, np.integer)) for y in scored_years
        ):
            raise ValueError("scored_years must be a non-empty tuple of whole numbers.")
        scored_years = tuple(int(y) for y in scored_years)
        if any(left >= right for left, right in zip(scored_years, scored_years[1:])):
            raise ValueError("scored_years must be strictly increasing (oldest first).")
        if year not in scored_years:
            raise ValueError(f"target year {year} must be one of scored_years {scored_years}.")
        if len(scored_years) != len(self.year_weights):
            raise ValueError("scored_years and year_weights must have the same non-zero length.")
        weights = np.asarray(self.year_weights, dtype=float)
        if weights.shape != (len(scored_years),) or not np.isfinite(weights).all() or (weights < 0).any():
            raise ValueError("year_weights must be finite and non-negative, one per scored year.")
        if abs(float(weights.sum()) - 1.0) > 1e-9:
            raise ValueError(f"year_weights must sum to 1 (got sum {float(weights.sum())!r}).")

        capacity_b: list[int] = []
        capacity_s: list[int] = []
        for name, ids, places, target in (
            ("buyer", self.buyers, self.q_b, capacity_b),
            ("supplier", self.suppliers, self.q_s, capacity_s),
        ):
            if not ids or len(set(ids)) != len(ids):
                raise ValueError(f"The market needs at least one {name}, each with its own ID.")
            if len(places) != len(ids) or any(
                isinstance(q, bool) or not isinstance(q, (int, np.integer)) or int(q) != q or int(q) < 0 for q in places
            ):
                raise ValueError(f"Every {name} needs a number of places that is a whole number of at least 0.")
            target.extend(int(q) for q in places)

        shape = (len(self.buyers), len(self.suppliers))
        acceptable = np.asarray(self.acceptable)
        if acceptable.dtype != bool or acceptable.shape != shape:
            raise ValueError(f"acceptable must be a boolean matrix of shape {shape}.")
        acceptable = np.array(acceptable, dtype=bool, copy=True)
        u = np.array(self.u, dtype=float, copy=True)
        v = np.array(self.v, dtype=float, copy=True)
        if u.shape != shape or v.shape != shape:
            raise ValueError(f"u and v must have shape {shape}.")
        for name, scores in (("u", u), ("v", v)):
            if not np.isfinite(scores).all():
                raise ValueError(f"{name} must contain only finite values.")
            values = scores[acceptable]
            if not ((values > 0) & (values <= 1)).all():
                raise ValueError(f"{name} must be above 0 and at most 1 for every acceptable pair.")
            if (scores[~acceptable] != 0).any():
                raise ValueError(f"{name} must be 0 outside the acceptable pairs.")

        buyer_rank = np.asarray(self.buyer_rank)
        supplier_rank = np.asarray(self.supplier_rank)
        if buyer_rank.shape != shape or supplier_rank.shape != shape:
            raise ValueError(f"buyer_rank and supplier_rank must have shape {shape}.")
        if not np.issubdtype(buyer_rank.dtype, np.integer) or not np.issubdtype(supplier_rank.dtype, np.integer):
            raise ValueError("buyer_rank and supplier_rank must be integer arrays.")
        buyer_rank = np.array(buyer_rank, copy=True)
        supplier_rank = np.array(supplier_rank, copy=True)
        if len(self.buyer_order) != shape[0] or len(self.supplier_order) != shape[1]:
            raise ValueError("buyer_order/supplier_order must have one entry per company on their side.")
        for b_index, order in enumerate(self.buyer_order):
            allowed = set(np.flatnonzero(acceptable[b_index]).tolist())
            if set(order) != allowed or len(order) != len(allowed):
                raise ValueError(f"buyer_order[{b_index}] must contain every acceptable supplier exactly once.")
            for position, s_index in enumerate(order):
                if int(buyer_rank[b_index, s_index]) != position:
                    raise ValueError("buyer_rank does not agree with buyer_order.")
            if any(int(buyer_rank[b_index, s_index]) != -1 for s_index in range(shape[1]) if not acceptable[b_index, s_index]):
                raise ValueError("buyer_rank must be -1 outside the acceptable pairs.")
        for s_index, order in enumerate(self.supplier_order):
            allowed = set(np.flatnonzero(acceptable[:, s_index]).tolist())
            if set(order) != allowed or len(order) != len(allowed):
                raise ValueError(f"supplier_order[{s_index}] must contain every acceptable buyer exactly once.")
            for position, b_index in enumerate(order):
                if int(supplier_rank[b_index, s_index]) != position:
                    raise ValueError("supplier_rank does not agree with supplier_order.")
            if any(int(supplier_rank[b_index, s_index]) != -1 for b_index in range(shape[0]) if not acceptable[b_index, s_index]):
                raise ValueError("supplier_rank must be -1 outside the acceptable pairs.")

        if not isinstance(self.tie_diagnostics, TieDiagnostics):
            raise ValueError("tie_diagnostics must be a TieDiagnostics instance.")

        for array in (acceptable, u, v, buyer_rank, supplier_rank):
            array.setflags(write=False)
        object.__setattr__(self, "year", year)
        object.__setattr__(self, "scored_years", scored_years)
        object.__setattr__(self, "year_weights", tuple(float(value) for value in weights))
        object.__setattr__(self, "buyers", tuple(str(buyer) for buyer in self.buyers))
        object.__setattr__(self, "suppliers", tuple(str(supplier) for supplier in self.suppliers))
        object.__setattr__(self, "q_b", tuple(capacity_b))
        object.__setattr__(self, "q_s", tuple(capacity_s))
        object.__setattr__(self, "acceptable", acceptable)
        object.__setattr__(self, "u", u)
        object.__setattr__(self, "v", v)
        object.__setattr__(self, "buyer_rank", buyer_rank)
        object.__setattr__(self, "supplier_rank", supplier_rank)

    @cached_property
    def w(self) -> np.ndarray:
        """Combined pair score ``w_bs = omega*u_bs + (1-omega)*v_bs``."""
        return self.omega * self.u + (1.0 - self.omega) * self.v

    @property
    def weight(self) -> np.ndarray:
        return self.w

    @property
    def acceptable_indices(self) -> tuple[tuple[int, int], ...]:
        return tuple((int(b), int(s)) for b, s in zip(*np.nonzero(self.acceptable)))

    def strictly_preferred_suppliers(self, buyer_index: int, supplier_index: int) -> tuple[int, ...]:
        """``S_b+(s)``: acceptable suppliers that buyer b ranks above supplier s."""
        rank = int(self.buyer_rank[buyer_index, supplier_index])
        if rank < 0:
            return ()
        return tuple(self.buyer_order[buyer_index][:rank])

    def strictly_preferred_buyers(self, supplier_index: int, buyer_index: int) -> tuple[int, ...]:
        """``B_s+(b)``: acceptable buyers that supplier s ranks above buyer b."""
        rank = int(self.supplier_rank[buyer_index, supplier_index])
        if rank < 0:
            return ()
        return tuple(self.supplier_order[supplier_index][:rank])


# ── Workbook input parsing and O3a scoring ────────────────────────────────────────────────────────────────────────────────


def _qualified_market(
    sheets: dict[str, pd.DataFrame],
    year: int,
    industry: str,
    years: Sequence[int],
) -> tuple[tuple[str, ...], tuple[str, ...], set[tuple[str, int]]]:
    if "Qualification" not in sheets:
        raise ValueError("The workbook has no Qualification sheet.")
    qualification = sheets["Qualification"]
    available = set(qualification["year"].astype(int))
    if not set(years) <= available:
        low, high = int(qualification["year"].min()), int(qualification["year"].max())
        raise ValueError(f"Matching {year} with {len(years)} years needs data for {tuple(years)}; the workbook has {low}-{high}.")
    qualified = {
        (str(row.entity_id), int(row.year))
        for row in qualification.itertuples(index=False)
        if bool(row.is_qualified)
    }
    for side_sheet in ("Suppliers", "Buyers"):
        if side_sheet not in sheets:
            raise ValueError(f"The workbook has no {side_sheet} sheet.")
    suppliers = tuple(sorted(
        str(entity_id)
        for entity_id in sheets["Suppliers"].loc[sheets["Suppliers"]["industry"] == industry, "entity_id"]
        if (str(entity_id), int(year)) in qualified
    ))
    buyers = tuple(sorted(
        str(entity_id)
        for entity_id in sheets["Buyers"].loc[sheets["Buyers"]["industry"] == industry, "entity_id"]
        if (str(entity_id), int(year)) in qualified
    ))
    if not buyers:
        raise ValueError(f"Industry '{industry}' has no qualified buyers in {year}.")
    if not suppliers:
        raise ValueError(f"Industry '{industry}' has no qualified suppliers in {year}.")
    return buyers, suppliers, qualified


def _normalise_year_weights(n_years: int, year_weights: Sequence[float] | None) -> tuple[float, ...]:
    if isinstance(n_years, bool) or not isinstance(n_years, (int, np.integer)) or not 1 <= int(n_years) <= len(YEAR_WEIGHTS):
        raise ValueError(f"n_years must be a whole number from 1 to {len(YEAR_WEIGHTS)} (got {n_years!r}).")
    n_years = int(n_years)
    if year_weights is None:
        raw = np.asarray(YEAR_WEIGHTS[-n_years:], dtype=float)
    else:
        raw = np.asarray(year_weights, dtype=float)
        if raw.shape != (n_years,):
            raise ValueError(f"Give one year weight for each of the {n_years} scored years (got {raw.shape[0]} weights).")
    if not np.isfinite(raw).all() or (raw < 0).any() or raw.sum() <= 0:
        raise ValueError("Give one finite weight of at least 0 for each scored year, not all 0.")
    return tuple(float(value) for value in (raw / raw.sum()))


def _bool_series(series: pd.Series, column: str) -> pd.Series:
    if series.dtype == bool:
        return series
    values = series.dropna().unique().tolist()
    if set(values) <= {True, False, 0, 1}:
        return series.astype(bool)
    raise ValueError(f"{column} must contain only true/false values.")


def _consent_inputs(
    sheets: dict[str, pd.DataFrame],
    acceptable_pairs: pd.DataFrame | None,
    buyers: Sequence[str],
    suppliers: Sequence[str],
) -> tuple[np.ndarray, pd.DataFrame]:
    frame = sheets.get("Matching_Acceptable_Pairs") if acceptable_pairs is None else acceptable_pairs
    required_columns = ["buyer_id", "supplier_id", "buyer_consents", "supplier_consents", "is_acceptable"]
    if frame is None:
        raise ValueError("The workbook has no Matching_Acceptable_Pairs sheet.")
    missing = [column for column in required_columns if column not in frame.columns]
    if missing:
        raise ValueError(f"Matching_Acceptable_Pairs is missing column(s): {', '.join(missing)}.")
    frame = frame[required_columns].copy()
    frame["buyer_id"] = frame["buyer_id"].astype(str)
    frame["supplier_id"] = frame["supplier_id"].astype(str)
    if frame.duplicated(["buyer_id", "supplier_id"]).any():
        duplicate = frame.loc[frame.duplicated(["buyer_id", "supplier_id"], keep=False), ["buyer_id", "supplier_id"]].iloc[0]
        raise ValueError(f"Matching_Acceptable_Pairs has a duplicate pair ({duplicate.buyer_id}, {duplicate.supplier_id}).")
    buyer_consents = _bool_series(frame["buyer_consents"], "buyer_consents").astype(bool)
    supplier_consents = _bool_series(frame["supplier_consents"], "supplier_consents").astype(bool)
    is_acceptable = _bool_series(frame["is_acceptable"], "is_acceptable").astype(bool)
    mutual = buyer_consents & supplier_consents
    inconsistent = is_acceptable.ne(mutual)
    if inconsistent.any():
        row = frame.loc[inconsistent, ["buyer_id", "supplier_id", "buyer_consents", "supplier_consents", "is_acceptable"]].iloc[0]
        raise ValueError(
            "Matching_Acceptable_Pairs has inconsistent consent flags: is_acceptable must equal "
            "buyer_consents AND supplier_consents "
            f"(first mismatch: ({row.buyer_id}, {row.supplier_id}) is_acceptable={row.is_acceptable!r}, "
            f"buyer_consents={row.buyer_consents!r}, supplier_consents={row.supplier_consents!r})."
        )
    frame["buyer_consents"] = buyer_consents
    frame["supplier_consents"] = supplier_consents
    frame["is_acceptable"] = is_acceptable

    buyer_index = {buyer: index for index, buyer in enumerate(buyers)}
    supplier_index = {supplier: index for index, supplier in enumerate(suppliers)}
    acceptable = np.zeros((len(buyers), len(suppliers)), dtype=bool)
    for row in frame.loc[frame["is_acceptable"], ["buyer_id", "supplier_id"]].itertuples(index=False):
        if row.buyer_id in buyer_index and row.supplier_id in supplier_index:
            acceptable[buyer_index[row.buyer_id], supplier_index[row.supplier_id]] = True
    return acceptable, frame


def _capacities(sheets: dict[str, pd.DataFrame], side_sheet: str, ids: Sequence[str], label: str) -> tuple[int, ...]:
    sheet = sheets[side_sheet]
    if "capacity" not in sheet.columns:
        raise ValueError(f"{side_sheet} has no capacity column; regenerate the 18-sheet workbook first.")
    lookup = sheet.set_index("entity_id")["capacity"]
    values = []
    for entity_id in ids:
        if entity_id not in lookup.index:
            raise ValueError(f"No capacity for {label} {entity_id}.")
        raw = lookup.loc[entity_id]
        if pd.isna(raw) or isinstance(raw, bool) or float(raw) != int(float(raw)) or int(float(raw)) < 0:
            raise ValueError(f"Capacity for {label} {entity_id} must be a whole number of at least 0 (got {raw!r}).")
        values.append(int(float(raw)))
    return tuple(values)


def _criteria_and_types(sheets: dict[str, pd.DataFrame], side: str) -> tuple[tuple[str, ...], dict[str, str]]:
    criteria_sheet = sheets["Criteria"]
    criteria_sheet = criteria_sheet[criteria_sheet["entity_type"] == side]
    if criteria_sheet.empty:
        raise ValueError(f"The Criteria sheet has no {side} criteria.")
    criteria = tuple(str(value) for value in criteria_sheet["criterion"])
    types = {
        str(row.criterion): str(row.direction).split()[0].lower()
        for row in criteria_sheet.itertuples(index=False)
    }
    return criteria, types


def _raw_tables_by_year(
    sheets: dict[str, pd.DataFrame],
    rated_sheet: str,
    entity_ids: Sequence[str],
    criteria: Sequence[str],
    years: Sequence[int],
) -> dict[int, pd.DataFrame]:
    raw = sheets[rated_sheet]
    raw = raw[raw["year"].isin(years) & raw["entity_id"].isin(entity_ids)]
    tables: dict[int, pd.DataFrame] = {}
    for scored_year in years:
        subset = raw[raw["year"] == scored_year]
        if subset.empty:
            tables[int(scored_year)] = pd.DataFrame(columns=list(criteria), dtype=float)
            continue
        pivot = subset.pivot(index="entity_id", columns="criterion", values="raw_value")
        tables[int(scored_year)] = pivot.reindex(columns=list(criteria))
    return tables


def _score_side_year(
    *,
    year_index: int,
    scored_year: int,
    judged_side: str,
    judge_side: str,
    judge_ids: Sequence[str],
    judged_ids: Sequence[str],
    acceptable_for_judge: np.ndarray,
    qualified: set[tuple[str, int]],
    criteria: Sequence[str],
    criteria_types: Mapping[str, str],
    raw_by_year: Mapping[int, pd.DataFrame],
    matrices: Mapping[tuple[str, int], list[np.ndarray]],
    ratings_by_judge_year: Mapping[tuple[str, int], pd.DataFrame],
    tfn_delta: float,
    weight_source: str,
    requested_methods: Sequence[str],
    vikor_v: float,
    score_bank: Mapping[str, np.ndarray],
    target_weights: dict[tuple[str, str], dict[str, float]],
    target_year: int,
    min_degree: int = MIN_DEGREE,
) -> None:
    table_year = raw_by_year.get(int(scored_year))
    if table_year is None:
        raise ValueError(f"No raw {judged_side} ratings for {scored_year}.")
    judged_index = {partner: index for index, partner in enumerate(judged_ids)}
    for j_index, judge_id in enumerate(judge_ids):
        if (judge_id, int(scored_year)) not in qualified:
            continue
        alternatives = [
            partner_id
            for p_index, partner_id in enumerate(judged_ids)
            if bool(acceptable_for_judge[j_index, p_index]) and (partner_id, int(scored_year)) in qualified
        ]
        if len(alternatives) < int(min_degree):
            # The pre-check normally catches this; keep a clear guard should internal calls bypass it.
            raise ValueError(
                f"{judge_id} has only {len(alternatives)} mutually acceptable qualified partner(s) in {scored_year}; "
                f"O3a needs at least {int(min_degree)}."
            )
        matrix_list = matrices.get((judge_id, int(scored_year)))
        if not matrix_list:
            raise ValueError(f"No AHP_Pairwise judgments for {judge_id} in {scored_year}.")
        crisp, final = _company_weights(tuple(matrix.tobytes() for matrix in matrix_list), tuple(criteria), tfn_delta)
        weights = final if weight_source == "fuzzy_ahp" else crisp
        if int(scored_year) == int(target_year):
            target_weights[(judge_side, judge_id)] = dict(weights)

        missing = [partner for partner in alternatives if partner not in table_year.index]
        if missing:
            raise ValueError(f"No {judged_side} raw ratings in {scored_year} for: {', '.join(missing[:5])}.")
        table = table_year.loc[list(alternatives), list(criteria)].rename_axis("ID").reset_index()
        if not np.isfinite(table[list(criteria)].to_numpy(dtype=float)).all():
            raise ValueError(f"Missing raw {judged_side} ratings in {scored_year} for one of the acceptable partners of {judge_id}.")

        found: dict[str, pd.Series] = {}
        if "TOPSIS" in requested_methods:
            found["TOPSIS"] = TOPSISSolver().solve(
                weights, table, criteria_types=dict(criteria_types)
            ).set_index("ID")["TOPSIS_Score"]
        if "VIKOR" in requested_methods:
            found["VIKOR"] = VIKORSolver().solve(
                weights, table, v=float(vikor_v), criteria_types=dict(criteria_types)
            ).set_index("ID")["VIKOR_Score"]
        if "FUZZY_TOPSIS" in requested_methods:
            judge_ratings = ratings_by_judge_year.get((judge_id, int(scored_year)))
            if judge_ratings is None:
                raise ValueError(f"No Fuzzy_TOPSIS_Ratings for {judge_id} in {scored_year}.")
            fuzzy = aggregated_ratings(judge_ratings, alternatives, criteria)
            result = FuzzyTOPSISSolver().analyze(
                fuzzy,
                weights,
                dict(criteria_types),
                alternative_ids=alternatives,
                criteria_names=list(criteria),
            ).result_df
            found["FUZZY_TOPSIS"] = result.set_index("ID")["Fuzzy_TOPSIS_Score"]

        for method, values in found.items():
            for partner_id in alternatives:
                score = float(values.loc[partner_id])
                if judged_side == "supplier":
                    b_index, s_index = j_index, judged_index[partner_id]
                else:
                    b_index, s_index = judged_index[partner_id], j_index
                score_bank[method][year_index, b_index, s_index] = score


def _combine_years(
    year_values: np.ndarray,
    years: Sequence[int],
    base_weights: Sequence[float],
    acceptable: np.ndarray,
    score_floor: float,
) -> np.ndarray:
    values = np.asarray(year_values, dtype=float)
    mask = np.isfinite(values)
    weights = np.asarray(base_weights, dtype=float).reshape(-1, 1, 1) * mask
    denominator = weights.sum(axis=0)
    numerator = np.sum(np.where(mask, values, 0.0) * weights, axis=0)
    combined = np.divide(numerator, denominator, out=np.zeros_like(numerator), where=denominator > 0)
    combined = np.where(acceptable, np.clip(combined, score_floor, 1.0), 0.0)
    if (acceptable & (denominator <= 0)).any():
        b_index, s_index = np.argwhere(acceptable & (denominator <= 0))[0]
        raise ValueError(
            f"Acceptable pair ({b_index}, {s_index}) has no qualified scored year in {tuple(years)}; "
            "this should be impossible when both are target-year qualified."
        )
    return combined


def _make_tie_vector(
    *,
    raw_by_year: Mapping[int, pd.DataFrame],
    years: Sequence[int],
    base_weights: Sequence[float],
    qualified: set[tuple[str, int]],
    judge_id: str,
) -> Callable[[str], Sequence[float]]:
    """Lazily compute a partner's D1-weighted raw criterion vector for the R8-1 tie-break."""
    cache: dict[str, np.ndarray] = {}

    def vector(partner_id: str) -> Sequence[float]:
        if partner_id in cache:
            return cache[partner_id]
        contributing = [
            index
            for index, scored_year in enumerate(years)
            if (judge_id, int(scored_year)) in qualified and (partner_id, int(scored_year)) in qualified
        ]
        if not contributing:
            raise ValueError(f"No qualified scored year for tie-break vector of {judge_id} and {partner_id}.")
        weights = np.asarray([base_weights[index] for index in contributing], dtype=float)
        weights = weights / weights.sum()
        rows = []
        for index in contributing:
            table = raw_by_year[int(years[index])]
            if partner_id not in table.index:
                raise ValueError(f"No raw ratings for {partner_id} in {years[index]}.")
            rows.append(table.loc[partner_id].to_numpy(dtype=float))
        result = np.tensordot(weights, np.asarray(rows, dtype=float), axes=1)
        if not np.isfinite(result).all():
            raise ValueError(f"Missing tie-break raw values for {partner_id}.")
        cache[partner_id] = result
        return result

    return vector


def build_matching_instances(
    sheets: dict[str, pd.DataFrame],
    year: int,
    methods: Sequence[str] = METHODS,
    *,
    industry: str,
    n_years: int = len(YEAR_WEIGHTS),
    year_weights: Sequence[float] | None = None,
    weight_source: WeightSource = DEFAULT_WEIGHT_SOURCE,
    vikor_v: float = DEFAULT_VIKOR_V,
    omega: float = DEFAULT_OMEGA,
    score_floor: float = SCORE_FLOOR,
    acceptable_pairs: pd.DataFrame | None = None,
    min_degree: int = MIN_DEGREE,
) -> dict[str, MatchingInstance]:
    """Build frozen matching instances for all requested MCDM methods on the same consent set."""
    methods = tuple(dict.fromkeys(str(method) for method in methods))
    if not methods or any(method not in METHODS for method in methods):
        raise ValueError(f"methods must be a non-empty subset of {', '.join(METHODS)} (got {tuple(methods)}).")
    if weight_source not in ("fuzzy_ahp", "crisp_ahp"):
        raise ValueError(f"weight_source must be 'fuzzy_ahp' or 'crisp_ahp' (got {weight_source!r}).")
    if not isinstance(vikor_v, (int, float)) or isinstance(vikor_v, bool) or not 0 <= float(vikor_v) <= 1:
        raise ValueError(f"vikor_v must be between 0 and 1 (got {vikor_v}).")
    if not isinstance(omega, (int, float)) or isinstance(omega, bool) or not 0 <= float(omega) <= 1:
        raise ValueError(f"omega must be between 0 and 1 (got {omega}).")
    if not isinstance(score_floor, (int, float)) or not 0 < float(score_floor) <= 1:
        raise ValueError(f"score_floor must be above 0 and at most 1 (got {score_floor}).")
    if isinstance(min_degree, bool) or not isinstance(min_degree, (int, np.integer)) or int(min_degree) < 2:
        raise ValueError(f"min_degree must be a whole number of at least 2 (got {min_degree!r}).")

    if isinstance(year, bool) or not isinstance(year, (int, np.integer)):
        raise ValueError(f"year must be a whole number (got {year!r}).")
    year = int(year)
    base_weights = _normalise_year_weights(n_years, year_weights)
    n_years = len(base_weights)
    years = tuple(range(year - n_years + 1, year + 1))

    buyers, suppliers, qualified = _qualified_market(sheets, int(year), industry, years)
    acceptable, _ = _consent_inputs(sheets, acceptable_pairs, buyers, suppliers)
    issues = _low_degree_issues(buyers, suppliers, acceptable, qualified, years, int(min_degree))
    if issues:
        raise _low_degree_error(
            sheets,
            buyers=buyers,
            suppliers=suppliers,
            acceptable=acceptable,
            qualified=qualified,
            year=int(year),
            industry=industry,
            years=years,
            required=int(min_degree),
            issues=issues,
        )

    q_b = _capacities(sheets, "Buyers", buyers, "buyer")
    q_s = _capacities(sheets, "Suppliers", suppliers, "supplier")

    year_scores: dict[str, dict[str, np.ndarray]] = {
        method: {
            "u": np.full((n_years, len(buyers), len(suppliers)), np.nan, dtype=float),
            "v": np.full((n_years, len(buyers), len(suppliers)), np.nan, dtype=float),
        }
        for method in methods
    }
    target_weights: dict[tuple[str, str], dict[str, float]] = {}
    side_meta: dict[str, dict[str, Any]] = {}

    try:
        tfn_delta = float(sheets["Config"].set_index("parameter")["value"]["tfn_delta"])
    except Exception as error:
        raise ValueError("Cannot read tfn_delta from the Config sheet.") from error

    for judged_side in ("supplier", "buyer"):
        judge_side = "buyer" if judged_side == "supplier" else "supplier"
        score_key = "u" if judged_side == "supplier" else "v"
        criteria, criteria_types = _criteria_and_types(sheets, judged_side)
        judge_ids = buyers if judge_side == "buyer" else suppliers
        judged_ids = suppliers if judged_side == "supplier" else buyers
        acceptable_for_judge = acceptable if judged_side == "supplier" else acceptable.T

        rated_sheet = "Supplier_Ratings" if judged_side == "supplier" else "Buyer_Ratings"
        raw_by_year = _raw_tables_by_year(sheets, rated_sheet, judged_ids, criteria, years)

        experts = sheets["Experts"]
        experts = experts[experts["company_id"].isin(judge_ids)]
        company_of = dict(zip(experts["expert_id"].astype(str), experts["company_id"].astype(str)))
        pairwise = sheets["AHP_Pairwise"]
        pairwise = pairwise[pairwise["expert_id"].isin(company_of) & pairwise["year"].isin(years)]
        matrices: dict[tuple[str, int], list[np.ndarray]] = {}
        for (expert_id, scored_year), rows in pairwise.groupby(["expert_id", "year"]):
            matrices.setdefault((company_of[str(expert_id)], int(scored_year)), []).append(expert_matrix(rows, criteria))

        fuzzy = sheets["Fuzzy_TOPSIS_Ratings"]
        fuzzy = fuzzy[fuzzy["expert_id"].isin(company_of) & fuzzy["year"].isin(years)]
        ratings_by_judge_year = {
            (str(company), int(scored_year)): group
            for (company, scored_year), group in fuzzy.groupby([fuzzy["expert_id"].map(company_of), "year"])
        }
        score_bank = {method: year_scores[method][score_key] for method in methods}
        for year_index, scored_year in enumerate(years):
            _score_side_year(
                year_index=year_index,
                scored_year=int(scored_year),
                judged_side=judged_side,
                judge_side=judge_side,
                judge_ids=judge_ids,
                judged_ids=judged_ids,
                acceptable_for_judge=acceptable_for_judge,
                qualified=qualified,
                criteria=criteria,
                criteria_types=criteria_types,
                raw_by_year=raw_by_year,
                matrices=matrices,
                ratings_by_judge_year=ratings_by_judge_year,
                tfn_delta=tfn_delta,
                weight_source=weight_source,
                requested_methods=methods,
                vikor_v=float(vikor_v),
                score_bank=score_bank,
                target_weights=target_weights,
                target_year=int(year),
                min_degree=int(min_degree),
            )
        side_meta[judged_side] = {
            "criteria": criteria,
            "criteria_types": criteria_types,
            "raw_by_year": raw_by_year,
            "judge_ids": judge_ids,
            "judged_ids": judged_ids,
        }

    buyer_index = {buyer: index for index, buyer in enumerate(buyers)}
    supplier_index = {supplier: index for index, supplier in enumerate(suppliers)}
    instances: dict[str, MatchingInstance] = {}
    for method in methods:
        u = _combine_years(year_scores[method]["u"], years, base_weights, acceptable, float(score_floor))
        v = _combine_years(year_scores[method]["v"], years, base_weights, acceptable, float(score_floor))

        buyer_orders: list[tuple[int, ...]] = []
        supplier_orders: list[tuple[int, ...]] = []
        buyer_rank = np.full((len(buyers), len(suppliers)), -1, dtype=int)
        supplier_rank = np.full((len(buyers), len(suppliers)), -1, dtype=int)
        tie_groups: list[TieGroup] = []

        supplier_meta = side_meta["supplier"]
        for b_index, buyer_id in enumerate(buyers):
            partner_indices = list(np.flatnonzero(acceptable[b_index]))
            partner_ids = [suppliers[s_index] for s_index in partner_indices]
            scores = [float(u[b_index, s_index]) for s_index in partner_indices]
            vector = _make_tie_vector(
                raw_by_year=supplier_meta["raw_by_year"],
                years=years,
                base_weights=base_weights,
                qualified=qualified,
                judge_id=buyer_id,
            )
            order_ids, groups = order_with_tiebreak(
                buyer_id,
                "buyer",
                partner_ids,
                scores,
                supplier_meta["criteria"],
                supplier_meta["criteria_types"],
                target_weights[("buyer", buyer_id)],
                vector,
            )
            order_indices = tuple(supplier_index[partner] for partner in order_ids)
            buyer_orders.append(order_indices)
            for position, s_index in enumerate(order_indices):
                buyer_rank[b_index, s_index] = position
            tie_groups.extend(groups)

        buyer_meta = side_meta["buyer"]
        for s_index, supplier_id in enumerate(suppliers):
            partner_indices = list(np.flatnonzero(acceptable[:, s_index]))
            partner_ids = [buyers[b_index] for b_index in partner_indices]
            scores = [float(v[b_index, s_index]) for b_index in partner_indices]
            vector = _make_tie_vector(
                raw_by_year=buyer_meta["raw_by_year"],
                years=years,
                base_weights=base_weights,
                qualified=qualified,
                judge_id=supplier_id,
            )
            order_ids, groups = order_with_tiebreak(
                supplier_id,
                "supplier",
                partner_ids,
                scores,
                buyer_meta["criteria"],
                buyer_meta["criteria_types"],
                target_weights[("supplier", supplier_id)],
                vector,
            )
            order_indices = tuple(buyer_index[partner] for partner in order_ids)
            supplier_orders.append(order_indices)
            for position, b_index in enumerate(order_indices):
                supplier_rank[b_index, s_index] = position
            tie_groups.extend(groups)

        instances[method] = MatchingInstance(
            industry=industry,
            year=int(year),
            method=method,
            weight_source=weight_source,
            vikor_v=float(vikor_v),
            omega=float(omega),
            score_floor=float(score_floor),
            scored_years=years,
            year_weights=base_weights,
            buyers=buyers,
            suppliers=suppliers,
            acceptable=acceptable.copy(),
            u=u,
            v=v,
            q_b=q_b,
            q_s=q_s,
            buyer_order=tuple(buyer_orders),
            supplier_order=tuple(supplier_orders),
            buyer_rank=buyer_rank,
            supplier_rank=supplier_rank,
            tie_diagnostics=TieDiagnostics(score_tolerance=TIE_TOLERANCE, groups=tuple(tie_groups)),
        )
    return instances


def build_matching_instance(
    sheets: dict[str, pd.DataFrame],
    year: int,
    method: str = "TOPSIS",
    *,
    industry: str,
    n_years: int = len(YEAR_WEIGHTS),
    year_weights: Sequence[float] | None = None,
    weight_source: WeightSource = DEFAULT_WEIGHT_SOURCE,
    vikor_v: float = DEFAULT_VIKOR_V,
    omega: float = DEFAULT_OMEGA,
    score_floor: float = SCORE_FLOOR,
    acceptable_pairs: pd.DataFrame | None = None,
    min_degree: int = MIN_DEGREE,
) -> MatchingInstance:
    """Build one frozen matching instance for a single MCDM method."""
    if method not in METHODS:
        raise ValueError(f"method must be one of {', '.join(METHODS)} (got {method!r}).")
    return build_matching_instances(
        sheets,
        year,
        (method,),
        industry=industry,
        n_years=n_years,
        year_weights=year_weights,
        weight_source=weight_source,
        vikor_v=vikor_v,
        omega=omega,
        score_floor=score_floor,
        acceptable_pairs=acceptable_pairs,
        min_degree=min_degree,
    )[method]
