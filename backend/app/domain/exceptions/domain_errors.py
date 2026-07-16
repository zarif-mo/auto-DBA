"""Domain exceptions."""

from dataclasses import dataclass


@dataclass(frozen=True)
class DomainError(Exception):
    """Base domain error."""

    code: str
    message: str

    def __str__(self) -> str:
        return self.message


class ValidationError(DomainError):
    """Domain validation failure."""


class AnalysisNotFoundError(DomainError):
    """Analysis entity not found."""


class ConnectionNotFoundError(DomainError):
    """Connection entity not found."""


class ReportNotFoundError(DomainError):
    """Report entity not found."""


class RuleNotFoundError(DomainError):
    """Rule not found."""


class BenchmarkNotFoundError(DomainError):
    """Benchmark not found."""


class AnalysisImmutableError(DomainError):
    """Attempt to modify completed analysis."""


class InvalidStatusTransitionError(DomainError):
    """Invalid analysis lifecycle transition."""


class SqlValidationError(DomainError):
    """Unsafe or invalid SQL submitted for analysis."""


class ParserError(DomainError):
    """Execution plan parsing failure."""
