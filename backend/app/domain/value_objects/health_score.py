"""Health score value object."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HealthScore:
    """Normalized health score between 0 and 100."""

    value: int

    def __post_init__(self) -> None:
        if not 0 <= self.value <= 100:
            msg = f"Health score must be between 0 and 100, got {self.value}"
            raise ValueError(msg)

    @classmethod
    def perfect(cls) -> "HealthScore":
        return cls(100)

    @classmethod
    def from_penalty(cls, total_penalty: float) -> "HealthScore":
        """Compute score from accumulated penalty."""
        score = max(0, min(100, int(100 - total_penalty)))
        return cls(score)

    @property
    def label(self) -> str:
        """Human-readable health label."""
        if self.value >= 90:
            return "Excellent"
        if self.value >= 80:
            return "Good"
        if self.value >= 70:
            return "Fair"
        if self.value >= 50:
            return "Poor"
        return "Critical"

    def __str__(self) -> str:
        return str(self.value)
