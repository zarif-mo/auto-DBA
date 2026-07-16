"""Recommendation entity."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from uuid import UUID

from app.domain.value_objects.confidence import Confidence


class RecommendationCategory(str, Enum):
    """Recommendation categories."""

    INDEX = "Index"
    QUERY_REWRITE = "Query Rewrite"
    STATISTICS = "Statistics"
    MAINTENANCE = "Maintenance"
    CONFIGURATION = "Configuration"
    PARTITIONING = "Partitioning"
    SCHEMA = "Schema"


class ExpectedImpact(str, Enum):
    """Expected impact levels."""

    VERY_HIGH = "Very High"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    UNKNOWN = "Unknown"


class ImplementationDifficulty(str, Enum):
    """Implementation difficulty levels."""

    EASY = "Easy"
    MODERATE = "Moderate"
    DIFFICULT = "Difficult"


@dataclass(frozen=True, slots=True)
class Recommendation:
    """Optimization proposal."""

    recommendation_id: UUID
    title: str
    description: str
    category: RecommendationCategory
    confidence: Confidence
    expected_impact: ExpectedImpact
    implementation_difficulty: ImplementationDifficulty
    rationale: str
    related_issue_ids: tuple[UUID, ...] = field(default_factory=tuple)
    implementation_sql: str | None = None
    explanation_chain: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "recommendationId": str(self.recommendation_id),
            "title": self.title,
            "description": self.description,
            "category": self.category.value,
            "confidence": self.confidence.value,
            "expectedImpact": self.expected_impact.value,
            "implementationDifficulty": self.implementation_difficulty.value,
            "rationale": self.rationale,
            "relatedIssueIds": [str(i) for i in self.related_issue_ids],
            "implementationSql": self.implementation_sql,
            "explanationChain": self.explanation_chain,
        }
