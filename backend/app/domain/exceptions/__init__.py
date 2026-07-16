"""Canonical domain exception exports."""

from app.domain.exceptions.domain_errors import (
    AnalysisImmutableError,
    AnalysisNotFoundError,
    BenchmarkNotFoundError,
    ConnectionNotFoundError,
    DomainError,
    InvalidStatusTransitionError,
    ParserError,
    ReportNotFoundError,
    RuleNotFoundError,
    SqlValidationError,
    ValidationError,
)

__all__ = [
    "AnalysisImmutableError",
    "AnalysisNotFoundError",
    "BenchmarkNotFoundError",
    "ConnectionNotFoundError",
    "DomainError",
    "InvalidStatusTransitionError",
    "ParserError",
    "ReportNotFoundError",
    "RuleNotFoundError",
    "SqlValidationError",
    "ValidationError",
]
