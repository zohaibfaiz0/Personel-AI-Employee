"""LinkedIn watcher for monitoring LinkedIn interactions.

This module implements the LinkedInWatcher, which polls for new
LinkedIn interactions (messages, comments, connection requests)
and creates task files in the vault's /Inbox folder.

In the Bronze/Silver tier, this uses a mocked API for demonstration.
In production, it would integrate with the LinkedIn API.

Detected Events:
    - New messages (DMs)
    - New comments on posts
    - Connection requests
    - Post engagements (likes, shares)

Generated File Format:
    LINKEDIN_<event_type>_<timestamp>.md with frontmatter containing
    type, created, status, priority, source, event_type, details.

Usage:
    >>> watcher = LinkedInWatcher(
    ...     vault_manager=vm,
    ...     log_writer=lw,
    ...     check_interval=300,  # 5 minutes
    ... )
    >>> watcher.run()  # Blocks, polls every 5 minutes
"""

from __future__ import annotations

import logging
import os
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from ai_employee.exceptions import TransientError
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.watchers.base_watcher import BaseWatcher

if TYPE_CHECKING:
    from pathlib import Path

    from ai_employee.utils.logging_config import LogWriter
    from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


class LinkedInWatcher(BaseWatcher):
    """Watches LinkedIn for new interactions and creates task files.

    Polls for new LinkedIn interactions at regular intervals and
    creates Markdown task files in the vault's /Inbox folder for
    the orchestrator to process.

    In the current implementation, this uses a mocked API that
    simulates LinkedIn interactions for testing. Set LINKEDIN_ENABLED=true
    and provide LINKEDIN_ACCESS_TOKEN for real API integration.

    Detected Event Types:
    - message: Direct message received
    - comment: Comment on your post
    - connection: Connection request received
    - engagement: Like/share on your post

    Attributes:
        _enabled: Whether LinkedIn API is enabled.
        _access_token: LinkedIn OAuth access token.
        _processed_ids: Set of already-processed interaction IDs.
        _processed_ids_path: Path to the processed IDs JSON file.

    Example:
        >>> watcher = LinkedInWatcher(
        ...     vault_manager=vm,
        ...     log_writer=lw,
        ...     check_interval=300,
        ... )
        >>> watcher.run()  # Polls every 5 minutes
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        check_interval: int = 300,
    ) -> None:
        """Initialize the LinkedInWatcher.

        Args:
            vault_manager: VaultManager instance for file operations.
            log_writer: LogWriter instance for audit logging.
            check_interval: Seconds between polls. Defaults to 300 (5 min).
        """
        super().__init__(vault_manager, log_writer, check_interval, 'linkedin_watcher')

        self._enabled = os.environ.get('LINKEDIN_ENABLED', 'false').lower() == 'true'
        self._access_token = os.environ.get('LINKEDIN_ACCESS_TOKEN', '')

        # Processed IDs tracking
        self._processed_ids_path = (
            vault_manager.vault_path / '.internal' / 'linkedin_processed_ids.json'
        )
        self._processed_ids: set[str] = self._load_processed_ids()

        logger.info(
            'LinkedInWatcher initialized (enabled=%s)',
            self._enabled,
        )

    def check_for_updates(self) -> list[dict[str, Any]]:
        """Poll for new LinkedIn interactions.

        Queries the LinkedIn API (or mock) for new interactions,
        filters out already-processed items, and returns details.

        Returns:
            List of interaction detail dicts.
            Empty list if no new interactions.

        Raises:
            TransientError: On API errors.
        """
        try:
            # Get all interactions
            interactions = self._fetch_interactions()

            # Filter out already processed
            new_interactions = [i for i in interactions if i.get('id') not in self._processed_ids]

            return new_interactions

        except Exception as e:
            raise TransientError(f'LinkedIn API error: {e}') from e

    def create_action_file(self, item: dict[str, Any]) -> Path:
        """Create a task file in /Inbox for a LinkedIn interaction.

        Args:
            item: Interaction detail dict from check_for_updates().

        Returns:
            Path to the created task file.
        """
        event_type = item.get('type', 'unknown')
        event_id = item.get('id', 'unknown')
        timestamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')

        # Build filename
        filename = f'LINKEDIN_{event_type}_{timestamp}.md'

        # Derive priority
        priority = self._derive_priority(item)

        # Build frontmatter
        metadata = {
            'type': 'linkedin',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'pending',
            'priority': priority,
            'source': 'linkedin_watcher',
            'event_type': event_type,
            'event_id': event_id,
        }

        # Build body based on event type
        body = self._build_body(item, event_type)

        # Generate and write file
        content = generate_frontmatter(metadata, body)
        filepath = self._vault_manager.write_task_file(filename, content, 'Inbox')

        # Mark as processed
        self._mark_as_processed(event_id)

        return filepath

    def _fetch_interactions(self) -> list[dict[str, Any]]:
        """Fetch LinkedIn interactions from API.

        If LINKEDIN_ENABLED=false, returns mock data for testing.
        If LINKEDIN_ENABLED=true, calls real LinkedIn API.

        Returns:
            List of interaction dicts.
        """
        if not self._enabled:
            return self._mock_interactions()

        if not self._access_token:
            logger.warning('LinkedIn enabled but no access token configured')
            return []

        # Real API implementation would go here
        # For now, return mock data
        logger.info('Fetching LinkedIn interactions (API not implemented)')
        return []

    def _mock_interactions(self) -> list[dict[str, Any]]:
        """Generate mock LinkedIn interactions for testing.

        Returns:
            List of mock interaction dicts.
        """
        # Return empty list by default - in tests or demos,
        # this could return sample data
        return []

    def _derive_priority(self, item: dict[str, Any]) -> str:
        """Derive task priority from interaction type.

        Args:
            item: Interaction detail dict.

        Returns:
            Priority string: 'critical', 'high', 'medium', or 'low'.
        """
        event_type = item.get('type', '')
        is_urgent = item.get('urgent', False)

        if is_urgent:
            return 'critical'

        priority_map = {
            'message': 'high',
            'connection': 'medium',
            'comment': 'medium',
            'engagement': 'low',
        }

        return priority_map.get(event_type, 'low')

    def _build_body(self, item: dict[str, Any], event_type: str) -> str:
        """Build the Markdown body for an interaction task file.

        Args:
            item: Interaction detail dict.
            event_type: Type of interaction.

        Returns:
            Markdown body string.
        """
        timestamp = item.get('timestamp', 'unknown')
        sender = item.get('sender', 'Unknown')
        content = item.get('content', '')

        headers = {
            'message': '# New LinkedIn Message',
            'comment': '# New Comment on Your Post',
            'connection': '# New Connection Request',
            'engagement': '# New Engagement on Your Post',
        }

        header = headers.get(event_type, '# LinkedIn Interaction')
        event_title = event_type.replace('_', ' ').title()

        body_lines = [
            header,
            '',
            f'**Type:** {event_title}',
            f'**From:** {sender}',
            f'**Time:** {timestamp}',
            '',
            '## Content',
            '',
            content[:500] if content else '(No content)',
            '',
            '## Suggested Actions',
            '',
        ]

        # Add type-specific suggestions
        if event_type == 'message':
            body_lines.extend(
                [
                    '- [ ] Read and analyze the message',
                    '- [ ] Draft appropriate response',
                    '- [ ] Determine if follow-up tasks are needed',
                ]
            )
        elif event_type == 'comment':
            body_lines.extend(
                [
                    '- [ ] Read the comment',
                    '- [ ] Decide if a reply is needed',
                    '- [ ] Draft reply if appropriate',
                ]
            )
        elif event_type == 'connection':
            body_lines.extend(
                [
                    '- [ ] Review connection request',
                    "- [ ] Check sender's profile",
                    '- [ ] Accept or decline with optional message',
                ]
            )
        else:
            body_lines.extend(
                [
                    '- [ ] Review engagement',
                    '- [ ] Consider thanking for engagement',
                ]
            )

        return '\n'.join(body_lines)

    def _load_processed_ids(self) -> set[str]:
        """Load processed interaction IDs from persistent storage.

        Returns:
            Set of processed ID strings.
        """
        import json

        if not self._processed_ids_path.exists():
            return set()

        try:
            with self._processed_ids_path.open('r', encoding='utf-8') as f:
                ids_list = json.load(f)
            return set(ids_list)
        except (OSError, json.JSONDecodeError) as e:
            logger.warning('Failed to load processed IDs: %s', e)
            return set()

    def _save_processed_ids(self) -> None:
        """Save processed interaction IDs to persistent storage."""
        import json

        self._processed_ids_path.parent.mkdir(parents=True, exist_ok=True)

        with self._processed_ids_path.open('w', encoding='utf-8') as f:
            json.dump(sorted(self._processed_ids), f)

    def _mark_as_processed(self, event_id: str) -> None:
        """Mark an interaction as processed.

        Args:
            event_id: The interaction ID to mark.
        """
        self._processed_ids.add(event_id)
        self._save_processed_ids()
