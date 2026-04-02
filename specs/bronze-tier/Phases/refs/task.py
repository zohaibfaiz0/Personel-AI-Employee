
"""Data model for task files in the vault state machine.

Provided as a pattern reference for the ApprovalRequest model.
The ApprovalRequest follows the same structure:
- @dataclass with required + optional fields
- ClassVar for validation constants
- classmethod from_frontmatter for deserialization
- instance method to_frontmatter for serialization
- validate() returning list of error strings
"""

from dataclasses import dataclass
from typing import Any, ClassVar


@dataclass
class Task:
    """Represents a task file in the vault state machine."""

    # Required fields
    type: str
    created: str
    status: str
    priority: str
    source: str

    # Optional fields
    task_id: str | None = None
    subject: str | None = None
    assigned_to: str | None = None
    due_date: str | None = None
    completed_date: str | None = None
    tags: list[str] | None = None

    # Class variables (not instance fields)
    VALID_TYPES: ClassVar[list[str]] = [
        'email',
        'file',
        'system_alert',
        'manual',
    ]

    VALID_STATUSES: ClassVar[list[str]] = [
        'pending',
        'needs_action',
        'planned',
        'pending_approval',
        'approved',
        'in_progress',
        'done',
        'rejected',
    ]

    VALID_PRIORITIES: ClassVar[list[str]] = [
        'critical',
        'high',
        'medium',
        'low',
    ]

    PRIORITY_SORT_ORDER: ClassVar[dict[str, int]] = {
        'critical': 0,
        'high': 1,
        'medium': 2,
        'low': 3,
    }

    @classmethod
    def from_frontmatter(cls, data: dict[str, Any]) -> 'Task':
        """Create a Task from a parsed frontmatter dictionary.

        Args:
            data: Dictionary from parsed YAML frontmatter.

        Returns:
            Task instance populated from the dictionary.

        Raises:
            ValueError: If any required field is missing.
        """
        required = ['type', 'created', 'status', 'priority', 'source']
        missing = [f for f in required if f not in data]
        if missing:
            raise ValueError(f'Missing required fields: {", ".join(missing)}')

        return cls(
            type=data['type'],
            created=data['created'],
            status=data['status'],
            priority=data['priority'],
            source=data['source'],
            task_id=data.get('task_id'),
            subject=data.get('subject'),
            assigned_to=data.get('assigned_to'),
            due_date=data.get('due_date'),
            completed_date=data.get('completed_date'),
            tags=data.get('tags'),
        )

    def to_frontmatter(self) -> dict[str, Any]:
        """Serialize the Task to a frontmatter-compatible dictionary."""
        data: dict[str, Any] = {
            'type': self.type,
            'created': self.created,
            'status': self.status,
            'priority': self.priority,
            'source': self.source,
        }

        optional_fields = {
            'task_id': self.task_id,
            'subject': self.subject,
            'assigned_to': self.assigned_to,
            'due_date': self.due_date,
            'completed_date': self.completed_date,
            'tags': self.tags,
        }

        for key, value in optional_fields.items():
            if value is not None:
                data[key] = value

        return data

    def validate(self) -> list[str]:
        """Validate the task fields against allowed values."""
        errors: list[str] = []

        if self.type not in self.VALID_TYPES:
            errors.append(
                f'Invalid type: {self.type!r}. '
                f'Must be one of: {", ".join(self.VALID_TYPES)}'
            )
        if self.status not in self.VALID_STATUSES:
            errors.append(
                f'Invalid status: {self.status!r}. '
                f'Must be one of: {", ".join(self.VALID_STATUSES)}'
            )
        if self.priority not in self.VALID_PRIORITIES:
            errors.append(
                f'Invalid priority: {self.priority!r}. '
                f'Must be one of: {", ".join(self.VALID_PRIORITIES)}'
            )
        if not self.created:
            errors.append('created must not be empty')
        if not self.source:
            errors.append('source must not be empty')

        return errors
