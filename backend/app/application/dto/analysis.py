"""Framework-independent analysis input."""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class AnalyzeQueryCommand:
    """Inputs required to synchronously analyze one SQL statement."""

    connection_id: UUID
    sql: str
    analyze: bool = True
