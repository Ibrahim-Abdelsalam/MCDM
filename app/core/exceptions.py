"""Custom typed exceptions for MCDM validation and computation errors."""

from __future__ import annotations


class MCDMValidationError(ValueError):
    """Base exception for all MCDM input validation and numerical errors."""


class DEMATELValidationError(MCDMValidationError):
    """Raised when DEMATEL input matrices or parameters fail validation."""


class SingularMatrixError(DEMATELValidationError):
    """Raised when (I - X) is singular or ill-conditioned in DEMATEL."""


class FuzzyTOPSISValidationError(MCDMValidationError):
    """Raised when Fuzzy TOPSIS inputs, fuzzy numbers, or weights fail validation."""


class OptimizationSolverError(RuntimeError):
    """Raised when an optimization solver (e.g., Gurobi) is unavailable or unlicensed."""
