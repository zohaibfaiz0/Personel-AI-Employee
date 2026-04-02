"""WhatsApp watcher for monitoring WhatsApp messages.

This module implements the WhatsAppWatcher, which polls for new
WhatsApp messages and creates task files in the vault's /Inbox folder.

IMPORTANT: This watcher only runs on LOCAL agent. Cloud agents
have this watcher disabled.

In mock mode, this returns simulated data for testing.
In production, it would integrate with the WhatsApp Business API.

Detected Events:
    - New incoming messages

Generated File Format:
    WHATSAPP_{from_name}_{message_id}_{timestamp}.md with frontmatter
    containing type, created, status, priority, source, domain, details.

Usage:
    >>> watcher = WhatsAppWatcher(
    ...     vault_manager=vm,
    ...     log_writer=lw,
    ...     check_interval=60,  # 1 minute
    ...     whatsapp_mcp_client=client,
    ... )
    >>> watcher.run()  # Blocks, polls every minute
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


class WhatsAppWatcher(BaseWatcher):
    """Watches WhatsApp for new messages and creates task files.

    Polls for new WhatsApp messages at regular intervals and
    creates Markdown task files in the vault's /Inbox folder for
    the orchestrator to process.

    IMPORTANT: This watcher only runs on LOCAL agent. Cloud agents
    have this watcher disabled to avoid processing personal messages.

    In the current implementation, this uses mock mode by default.
    Set WHATSAPP_MOCK_MODE=false and provide credentials for real API.

    Attributes:
        _whatsapp_mcp_client: Optional MCP client for WhatsApp API calls.
        _processed_ids: Set of already-processed message IDs.
        _disabled: Whether this watcher is disabled (cloud agent).

    Example:
        >>> watcher = WhatsAppWatcher(
        ...     vault_manager=vm,
        ...     log_writer=lw,
        ...     check_interval=60,
        ...     whatsapp_mcp_client=client,
        ... )
        >>> watcher.run()  # Polls every minute
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        check_interval: int = 60,
        whatsapp_mcp_client: Any | None = None,
    ) -> None:
        """Initialize the WhatsAppWatcher.

        Args:
            vault_manager: VaultManager instance for file operations.
            log_writer: LogWriter instance for audit logging.
            check_interval: Seconds between polls. Defaults to 60 (1 min).
            whatsapp_mcp_client: Optional MCP client for WhatsApp API calls.
        """
        super().__init__(vault_manager, log_writer, check_interval, 'whatsapp_watcher')

        self._whatsapp_mcp_client = whatsapp_mcp_client
        self._processed_ids: set[str] = set()

        # Check if this watcher should be disabled (cloud agent)
        agent_mode = os.environ.get('AGENT_MODE', 'local').lower()
        self._disabled = agent_mode == 'cloud'

        if self._disabled:
            logger.warning(
                'WhatsAppWatcher disabled — cloud agent cannot process personal messages'
            )
        else:
            logger.info(
                'WhatsAppWatcher initialized (mcp_client=%s)',
                'configured' if whatsapp_mcp_client else 'none',
            )

    def check_for_updates(self) -> list[dict[str, Any]]:
        """Poll for new WhatsApp messages.

        Queries the WhatsApp API (or mock) for new messages,
        filters out already-processed items, and returns details.

        Returns:
            List of message detail dicts.
            Empty list if no new messages, no MCP client, or disabled.

        Raises:
            TransientError: On API errors.
        """
        # Return empty if disabled (cloud agent)
        if self._disabled:
            return []

        if self._whatsapp_mcp_client is None:
            return []

        try:
            # Get messages via MCP client
            messages = self._fetch_messages()

            # Filter out already processed
            new_messages = [m for m in messages if m.get('id') not in self._processed_ids]

            # Mark as processed to avoid re-returning
            for message in new_messages:
                if message_id := message.get('id'):
                    self._processed_ids.add(message_id)

            return new_messages

        except Exception as e:
            raise TransientError(f'WhatsApp API error: {e}') from e

    def _fetch_messages(self) -> list[dict[str, Any]]:
        """Fetch WhatsApp messages via MCP client.

        Returns:
            List of message dicts.
        """
        import json

        if self._whatsapp_mcp_client is None:
            return []

        try:
            result = self._whatsapp_mcp_client.call_tool('get_messages', {'limit': 10})

            # Parse MCP response
            if 'content' in result:
                content_list = result.get('content', [])
                if content_list and isinstance(content_list, list):
                    text_content = content_list[0].get('text', '{}')
                    try:
                        data = json.loads(text_content)
                        return data.get('messages', [])
                    except json.JSONDecodeError:
                        logger.warning('Failed to parse messages response')
                        return []

            return []

        except Exception as e:
            logger.warning('Failed to fetch messages: %s', e)
            return []

    def create_action_file(self, item: dict[str, Any]) -> Path:
        """Create a task file in /Inbox for a WhatsApp message.

        Args:
            item: Message detail dict from check_for_updates().

        Returns:
            Path to the created task file.
        """
        message_id = item.get('id', 'unknown')
        from_name = item.get('from_name', 'Unknown')
        timestamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')

        # Sanitize from_name for filename (remove spaces, special chars)
        safe_name = ''.join(c if c.isalnum() else '_' for c in from_name)[:20]

        # Build filename
        filename = f'WHATSAPP_{safe_name}_{message_id}_{timestamp}.md'

        # Build frontmatter
        metadata = {
            'type': 'whatsapp',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'pending',
            'priority': self._derive_priority(item),
            'source': 'whatsapp_watcher',
            'domain': 'personal',  # WhatsApp defaults to personal
            'message_id': message_id,
            'from_name': from_name,
            'from_number': item.get('from_number', 'unknown'),
            'agent': 'local',  # Only local agent processes WhatsApp
        }

        # Build body
        body = self._build_body(item, from_name)

        # Generate and write file
        content = generate_frontmatter(metadata, body)
        filepath = self._vault_manager.write_task_file(filename, content, 'Inbox')

        # Mark as processed
        self._processed_ids.add(message_id)

        return filepath

    def _build_body(self, item: dict[str, Any], from_name: str) -> str:
        """Build the Markdown body for a message task file.

        Args:
            item: Message detail dict.
            from_name: Name of the sender.

        Returns:
            Markdown body string.
        """
        from_number = item.get('from_number', 'unknown')
        text = item.get('text', '')
        timestamp = item.get('timestamp', 'unknown')
        message_type = item.get('type', 'text')

        body_lines = [
            '# WhatsApp Message',
            '',
            f'**From:** {from_name}',
            f'**Phone:** {from_number}',
            f'**Time:** {timestamp}',
            f'**Type:** {message_type}',
            '',
            '## Content',
            '',
            text[:500] if text else '(No content)',
            '',
            '## Suggested Actions',
            '',
            '- [ ] Read and analyze the message',
            '- [ ] Draft an appropriate reply',
            '- [ ] Determine if follow-up tasks are needed',
            '- [ ] Archive when handled',
        ]

        return '\n'.join(body_lines)

    def _derive_priority(self, item: dict[str, Any]) -> str:
        """Derive task priority from message content.

        Args:
            item: Message detail dict.

        Returns:
            Priority string: 'critical', 'high', 'medium', or 'low'.
        """
        text = item.get('text', '').lower()

        # Check for urgent keywords
        urgent_keywords = ['urgent', 'asap', 'emergency', 'critical', 'help!', 'important', 'now']
        if any(keyword in text for keyword in urgent_keywords):
            return 'high'

        # Check for question
        if '?' in text:
            return 'medium'

        return 'low'
