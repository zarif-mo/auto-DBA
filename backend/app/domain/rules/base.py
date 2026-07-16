"""Rule engine core types."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol

from app.domain.entities.diagnostic_issue import DiagnosticIssue
from app.domain.entities.execution_plan import ExecutionPlan
from app.domain.entities.query_model import QueryModel
from app.domain.value_objects.confidence import Confidence
from app.domain.value_objects.severity import Severity


class RuleCategory(str, Enum):
    """Rule categories per specification."""

    SCAN = "Scan"
    JOIN = "Join"
    SORT = "Sort"
    AGGREGATE = "Aggregate"
    INDEX = "Index"
    STATISTICS = "Statistics"
    LOCKING = "Locking"
    PARALLELISM = "Parallelism"
    PLANNER = "Planner"
    SCHEMA = "Schema"
    CONFIGURATION = "Configuration"
    MAINTENANCE = "Maintenance"
    WORKLOAD = "Workload"


@dataclass(frozen=True, slots=True)
class RuleMetadata:
    """Immutable rule metadata."""

    identifier: str
    name: str
    category: RuleCategory
    version: str
    description: str
    author: str = "AutoDBA"
    enabled_by_default: bool = True


@dataclass(frozen=True, slots=True)
class RuleConfiguration:
    """Runtime rule configuration."""

    enabled: bool = True
    thresholds: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class PostgresMetadata:
    """Collected PostgreSQL metadata for rule context."""

    version: str = ""
    tables: dict[str, dict[str, Any]] = field(default_factory=dict)
    indexes: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    statistics: dict[str, dict[str, Any]] = field(default_factory=dict)
    settings: dict[str, str] = field(default_factory=dict)
    constraints: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    columns: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    runtime_statistics: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RuleContext:
    """Immutable context passed to every rule."""

    query_model: QueryModel
    execution_plan: ExecutionPlan
    metadata: PostgresMetadata
    configuration: dict[str, RuleConfiguration] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RuleResult:
    """Output of a single rule evaluation."""

    triggered: bool
    rule_identifier: str
    issue: DiagnosticIssue | None = None
    confidence: Confidence | None = None
    severity: Severity | None = None
    evidence: dict[str, Any] = field(default_factory=dict)
    execution_duration_ms: float = 0.0


class Rule(Protocol):
    """Rule interface contract."""

    @property
    def metadata(self) -> RuleMetadata: ...

    def evaluate(self, context: RuleContext) -> RuleResult: ...


# Category execution order per specification
CATEGORY_ORDER: list[RuleCategory] = [
    RuleCategory.SCAN,
    RuleCategory.JOIN,
    RuleCategory.STATISTICS,
    RuleCategory.PLANNER,
    RuleCategory.INDEX,
    RuleCategory.AGGREGATE,
    RuleCategory.CONFIGURATION,
    RuleCategory.SORT,
    RuleCategory.LOCKING,
    RuleCategory.PARALLELISM,
    RuleCategory.SCHEMA,
    RuleCategory.MAINTENANCE,
    RuleCategory.WORKLOAD,
]
