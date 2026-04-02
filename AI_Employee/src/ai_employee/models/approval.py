"""Data model for approval request files in the vault.

This module defines the ApprovalRequest dataclass representing files
in the /Pending_Approval folder. When Claude recommends an action that
needs human sign-off, an approval request is created. The human reviews
it in Obsidian and approves (move to /Approved) or rejects (move to
/Rejected). Unacted requests expire after 24 hours.

Approval Lifecycle:
    Created → Pending_Approval → Approved → In_Progress → Done
                     ↓
                 Rejected (manual or expired)

Action Types:
    - send_email: Compose and send an email
    - create_file: Create a new file in the vault
    - modify_file: Modify an existing file
    - delete_file: Delete a file
    - external_api: Call an external API
    - schedule_task: Schedule a future task

Risk Levels:
    - low: No external impact, easily reversible
    - medium: External communication or moderate changes
    - high: Financial impact or irreversible changes
    - critical: Requires immediate attention, major impact

Usage:
    >>> from ai_employee.models.approval import ApprovalRequest
    >>>
    >>> # Create a request
    >>> request = ApprovalRequest(
    ...     action_type='send_email',
    ...     request_id='APPROVAL_send_email_abc123_20260107',
    ...     created='2026-01-07T10:35:00Z',
    ...     expires='2026-01-08T10:35:00Z',
    ...     status='pending',
    ...     risk_level='medium',
    ...     description='Send reply to client',
    ...     task_file='EMAIL_abc123_20260107.md',
    ... )
    >>>
    >>> # Serialize to frontmatter dict
    >>> data = request.to_frontmatter()
    >>>
    >>> # Deserialize from frontmatter dict
    >>> restored = ApprovalRequest.from_frontmatter(data)
    >>>
    >>> # Check expiry
    >>> request.is_expired()
    True  # if past expires timestamp
    >>>
    >>> # Validate fields
    >>> errors = request.validate()
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, ClassVar


@dataclass
class ApprovalRequest:
    """Represents an approval request file in the vault.

    When the AI system recommends an action that requires human sign-off,
    it creates an ApprovalRequest file in /Pending_Approval. The human
    reviews the request in Obsidian and approves or rejects it by moving
    the file to the appropriate folder.

    Requests that are not acted upon within 24 hours are automatically
    moved to /Rejected with reason 'expired'.

    Attributes:
        action_type: Kind of action being requested.
        request_id: Unique identifier for this request.
        created: ISO-8601 UTC datetime when the request was created.
        expires: ISO-8601 UTC datetime when the request expires.
        status: Current status of the request.
        risk_level: Assessed risk level of the proposed action.
        description: Human-readable description of the proposed action.
        task_file: Filename of the original task that triggered this request.
        plan_file: Filename of the plan file (optional).
        reasoning: Claude's reasoning for recommending this action (optional).
        proposed_action: Dictionary of action-specific parameters (optional).
        approved_by: Who approved the request (optional).
        approved_at: ISO-8601 UTC datetime of approval (optional).
        rejected_reason: Reason for rejection (optional).

    Example:
        >>> request = ApprovalRequest(
        ...     action_type='send_email',
        ...     request_id='APPROVAL_send_email_abc123_20260107',
        ...     created='2026-01-07T10:35:00Z',
        ...     expires='2026-01-08T10:35:00Z',
        ...     status='pending',
        ...     risk_level='medium',
        ...     description='Send reply to client',
        ...     task_file='EMAIL_abc123_20260107.md',
        ... )
        >>> request.is_expired()
        True  # if current time is past expires
    """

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

    # Class variables (not instance fields)
    VALID_ACTION_TYPES: ClassVar[list[str]] = [
        'send_email',
        'create_file',
        'modify_file',
        'delete_file',
        'external_api',
        'schedule_task',
        'create_invoice',
        'create_journal_entry',
        'linkedin_post',
        'twitter_post',
        'facebook_post',
        'instagram_post',
        'send_whatsapp',
    ]

    VALID_RISK_LEVELS: ClassVar[list[str]] = [
        'low',
        'medium',
        'high',
        'critical',
    ]

    VALID_STATUSES: ClassVar[list[str]] = [
        'pending',
        'approved',
        'rejected',
        'expired',
    ]

    @classmethod
    def from_frontmatter(cls, data: dict[str, Any]) -> 'ApprovalRequest':
        """Create an ApprovalRequest from a parsed frontmatter dictionary.

        Extracts known fields from the dictionary and ignores any
        unknown fields.

        Args:
            data: Dictionary from parsed YAML frontmatter.

        Returns:
            ApprovalRequest instance populated from the dictionary.

        Raises:
            ValueError: If any required field is missing from the dict.

        Example:
            >>> data = {
            ...     'action_type': 'send_email',
            ...     'request_id': 'APPROVAL_001',
            ...     'created': '2026-01-07T10:35:00Z',
            ...     'expires': '2026-01-08T10:35:00Z',
            ...     'status': 'pending',
            ...     'risk_level': 'medium',
            ...     'description': 'Send reply email',
            ...     'task_file': 'EMAIL_abc123.md',
            ... }
            >>> request = ApprovalRequest.from_frontmatter(data)
            >>> request.action_type
            'send_email'
        """
        # Check for required fields
        required_fields = [
            'action_type',
            'request_id',
            'created',
            'expires',
            'status',
            'risk_level',
            'description',
            'task_file',
        ]
        missing_fields = [field for field in required_fields if field not in data]

        if missing_fields:
            raise ValueError(f'Missing required fields: {missing_fields}')

        # Extract required fields
        action_type = data['action_type']
        request_id = data['request_id']
        created = data['created']
        expires = data['expires']
        status = data['status']
        risk_level = data['risk_level']
        description = data['description']
        task_file = data['task_file']

        # Extract optional fields using .get() with defaults
        plan_file = data.get('plan_file')
        reasoning = data.get('reasoning')
        proposed_action = data.get('proposed_action')
        approved_by = data.get('approved_by')
        approved_at = data.get('approved_at')
        rejected_reason = data.get('rejected_reason')

        return cls(
            action_type=action_type,
            request_id=request_id,
            created=created,
            expires=expires,
            status=status,
            risk_level=risk_level,
            description=description,
            task_file=task_file,
            plan_file=plan_file,
            reasoning=reasoning,
            proposed_action=proposed_action,
            approved_by=approved_by,
            approved_at=approved_at,
            rejected_reason=rejected_reason,
        )

    def to_frontmatter(self) -> dict[str, Any]:
        """Serialize the ApprovalRequest to a frontmatter-compatible dictionary.

        All required fields are always included. Optional fields are
        only included if their value is not None.

        Returns:
            Dictionary suitable for passing to generate_frontmatter().

        Example:
            >>> request = ApprovalRequest(
            ...     action_type='send_email',
            ...     request_id='APPROVAL_001',
            ...     created='2026-01-07T10:35:00Z',
            ...     expires='2026-01-08T10:35:00Z',
            ...     status='pending',
            ...     risk_level='medium',
            ...     description='Send reply',
            ...     task_file='EMAIL_abc123.md',
            ... )
            >>> data = request.to_frontmatter()
            >>> 'plan_file' in data
            False
            >>> data['action_type']
            'send_email'
        """
        # Start with required fields
        result: dict[str, Any] = {
            'action_type': self.action_type,
            'request_id': self.request_id,
            'created': self.created,
            'expires': self.expires,
            'status': self.status,
            'risk_level': self.risk_level,
            'description': self.description,
            'task_file': self.task_file,
        }

        # Add optional fields only if they are not None
        if self.plan_file is not None:
            result['plan_file'] = self.plan_file
        if self.reasoning is not None:
            result['reasoning'] = self.reasoning
        if self.proposed_action is not None:
            result['proposed_action'] = self.proposed_action
        if self.approved_by is not None:
            result['approved_by'] = self.approved_by
        if self.approved_at is not None:
            result['approved_at'] = self.approved_at
        if self.rejected_reason is not None:
            result['rejected_reason'] = self.rejected_reason

        return result

    def validate(self) -> list[str]:
        """Validate the approval request fields against allowed values.

        Returns:
            List of validation error messages. Empty list if all fields valid.

        Example:
            >>> request = ApprovalRequest(
            ...     action_type='invalid_action',
            ...     request_id='APPROVAL_001',
            ...     created='2026-01-07T10:35:00Z',
            ...     expires='2026-01-08T10:35:00Z',
            ...     status='pending',
            ...     risk_level='medium',
            ...     description='Test',
            ...     task_file='test.md',
            ... )
            >>> errors = request.validate()
            >>> 'action_type' in errors[0]
            True
        """
        errors: list[str] = []

        # Check action_type is valid
        if self.action_type not in self.VALID_ACTION_TYPES:
            errors.append(
                f'Invalid action_type: {self.action_type}. Must be one of {self.VALID_ACTION_TYPES}'
            )

        # Check risk_level is valid
        if self.risk_level not in self.VALID_RISK_LEVELS:
            errors.append(
                f'Invalid risk_level: {self.risk_level}. Must be one of {self.VALID_RISK_LEVELS}'
            )

        # Check status is valid
        if self.status not in self.VALID_STATUSES:
            errors.append(f'Invalid status: {self.status}. Must be one of {self.VALID_STATUSES}')

        # Check required string fields are not empty
        if not self.request_id:
            errors.append('request_id (Request ID) field cannot be empty')
        if not self.created:
            errors.append('created (Created) field cannot be empty')
        if not self.expires:
            errors.append('expires (Expires) field cannot be empty')
        if not self.description:
            errors.append('description (Description) field cannot be empty')
        if not self.task_file:
            errors.append('task_file (Task file) field cannot be empty')

        return errors

    def is_expired(self, now: datetime | None = None) -> bool:
        """Check whether this approval request has expired.

        Compares the expires timestamp against the current UTC time
        (or a provided reference time for testing).

        Args:
            now: Reference time for comparison. Defaults to current UTC time.
                Accepts both timezone-aware and naive datetimes.
                If naive, it is assumed to be UTC.

        Returns:
            True if the current time is past the expiry timestamp.

        Example:
            >>> from datetime import datetime, timezone
            >>> request = ApprovalRequest(
            ...     action_type='send_email',
            ...     request_id='APPROVAL_001',
            ...     created='2026-01-07T10:35:00Z',
            ...     expires='2026-01-08T10:35:00Z',
            ...     status='pending',
            ...     risk_level='medium',
            ...     description='Test',
            ...     task_file='test.md',
            ... )
            >>> future = datetime(2026, 1, 9, tzinfo=timezone.utc)
            >>> request.is_expired(now=future)
            True
            >>> past = datetime(2026, 1, 7, 12, 0, 0, tzinfo=timezone.utc)
            >>> request.is_expired(now=past)
            False
        """
        if now is None:
            now = datetime.now(UTC)
        else:
            # If datetime is naive (no timezone), assume it's UTC
            if now.tzinfo is None:
                now = now.replace(tzinfo=UTC)

        try:
            # Handle 'Z' suffix in ISO format by replacing with '+00:00'
            expires_str = self.expires.replace('Z', '+00:00')
            expires_dt = datetime.fromisoformat(expires_str)
        except ValueError:
            # If expires cannot be parsed, return False (don't crash)
            return False

        # Compare now with the expiry timestamp
        return now >= expires_dt
