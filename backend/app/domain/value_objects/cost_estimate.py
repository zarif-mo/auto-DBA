"""Cost estimate value object."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CostEstimate:
    """PostgreSQL planner cost estimate."""

    value: float

    def __post_init__(self) -> None:
        if self.value < 0:
            msg = f"Cost estimate must be non-negative, got {self.value}"
            raise ValueError(msg)

    def __str__(self) -> str:
        return f"{self.value:.2f}"
