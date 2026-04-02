"""Approval handler for creating approval request files.

This module provides the ApprovalHandler class that creates
properly formatted approval request files in /Pending_Approval.
Each file contains all details needed for a human to make an
approval decision, plus clear instructions for approving or
rejecting the proposed action.

Approval Lifecycle:
    Claude recommends action → ApprovalHandler creates request file
    → File appears in /Pending_Approval in Obsidian
    → Human reviews and moves to /Approved or /Rejected
    → Orchestrator detects and acts accordingly
    → Unacted requests expire after 24 hours → /Rejected

File Format:
    APPROVAL_REQUEST_<action_type>_<timestamp>.md

    Frontmatter fields from ApprovalRequest model.
    Body with: Proposed Action, Details, Risk Assessment,
    Claude's Reasoning, Source, Instructions.

Usage:
    >>> from ai_employee.actions.approval_handler import ApprovalHandler
    >>>
    >>> handler = ApprovalHandler(vault_manager, log_writer)
    >>> path = handler.create_approval_request(
    ...     action_type='send_email',
    ...     task_file='EMAIL_abc123.md',
    ...     description='Reply to client with invoice',
    ...     risk_level='medium',
    ...     reasoning='Client requested invoice.',
    ... )
"""

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from ai_employee.models.approval import ApprovalRequest
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.security import sanitize_filename
from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


