"""Partner scoring and matching input builder: turn workbook data into frozen matching inputs."""

from .builder import (
    DEFAULT_OMEGA,
    DEFAULT_VIKOR_V,
    DEFAULT_WEIGHT_SOURCE,
    LOW_DEGREE_CODE,
    MIN_DEGREE,
    SCORE_FLOOR,
    TIE_TOLERANCE,
    LowDegreeAcceptableSetError,
    MatchingInstance,
    TieDiagnostics,
    TieGroup,
    build_matching_instance,
    build_matching_instances,
    criterion_priority,
    order_with_tiebreak,
)
from .scores import METHODS, YEAR_WEIGHTS, YearlyScores, qualified_companies, yearly_scores

__all__ = [
    "DEFAULT_OMEGA",
    "DEFAULT_VIKOR_V",
    "DEFAULT_WEIGHT_SOURCE",
    "LOW_DEGREE_CODE",
    "MIN_DEGREE",
    "METHODS",
    "SCORE_FLOOR",
    "TIE_TOLERANCE",
    "YEAR_WEIGHTS",
    "LowDegreeAcceptableSetError",
    "MatchingInstance",
    "TieDiagnostics",
    "TieGroup",
    "YearlyScores",
    "build_matching_instance",
    "build_matching_instances",
    "criterion_priority",
    "order_with_tiebreak",
    "qualified_companies",
    "yearly_scores",
]
