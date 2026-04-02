"""Data model for task files in the vault state machine.

This module defines the Task dataclass representing files that flow
through the vault's folder-based state machine. Each task file has
YAML frontmatter with standardized fields that this model captures.

Task Lifecycle:
    Inbox → Needs_Action → Plans → Pending_Approval → Approved → In_Progress → Done
                                          ↓
                                      Rejected

Task Types:
    - email: Incoming email from Gmail watcher
    - file: Dropped file from filesystem watcher
    - system_alert: Internal system alert
    - manual: Manually created task

Usage:
    >>> from ai_employee.models.task import Task
    >>>
    >>> # Create a task
    >>> task = Task(
    ...     type='email',
    ...     created='2026-01-07T10:30:00Z',
    ...     status='pending',
    ...     priority='high',
    ...     source='gmail_watcher',
    ...     subject='Invoice Request',
    ... )
    >>>
    >>> # Serialize to frontmatter dict
    >>> data = task.to_frontmatter()
    >>>
    >>> # Deserialize from frontmatter dict
    >>> restored = Task.from_frontmatter(data)
    >>>
    >>> # Validate fields
    >>> errors = task.validate()
"""

from dataclasses import dataclass
from typing import Any, ClassVar


@dataclass
class Task:
    """Represents a task file in the vault state machine.

    Every file flowing through the vault (emails, dropped files, system alerts)
    is represented as a Task with standardized frontmatter. This dataclass
    models the common fields shared across all task types.

    The Task lifecycle follows the vault state machine:
        Inbox → Needs_Action → Plans → Pending_Approval → Approved → In_Progress → Done
                                              ↓
                                          Rejected

    Attributes:
        type: Kind of task (email, file, system_alert, manual).
        created: ISO-8601 UTC datetime when the task was created.
        status: Current state in the vault state machine.
        priority: Urgency level determining processing order.
        source: Component that created this task.
        domain: Optional domain classification ('personal' or 'business').
        task_id: Optional unique identifier for the task.
        subject: Optional human-readable title/subject.
        assigned_to: Optional assignee for the task.
        due_date: Optional ISO-8601 UTC deadline.
        completed_date: Optional ISO-8601 UTC completion timestamp.
        tags: Optional list of classification tags.

    Example:
        >>> task = Task(
        ...     type='email',
        ...     created='2026-01-07T10:30:00Z',
        ...     status='pending',
        ...     priority='high',
        ...     source='gmail_watcher',
        ...     subject='Invoice Request for January',
        ...     domain='business',
        ... )
        >>> data = task.to_frontmatter()
        >>> restored = Task.from_frontmatter(data)
        >>> restored.subject
        'Invoice Request for January'
    """

    # Required fields
    type: str
    created: str
    status: str
    priority: str
    source: str

    # Optional fields
    domain: str | None = None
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
        'accounting_audit',
        'linkedin_post',
        'twitter_post',
        'twitter_mention',
        'facebook_post',
        'instagram_post',
        'social_media_notification',
        'social_summary',
        'ceo_briefing',
        'create_invoice',
        'create_journal_entry',
        'scheduled_task',
        'research',
        'whatsapp',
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

    VALID_DOMAINS: ClassVar[list[str]] = [
        'personal',
        'business',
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

        Extracts known fields from the dictionary and ignores any
        unknown/type-specific fields (e.g., 'from', 'message_id').

        Args:
            data: Dictionary from parsed YAML frontmatter.

        Returns:
            Task instance populated from the dictionary.

        Raises:
            ValueError: If any required field is missing from the dict.

        Example:
            >>> data = {
            ...     'type': 'email',
            ...     'created': '2026-01-07T10:30:00Z',
            ...     'status': 'pending',
            ...     'priority': 'high',
            ...     'source': 'gmail_watcher',
            ...     'from': 'client@example.com',  # ignored
            ... }
            >>> task = Task.from_frontmatter(data)
            >>> task.type
            'email'
        """
        # Check for required fields
        required_fields = ['type', 'created', 'status', 'priority', 'source']
        missing_fields = [field for field in required_fields if field not in data]

        if missing_fields:
            raise ValueError(f'Missing required fields: {missing_fields}')

        # Extract required fields
        task_type = data['type']
        created = data['created']
        status = data['status']
        priority = data['priority']
        source = data['source']

        # Extract optional fields using .get() with defaults
        domain = data.get('domain')
        task_id = data.get('task_id')
        subject = data.get('subject')
        assigned_to = data.get('assigned_to')
        due_date = data.get('due_date')
        completed_date = data.get('completed_date')
        tags = data.get('tags')

        return cls(
            type=task_type,
            created=created,
            status=status,
            priority=priority,
            source=source,
            domain=domain,
            task_id=task_id,
            subject=subject,
            assigned_to=assigned_to,
            due_date=due_date,
            completed_date=completed_date,
            tags=tags,
        )

    def to_frontmatter(self) -> dict[str, Any]:
        """Serialize the Task to a frontmatter-compatible dictionary.

        All required fields are always included. Optional fields are
        only included if their value is not None.

        Returns:
            Dictionary suitable for passing to generate_frontmatter().

        Example:
            >>> task = Task(
            ...     type='email',
            ...     created='2026-01-07T10:30:00Z',
            ...     status='pending',
            ...     priority='high',
            ...     source='gmail_watcher',
            ... )
            >>> data = task.to_frontmatter()
            >>> 'subject' in data
            False
            >>> data['type']
            'email'
        """
        # Start with required fields
        result: dict[str, Any] = {
            'type': self.type,
            'created': self.created,
            'status': self.status,
            'priority': self.priority,
            'source': self.source,
        }

        # Add optional fields only if they are not None
        if self.domain is not None:
            result['domain'] = self.domain
        if self.task_id is not None:
            result['task_id'] = self.task_id
        if self.subject is not None:
            result['subject'] = self.subject
        if self.assigned_to is not None:
            result['assigned_to'] = self.assigned_to
        if self.due_date is not None:
            result['due_date'] = self.due_date
        if self.completed_date is not None:
            result['completed_date'] = self.completed_date
        if self.tags is not None:
            result['tags'] = self.tags

        return result

    def validate(self) -> list[str]:
        """Validate the task fields against allowed values.

        Returns:
            List of validation error messages. Empty list if all fields valid.

        Example:
            >>> task = Task(
            ...     type='invalid_type',
            ...     created='2026-01-07T10:30:00Z',
            ...     status='pending',
            ...     priority='high',
            ...     source='gmail_watcher',
            ... )
            >>> errors = task.validate()
            >>> 'type' in errors[0]
            True
        """
        errors: list[str] = []

        # Check type is valid
        if self.type not in self.VALID_TYPES:
            errors.append(f'Invalid type: {self.type}. Must be one of {self.VALID_TYPES}')

        # Check status is valid
        if self.status not in self.VALID_STATUSES:
            errors.append(f'Invalid status: {self.status}. Must be one of {self.VALID_STATUSES}')

        # Check priority is valid
        if self.priority not in self.VALID_PRIORITIES:
            errors.append(
                f'Invalid priority: {self.priority}. Must be one of {self.VALID_PRIORITIES}'
            )

        # Check domain is valid if set
        if self.domain is not None and self.domain not in self.VALID_DOMAINS:
            errors.append(f'Invalid domain: {self.domain}. Must be one of {self.VALID_DOMAINS}')

        # Check created is not empty
        if not self.created:
            errors.append('Created field cannot be empty')

        # Check source is not empty
        if not self.source:
            errors.append('Source field cannot be empty')

        return errors
