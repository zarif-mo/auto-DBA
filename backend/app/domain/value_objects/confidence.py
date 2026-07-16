"""Confidence value object."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Confidence:
    """Integer confidence score between 0 and 100."""

    value: int

    def __post_init__(self) -> None:
        if not 0 <= self.value <= 100:
            msg = f"Confidence must be between 0 and 100, got {self.value}"
            raise ValueError(msg)

    @classmethod
    def from_ratio(cls, numerator: float, denominator: float) -> "Confidence":
        """Compute confidence from a ratio clamped to 0-100."""
        if denominator <= 0:
            return cls(50)
        ratio = min(1.0, max(0.0, numerator / denominator))
        return cls(int(ratio * 100))

    def effective_penalty(self, base_penalty: int) -> float:
        """Apply confidence adjustment to a penalty."""
        return base_penalty * (self.value / 100.0)

    def __str__(self) -> str:
        return str(self.value)
