"""Execution time value object."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ExecutionTime:
    """Duration in milliseconds."""

    milliseconds: float

    def __post_init__(self) -> None:
        if self.milliseconds < 0:
            msg = f"Execution time must be non-negative, got {self.milliseconds}"
            raise ValueError(msg)

    def __str__(self) -> str:
        return f"{self.milliseconds:.2f}ms"