class ApprovalHandler:
    """Creates approval request files for actions requiring human sign-off.

    When Claude recommends an action that needs approval, this handler
    creates a properly formatted Markdown file in /Pending_Approval.
    The file contains all details the human needs to make a decision,
    along with clear instructions for approving or rejecting.

    Approval Lifecycle:
        Created → /Pending_Approval → /Approved (human moves) → executed
                                    → /Rejected (human moves or expired)

    Expiry:
        Requests expire 24 hours after creation. The orchestrator
        automatically moves expired requests to /Rejected.

    Attributes:
        _vault_manager: VaultManager for file operations.
        _log_writer: LogWriter for audit logging.

    Example:
        >>> handler = ApprovalHandler(vault_manager, log_writer)
        >>> path = handler.create_approval_request(
        ...     action_type='send_email',
        ...     task_file='EMAIL_abc123_20260107.md',
        ...     plan_file='PLAN_abc123_20260107.md',
        ...     details={
        ...         'to': 'client@example.com',
        ...         'subject': 'Re: Invoice Request',
        ...         'body_preview': 'Please find attached...',
        ...         },
        ...     description='Send reply to client with invoice',
        ...     risk_level='medium',
        ...     reasoning='Client explicitly requested the invoice.',
        ... )
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Initialize the ApprovalHandler.

        Args:
            vault_manager: VaultManager instance for file operations.
            log_writer: LogWriter instance for audit logging.
        """
        self._vault_manager = vault_manager
        self._log_writer = log_writer
        self._logger = logging.getLogger('approval_handler')

    def create_approval_request(
        self,
        action_type: str,
        task_file: str,
        plan_file: str | None = None,
        details: dict[str, Any] | None = None,
        description: str = '',
        risk_level: str = 'medium',
        reasoning: str = '',
        draft: bool = False,
        drafted_by: str | None = None,
    ) -> Path:
        """Create an approval request file in /Pending_Approval.

        Builds an ApprovalRequest model, generates the Markdown content,
        writes the file to the vault, and logs the creation.

        Args:
            action_type: Type of action being requested (e.g., 'send_email',
                'create_file'). Must be a valid ApprovalRequest action type.
            task_file: Filename of the original task that triggered this
                request (e.g., 'EMAIL_abc123_20260107.md').
            plan_file: Filename of the plan file, if any.
            details: Dictionary of action-specific parameters (e.g.,
                email recipient, subject, body preview).
            description: Human-readable description of the proposed action.
            risk_level: Assessed risk level ('low', 'medium', 'high', 'critical').
            reasoning: Claude's reasoning for recommending this action.
            draft: If True, marks this as a draft from Cloud agent requiring
                Local agent review. Default False (backward compatible).
            drafted_by: Agent ID that created this draft (e.g., 'cloud-01').

        Returns:
            Path to the created approval request file.

        Example:
            >>> path = handler.create_approval_request(
            ...     action_type='send_email',
            ...     task_file='EMAIL_abc123.md',
            ...     description='Reply to client',
            ...     risk_level='medium',
            ...     reasoning='Client needs a response.',
            ... )
            >>> path.name
            'APPROVAL_REQUEST_send_email_..._20260107.md'
        """
        # Generate timestamps
        now = datetime.now(UTC)
        created = now.strftime('%Y-%m-%dT%H:%M:%SZ')
        expires = self._calculate_expiry(now)

        # Generate request ID and filename
        request_id = self._generate_request_id(action_type, task_file)
        filename = self._generate_filename(action_type, request_id)

        # Create ApprovalRequest model instance
        approval = ApprovalRequest(
            action_type=action_type,
            request_id=request_id,
            created=created,
            expires=expires,
            status='pending',
            risk_level=risk_level,
            description=description,
            task_file=task_file,
            plan_file=plan_file,
            reasoning=reasoning if reasoning else None,
            proposed_action=details,
        )

        # Validate the model (log warnings but don't block)
        errors = approval.validate()
        if errors:
            self._logger.warning(
                'Approval request validation errors: %s',
                ', '.join(errors),
            )

        # Convert to frontmatter dict
        metadata = approval.to_frontmatter()

        # Add draft markers if this is a cloud agent draft
        if draft:
            metadata['draft'] = True
            if drafted_by:
                metadata['drafted_by'] = drafted_by

        # Generate body
        body = self._create_approval_body(
            action_type,
            description,
            details,
            risk_level,
            reasoning,
            expires,
            task_file,
            plan_file,
            draft=draft,
            drafted_by=drafted_by,
        )

        # Generate full content
        content = generate_frontmatter(metadata, body)

        # Write file
        filepath = self._vault_manager.write_task_file(filename, content, 'Pending_Approval')

        # Log the creation
        self._log_writer.log_action(
            component='approval_handler',
            action='create_approval_request',
            result='success',
            output_data={
                'file': filename,
                'action_type': action_type,
                'risk_level': risk_level,
                'task_file': task_file,
            },
        )

        return filepath

    def _create_approval_body(
        self,
        action_type: str,
        description: str,
        details: dict[str, Any] | None,
        risk_level: str,
        reasoning: str,
        expires: str,
        task_file: str,
        plan_file: str | None,
        draft: bool = False,
        drafted_by: str | None = None,
    ) -> str:
        """Generate the Markdown body for an approval request file.

        Creates a human-readable body with all the information needed
        to make an approval decision, plus clear instructions.

        Args:
            action_type: Type of action being requested.
            description: Human-readable action description.
            details: Action-specific parameters dict.
            risk_level: Risk assessment level.
            reasoning: Claude's reasoning for the recommendation.
            expires: ISO-8601 expiry timestamp.
            task_file: Original task filename.
            plan_file: Plan filename, if any.
            draft: Whether this is a draft from Cloud agent.
            drafted_by: Agent ID that created this draft.

        Returns:
            Markdown body string.
        """
        lines: list[str] = []

        # Add draft prefix to description if this is a draft
        if draft:
            lines.append(f'# Approval Request: {action_type.replace("_", " ").title()} [DRAFT]')
        else:
            lines.append(f'# Approval Request: {action_type.replace("_", " ").title()}')
        lines.append('')

        # Add draft notice if this is a cloud agent draft
        if draft:
            lines.append('## Draft Notice')
            lines.append('')
            lines.append('> **This action was drafted by the Cloud agent.**')
            if drafted_by:
                lines.append(f'> **Agent ID:** {drafted_by}')
            lines.append('>')
            lines.append('> Review and approve to execute via the Local agent.')
            lines.append('')

        lines.append('## Proposed Action')
        lines.append('')
        lines.append(description if description else 'No description provided.')
        lines.append('')

        if details:
            lines.append('## Details')
            lines.append('')
            for key, value in details.items():
                display_key = key.replace('_', ' ').title()
                lines.append(f'- **{display_key}:** {value}')
            lines.append('')

        lines.append('## Risk Assessment')
        lines.append('')
        lines.append(f'- **Risk Level:** {risk_level}')
        lines.append('')

        if reasoning:
            lines.append("## Claude's Reasoning")
            lines.append('')
            lines.append(reasoning)
            lines.append('')

        lines.append('## Source')
        lines.append('')
        lines.append(f'- **Task File:** {task_file}')
        if plan_file:
            lines.append(f'- **Plan File:** {plan_file}')
        lines.append('')

        lines.append('## Instructions')
        lines.append('')
        lines.append('- ✅ To **approve**: Move this file to the `/Approved` folder')
        lines.append('- ❌ To **reject**: Move this file to the `/Rejected` folder')
        lines.append(f'- ⏰ This request **expires** at {expires} (24 hours from creation)')
        lines.append('')

        return '\n'.join(lines)

    def _generate_filename(self, action_type: str, request_id: str) -> str:
        """Generate the filename for an approval request file.

        Args:
            action_type: Type of action.
            request_id: Unique request ID.

        Returns:
            Filename string following the pattern:
            APPROVAL_REQUEST_<action_type>_<date>.md

        Example:
            >>> handler._generate_filename('send_email', 'APPROVAL_send_email_abc123_20260107')
            'APPROVAL_REQUEST_send_email_20260107T103500Z.md'
        """
        timestamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')
        sanitized_type = sanitize_filename(action_type)
        return f'APPROVAL_REQUEST_{sanitized_type}_{timestamp}.md'

    def _generate_request_id(self, action_type: str, task_file: str) -> str:
        """Generate a unique request ID for an approval request.

        Args:
            action_type: Type of action.
            task_file: Original task filename.

        Returns:
            Request ID string.

        Example:
            >>> handler._generate_request_id('send_email', 'EMAIL_abc123_20260107.md')
            'APPROVAL_send_email_EMAIL_abc123_20260107_...'
        """
        task_stem = Path(task_file).stem
        timestamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')
        return f'APPROVAL_{action_type}_{task_stem}_{timestamp}'

    def _calculate_expiry(self, created: datetime) -> str:
        """Calculate the expiry timestamp (created + 24 hours).

        Args:
            created: Creation datetime (timezone-aware UTC).

        Returns:
            ISO-8601 expiry timestamp string.

        Example:
            >>> from datetime import datetime, timezone
            >>> created = datetime(2026, 1, 7, 10, 35, 0, tzinfo=timezone.utc)
            >>> handler._calculate_expiry(created)
            '2026-01-08T10:35:00Z'
        """
        expiry = created + timedelta(hours=24)
        return expiry.strftime('%Y-%m-%dT%H:%M:%SZ')
