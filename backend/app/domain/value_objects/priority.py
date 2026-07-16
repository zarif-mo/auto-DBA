"""Priority value object."""

from dataclasses import dataclass
from enum import Enum


class PriorityLevel(str, Enum):
    """Allowed priority levels."""

    IMMEDIATE = "Immediate"
    SOON = "Soon"
    PLANNED = "Planned"
    OPTIONAL = "Optional"


@dataclass(frozen=True, slots=True)
class Priority:
    """Immutable priority classification."""

    value: PriorityLevel

    @classmethod
    def immediate(cls) -> "Priority":
        return cls(PriorityLevel.IMMEDIATE)

    @classmethod
    def soon(cls) -> "Priority":
        return cls(PriorityLevel.SOON)

    @classmethod
    def planned(cls) -> "Priority":
        return cls(PriorityLevel.PLANNED)

    @classmethod
    def optional(cls) -> "Priority":
        return cls(PriorityLevel.OPTIONAL)

    @classmethod
    def from_string(cls, value: str) -> "Priority":
        return cls(PriorityLevel(value))

    def __str__(self) -> str:
        return self.value.value
