"""Severity value object."""

from dataclasses import dataclass
from enum import Enum


class SeverityLevel(str, Enum):
    """Allowed severity levels."""

    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    INFORMATIONAL = "Informational"


@dataclass(frozen=True, slots=True)
class Severity:
    """Immutable severity classification."""

    value: SeverityLevel

    @classmethod
    def critical(cls) -> "Severity":
        return cls(SeverityLevel.CRITICAL)

    @classmethod
    def high(cls) -> "Severity":
        return cls(SeverityLevel.HIGH)

    @classmethod
    def medium(cls) -> "Severity":
        return cls(SeverityLevel.MEDIUM)

    @classmethod
    def low(cls) -> "Severity":
        return cls(SeverityLevel.LOW)

    @classmethod
    def informational(cls) -> "Severity":
        return cls(SeverityLevel.INFORMATIONAL)

    @classmethod
    def from_string(cls, value: str) -> "Severity":
        return cls(SeverityLevel(value))

    @property
    def penalty_weight(self) -> int:
        """Default penalty weight for health scoring."""
        weights = {
            SeverityLevel.CRITICAL: 25,
            SeverityLevel.HIGH: 15,
            SeverityLevel.MEDIUM: 8,
            SeverityLevel.LOW: 3,
            SeverityLevel.INFORMATIONAL: 0,
        }
        return weights[self.value]

    def __str__(self) -> str:
        return self.value.value
