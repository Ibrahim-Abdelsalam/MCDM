"""The matching market (companies, scores, places), the result of a matching, and the check that it is stable."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property

import numpy as np
import pandas as pd

from .scores import YEAR_WEIGHTS, YearlyScores

BUYER_PLACES, SUPPLIER_PLACES = 4, 2


@dataclass(frozen=True, eq=False)
class MatchingInstance:
    """Everything the solvers need. Arrays have one row per buyer and one column per supplier."""

    buyers: tuple[str, ...]
    suppliers: tuple[str, ...]
    u: np.ndarray   # how satisfied the buyer would be with the supplier, in (0, 1]
    v: np.ndarray   # how satisfied the supplier would be with the buyer, in (0, 1]
    acceptable: np.ndarray   # False for pairs that must not be matched
    buyer_places: tuple[int, ...]
    supplier_places: tuple[int, ...]
    omega: float = 0.5   # weight of the buyers' side; the suppliers' side gets 1 - omega

    def __post_init__(self) -> None:
        shape = (len(self.buyers), len(self.suppliers))
        for name, ids, places in (("buyer", self.buyers, self.buyer_places), ("supplier", self.suppliers, self.supplier_places)):
            if not ids or len(set(ids)) != len(ids):
                raise ValueError(f"The market needs at least one {name}, each with its own ID.")
            if len(places) != len(ids) or any(isinstance(q, bool) or int(q) != q or q < 0 for q in places):
                raise ValueError(f"Every {name} needs a number of places that is a whole number of at least 0.")
        if not self.u.shape == self.v.shape == self.acceptable.shape == shape:
            raise ValueError(f"u, v and acceptable must have {shape[0]} rows and {shape[1]} columns.")
        for name, scores in (("u", self.u), ("v", self.v)):
            values = scores[self.acceptable]
            if not ((values > 0) & (values <= 1)).all():   # also refuses missing values
                raise ValueError(f"{name} must be above 0 and at most 1 for every acceptable pair.")
        if not 0 <= self.omega <= 1:
            raise ValueError(f"omega must be between 0 and 1 (got {self.omega}).")

    @cached_property
    def weight(self) -> np.ndarray:
        return self.omega * self.u + (1 - self.omega) * self.v

    @cached_property
    def buyer_rank(self) -> np.ndarray:
        """Position of each supplier in the buyer's order, best first. Equal scores go to the supplier listed first."""
        return np.argsort(np.argsort(-self.u, axis=1, kind="stable"), axis=1, kind="stable")

    @cached_property
    def supplier_rank(self) -> np.ndarray:
        """Position of each buyer in the supplier's order, best first. Equal scores go to the buyer listed first."""
        return np.argsort(np.argsort(-self.v, axis=0, kind="stable"), axis=0, kind="stable")


@dataclass(frozen=True, eq=False)
class MatchingResult:
    """A checked matching: it respects the places and the acceptable pairs, and blocking holds the pairs that break it."""

    method: str
    matched: np.ndarray
    pairs: tuple[tuple[str, str], ...]
    buyer_total: float
    supplier_total: float
    objective: float
    blocking: tuple[tuple[str, str], ...]

    @property
    def is_stable(self) -> bool:
        return not self.blocking


def blocking_pairs(instance: MatchingInstance, matched: np.ndarray) -> tuple[tuple[str, str], ...]:
    """Acceptable pairs that are not matched although both would gain: each has a free place or a partner it likes less.

    Written directly from the definition and without the solvers' constraints, so it can check their results.
    """

    def gains(rank: np.ndarray, held: np.ndarray, places: int, candidate: int) -> bool:
        partners = np.flatnonzero(held)
        return places > 0 and (len(partners) < places or bool((rank[partners] > rank[candidate]).any()))

    return tuple(
        (buyer, supplier)
        for b, buyer in enumerate(instance.buyers)
        for s, supplier in enumerate(instance.suppliers)
        if instance.acceptable[b, s]
        and not matched[b, s]
        and gains(instance.buyer_rank[b], matched[b], instance.buyer_places[b], s)
        and gains(instance.supplier_rank[:, s], matched[:, s], instance.supplier_places[s], b)
    )


def check_matching(instance: MatchingInstance, matched: np.ndarray, method: str) -> MatchingResult:
    """Total the matching and look for blocking pairs. A matching that breaks the places or uses a refused pair is an error."""
    matched = np.asarray(matched, dtype=bool)
    if (matched & ~instance.acceptable).any():
        raise RuntimeError(f"{method} matched a pair that is not acceptable.")
    if (matched.sum(axis=1) > instance.buyer_places).any() or (matched.sum(axis=0) > instance.supplier_places).any():
        raise RuntimeError(f"{method} gave a company more partners than it has places.")
    return MatchingResult(
        method=method,
        matched=matched,
        pairs=tuple((instance.buyers[b], instance.suppliers[s]) for b, s in zip(*np.nonzero(matched))),
        buyer_total=float(instance.u[matched].sum()),
        supplier_total=float(instance.v[matched].sum()),
        objective=float(instance.weight[matched].sum()),
        blocking=blocking_pairs(instance, matched),
    )


def build_instance(
    scores: YearlyScores,
    method: str,
    terminated: pd.DataFrame,
    *,
    year_weights: Sequence[float] = YEAR_WEIGHTS,
    buyer_places: int | Mapping[str, int] = BUYER_PLACES,
    supplier_places: int | Mapping[str, int] = SUPPLIER_PLACES,
    omega: float = 0.5,
) -> MatchingInstance:
    """The market of the last year in scores. One ranking method gives both sides' satisfaction.

    terminated holds the pairs of Terminated_Pairs: a relationship that ended in or before the matching year is not
    started again. places is one number for everyone, or a number for each company.
    """
    u, v = scores.satisfaction(method, year_weights)
    ended = terminated[terminated["end_year"] <= scores.years[-1]]
    ended_pairs = set(zip(ended["buyer_id"], ended["supplier_id"]))

    def places(given: int | Mapping[str, int], ids: tuple[str, ...]) -> tuple[int, ...]:
        if not isinstance(given, Mapping):
            return (given,) * len(ids)
        missing = [company for company in ids if company not in given]
        if missing:
            raise ValueError(f"No number of places given for {', '.join(missing)}.")
        return tuple(given[company] for company in ids)

    return MatchingInstance(
        buyers=scores.buyers,
        suppliers=scores.suppliers,
        u=u,
        v=v,
        acceptable=np.array([[(b, s) not in ended_pairs for s in scores.suppliers] for b in scores.buyers]),
        buyer_places=places(buyer_places, scores.buyers),
        supplier_places=places(supplier_places, scores.suppliers),
        omega=omega,
    )
