"""Data model for approval request files in the vault."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, ClassVar


@dataclass
class ApprovalRequest:
    """Represents an approval request file in the vault."""

    # Required fields
    action_type: str
    request_id: str
    created: str
    expires: str
    status: str
    risk_level: str
    description: str
    task_file: str

    # Optional fields
    plan_file: str | None = None
    reasoning: str | None = None
    proposed_action: dict[str, Any] | None = None
    approved_by: str | None = None
    approved_at: str | None = None
    rejected_reason: str | None = None

    VALID_ACTION_TYPES: ClassVar[list[str]] = [
        'send_email', 'create_file', 'modify_file',
        'delete_file', 'external_api', 'schedule_task',
    ]

    VALID_RISK_LEVELS: ClassVar[list[str]] = [
        'low', 'medium', 'high', 'critical',
    ]

    VALID_STATUSES: ClassVar[list[str]] = [
        'pending', 'approved', 'rejected', 'expired',
    ]

    @classmethod
    def from_frontmatter(cls, data: dict[str, Any]) -> 'ApprovalRequest':
        """Create from parsed frontmatter dict. Raises ValueError on missing fields."""
        ...

    def to_frontmatter(self) -> dict[str, Any]:
        """Serialize to frontmatter dict. Excludes None optional fields."""
        ...

    def validate(self) -> list[str]:
        """Return list of validation errors. Empty if valid."""
        ...

    def is_expired(self, now: datetime | None = None) -> bool:
        """Check if request has expired."""
        ...