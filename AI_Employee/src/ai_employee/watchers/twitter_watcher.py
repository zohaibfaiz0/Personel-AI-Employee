"""Twitter watcher for monitoring Twitter/X interactions.

This module implements the TwitterWatcher, which polls for new
Twitter mentions and creates task files in the vault's /Inbox folder.

In mock mode, this returns simulated data for testing.
In production, it would integrate with the Twitter API v2.

Detected Events:
    - New mentions (@username)
    - Replies to tweets

Generated File Format:
    TWITTER_mention_{tweet_id}_{timestamp}.md with frontmatter containing
    type, created, status, priority, source, event_type, details.

Usage:
    >>> watcher = TwitterWatcher(
    ...     vault_manager=vm,
    ...     log_writer=lw,
    ...     check_interval=300,  # 5 minutes
    ...     twitter_mcp_client=client,
    ... )
    >>> watcher.run()  # Blocks, polls every 5 minutes
"""

from __future__ import annotations

import logging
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


class TwitterWatcher(BaseWatcher):
    """Watches Twitter for new mentions and creates task files.

    Polls for new Twitter mentions at regular intervals and
    creates Markdown task files in the vault's /Inbox folder for
    the orchestrator to process.

    In the current implementation, this uses mock mode by default.
    Set TWITTER_MOCK_MODE=false and provide credentials for real API.

    Attributes:
        _twitter_mcp_client: Optional MCP client for Twitter API calls.
        _processed_ids: Set of already-processed mention IDs.

    Example:
        >>> watcher = TwitterWatcher(
        ...     vault_manager=vm,
        ...     log_writer=lw,
        ...     check_interval=300,
        ...     twitter_mcp_client=client,
        ... )
        >>> watcher.run()  # Polls every 5 minutes
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        check_interval: int = 300,
        twitter_mcp_client: Any | None = None,
    ) -> None:
        """Initialize the TwitterWatcher.

        Args:
            vault_manager: VaultManager instance for file operations.
            log_writer: LogWriter instance for audit logging.
            check_interval: Seconds between polls. Defaults to 300 (5 min).
            twitter_mcp_client: Optional MCP client for Twitter API calls.
        """
        super().__init__(vault_manager, log_writer, check_interval, 'twitter_watcher')

        self._twitter_mcp_client = twitter_mcp_client
        self._processed_ids: set[str] = set()

        logger.info(
            'TwitterWatcher initialized (mcp_client=%s)',
            'configured' if twitter_mcp_client else 'none',
        )

    def check_for_updates(self) -> list[dict[str, Any]]:
        """Poll for new Twitter mentions.

        Queries the Twitter API (or mock) for new mentions,
        filters out already-processed items, and returns details.

        Returns:
            List of mention detail dicts.
            Empty list if no new mentions or no MCP client.

        Raises:
            TransientError: On API errors.
        """
        if self._twitter_mcp_client is None:
            return []

        try:
            # Get mentions via MCP client
            mentions = self._fetch_mentions()

            # Filter out already processed
            new_mentions = [m for m in mentions if m.get('id') not in self._processed_ids]

            # Mark as processed to avoid re-returning
            for mention in new_mentions:
                if mention_id := mention.get('id'):
                    self._processed_ids.add(mention_id)

            return new_mentions

        except Exception as e:
            raise TransientError(f'Twitter API error: {e}') from e

    def _fetch_mentions(self) -> list[dict[str, Any]]:
        """Fetch Twitter mentions via MCP client.

        Returns:
            List of mention dicts.
        """
        import json

        if self._twitter_mcp_client is None:
            return []

        try:
            result = self._twitter_mcp_client.call_tool('get_mentions', {'limit': 5})

            # Parse MCP response
            if 'content' in result:
                content_list = result.get('content', [])
                if content_list and isinstance(content_list, list):
                    text_content = content_list[0].get('text', '{}')
                    try:
                        data = json.loads(text_content)
                        return data.get('mentions', [])
                    except json.JSONDecodeError:
                        logger.warning('Failed to parse mentions response')
                        return []

            return []

        except Exception as e:
            logger.warning('Failed to fetch mentions: %s', e)
            return []

    def create_action_file(self, item: dict[str, Any]) -> Path:
        """Create a task file in /Inbox for a Twitter mention.

        Args:
            item: Mention detail dict from check_for_updates().

        Returns:
            Path to the created task file.
        """
        tweet_id = item.get('id', 'unknown')
        timestamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')

        # Build filename
        filename = f'TWITTER_mention_{tweet_id}_{timestamp}.md'

        # Build frontmatter
        metadata = {
            'type': 'twitter_mention',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'pending',
            'priority': 'low',
            'source': 'twitter_watcher',
            'domain': 'business',
            'tweet_id': tweet_id,
            'author': item.get('author_username', 'unknown'),
        }

        # Build body
        body = self._build_body(item)

        # Generate and write file
        content = generate_frontmatter(metadata, body)
        filepath = self._vault_manager.write_task_file(filename, content, 'Inbox')

        # Mark as processed
        self._processed_ids.add(tweet_id)

        return filepath

    def _build_body(self, item: dict[str, Any]) -> str:
        """Build the Markdown body for a mention task file.

        Args:
            item: Mention detail dict.

        Returns:
            Markdown body string.
        """
        author = item.get('author_username', 'Unknown')
        text = item.get('text', '')
        created_at = item.get('created_at', 'unknown')
        tweet_id = item.get('id', 'unknown')
        tweet_url = f'https://twitter.com/{author}/status/{tweet_id}'

        body_lines = [
            '# Twitter Mention',
            '',
            f'**From:** @{author}',
            f'**Time:** {created_at}',
            f'**Link:** {tweet_url}',
            '',
            '## Content',
            '',
            text[:500] if text else '(No content)',
            '',
            '## Suggested Actions',
            '',
            '- [ ] Read and analyze the mention',
            '- [ ] Determine if a reply is appropriate',
            '- [ ] Draft reply if needed',
            '- [ ] Mark as done when handled',
        ]

        return '\n'.join(body_lines)

    def _derive_priority(self, item: dict[str, Any]) -> str:
        """Derive task priority from mention content.

        Args:
            item: Mention detail dict.

        Returns:
            Priority string: 'critical', 'high', 'medium', or 'low'.
        """
        text = item.get('text', '').lower()

        # Check for urgent keywords
        urgent_keywords = ['urgent', 'asap', 'emergency', 'critical', 'help!', 'important']
        if any(keyword in text for keyword in urgent_keywords):
            return 'high'

        # Check for question
        if '?' in text:
            return 'medium'

        return 'low'
