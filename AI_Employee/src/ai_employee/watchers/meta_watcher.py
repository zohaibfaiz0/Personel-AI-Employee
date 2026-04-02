"""Meta watcher for monitoring Facebook and Instagram interactions.

This module implements the MetaWatcher, which polls for new
Facebook and Instagram engagement and creates task files in the
vault's /Inbox folder.

In mock mode, this returns simulated data for testing.
In production, it integrates with the Meta Graph API.

Detected Events:
    - New comments on Facebook posts
    - High-engagement posts needing attention
    - Instagram posts with notable activity

Generated File Format:
    FB_comment_{post_id}_{timestamp}.md or FB_engagement_{post_id}_{timestamp}.md
    IG_comment_{post_id}_{timestamp}.md or IG_engagement_{post_id}_{timestamp}.md
    with frontmatter containing type, created, status, priority, source,
    platform, details.

Usage:
    >>> watcher = MetaWatcher(
    ...     vault_manager=vm,
    ...     log_writer=lw,
    ...     check_interval=600,  # 10 minutes (Meta rate limits)
    ...     meta_mcp_client=client,
    ... )
    >>> watcher.run()  # Blocks, polls every 10 minutes
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.watchers.base_watcher import BaseWatcher

if TYPE_CHECKING:
    from pathlib import Path

    from ai_employee.utils.logging_config import LogWriter
    from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


class MetaWatcher(BaseWatcher):
    """Watches Meta (Facebook + Instagram) for engagement and creates task files.

    Polls for new engagement on Facebook and Instagram at regular intervals
    and creates Markdown task files in the vault's /Inbox folder for
    the orchestrator to process.

    Uses a longer check_interval (default 600s) due to Meta rate limits.

    Attributes:
        _meta_mcp_client: Optional MCP client for Meta API calls.
        _processed_ids: Set of already-processed item IDs.

    Example:
        >>> watcher = MetaWatcher(
        ...     vault_manager=vm,
        ...     log_writer=lw,
        ...     check_interval=600,
        ...     meta_mcp_client=client,
        ... )
        >>> watcher.run()  # Polls every 10 minutes
    """

    # High engagement thresholds
    HIGH_LIKE_THRESHOLD = 100
    HIGH_COMMENT_THRESHOLD = 30

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        check_interval: int = 600,
        meta_mcp_client: Any | None = None,
    ) -> None:
        """Initialize the MetaWatcher.

        Args:
            vault_manager: VaultManager instance for file operations.
            log_writer: LogWriter instance for audit logging.
            check_interval: Seconds between polls. Defaults to 600 (10 min).
            meta_mcp_client: Optional MCP client for Meta API calls.
        """
        super().__init__(vault_manager, log_writer, check_interval, 'meta_watcher')

        self._meta_mcp_client = meta_mcp_client
        self._processed_ids: set[str] = set()

        logger.info(
            'MetaWatcher initialized (mcp_client=%s)',
            'configured' if meta_mcp_client else 'none',
        )

    def check_for_updates(self) -> list[dict[str, Any]]:
        """Poll for new Meta engagement.

        Queries the Meta API (or mock) for new engagement on
        Facebook and Instagram, filters out already-processed items.

        Returns:
            List of engagement detail dicts.
            Empty list if no new items or no MCP client.

        Raises:
            TransientError: On API errors.
        """
        if self._meta_mcp_client is None:
            return []

        items: list[dict[str, Any]] = []

        # Check Facebook - handle errors independently
        try:
            fb_items = self._check_facebook()
            items.extend(fb_items)
        except Exception as e:
            logger.warning('Facebook check failed: %s', e)
            # Continue to check Instagram

        # Check Instagram - handle errors independently
        try:
            ig_items = self._check_instagram()
            items.extend(ig_items)
        except Exception as e:
            logger.warning('Instagram check failed: %s', e)

        # Filter out already processed and mark new ones
        new_items = [item for item in items if item.get('id') not in self._processed_ids]

        # Mark as processed
        for item in new_items:
            if item_id := item.get('id'):
                self._processed_ids.add(item_id)

        return new_items

    def _check_facebook(self) -> list[dict[str, Any]]:
        """Check Facebook for new engagement.

        Returns:
            List of engagement items.
        """
        items: list[dict[str, Any]] = []

        if self._meta_mcp_client is None:
            return items

        try:
            result = self._meta_mcp_client.call_tool('get_facebook_posts', {'limit': 5})
            posts = self._parse_mcp_response(result).get('posts', [])

            for post in posts:
                post_id = post.get('id', '')
                likes = post.get('likes_count', 0)
                comments = post.get('comments_count', 0)

                # Check for high engagement
                if likes >= self.HIGH_LIKE_THRESHOLD or comments >= self.HIGH_COMMENT_THRESHOLD:
                    items.append(
                        {
                            'id': f'fb_engagement_{post_id}',
                            'platform': 'facebook',
                            'type': 'high_engagement',
                            'post_id': post_id,
                            'message': post.get('message', '')[:100],
                            'likes_count': likes,
                            'comments_count': comments,
                            'created_time': post.get('created_time', ''),
                        }
                    )

        except Exception as e:
            logger.warning('Failed to check Facebook posts: %s', e)

        return items

    def _check_instagram(self) -> list[dict[str, Any]]:
        """Check Instagram for new engagement.

        Returns:
            List of engagement items.
        """
        items: list[dict[str, Any]] = []

        if self._meta_mcp_client is None:
            return items

        try:
            result = self._meta_mcp_client.call_tool('get_instagram_posts', {'limit': 5})
            posts = self._parse_mcp_response(result).get('posts', [])

            for post in posts:
                post_id = post.get('id', '')
                likes = post.get('like_count', 0)
                comments = post.get('comments_count', 0)

                # Check for high engagement
                if likes >= self.HIGH_LIKE_THRESHOLD or comments >= self.HIGH_COMMENT_THRESHOLD:
                    items.append(
                        {
                            'id': f'ig_engagement_{post_id}',
                            'platform': 'instagram',
                            'type': 'high_engagement',
                            'post_id': post_id,
                            'caption': post.get('caption', '')[:100],
                            'likes_count': likes,
                            'comments_count': comments,
                            'permalink': post.get('permalink', ''),
                            'created_time': post.get('timestamp', ''),
                        }
                    )

        except Exception as e:
            logger.warning('Failed to check Instagram posts: %s', e)

        return items

    def _parse_mcp_response(self, result: dict[str, Any]) -> dict[str, Any]:
        """Parse an MCP tool response.

        Args:
            result: Raw MCP response dict.

        Returns:
            Parsed data dict.
        """
        if 'content' in result:
            content_list = result.get('content', [])
            if content_list and isinstance(content_list, list):
                text_content = content_list[0].get('text', '{}')
                try:
                    return json.loads(text_content)
                except json.JSONDecodeError:
                    pass

        return {}

    def create_action_file(self, item: dict[str, Any]) -> Path:
        """Create a task file in /Inbox for a Meta engagement item.

        Args:
            item: Engagement detail dict from check_for_updates().

        Returns:
            Path to the created task file.
        """
        platform = item.get('platform', 'facebook')
        item_type = item.get('type', 'engagement')
        post_id = item.get('post_id', 'unknown')
        timestamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')

        # Build filename based on platform and type
        prefix = 'FB' if platform == 'facebook' else 'IG'

        filename = f'{prefix}_{item_type}_{post_id}_{timestamp}.md'

        # Build frontmatter
        metadata = {
            'type': 'social_media_notification',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'pending',
            'priority': self._derive_priority(item),
            'source': 'meta_watcher',
            'domain': 'business',
            'platform': platform,
            'post_id': post_id,
            'engagement_type': item_type,
        }

        # Build body
        body = self._build_body(item)

        # Generate and write file
        content = generate_frontmatter(metadata, body)
        filepath = self._vault_manager.write_task_file(filename, content, 'Inbox')

        # Mark as processed
        if item_id := item.get('id'):
            self._processed_ids.add(item_id)

        return filepath

    def _build_body(self, item: dict[str, Any]) -> str:
        """Build the Markdown body for an engagement task file.

        Args:
            item: Engagement detail dict.

        Returns:
            Markdown body string.
        """
        platform = item.get('platform', 'unknown')
        item_type = item.get('type', 'engagement')
        likes = item.get('likes_count', 0)
        comments = item.get('comments_count', 0)
        created_time = item.get('created_time', 'unknown')

        lines = [
            f'# {platform.title()} {item_type.replace("_", " ").title()}',
            '',
            f'**Platform:** {platform.title()}',
            f'**Type:** {item_type.replace("_", " ").title()}',
            f'**Time:** {created_time}',
            f'**Likes:** {likes}',
            f'**Comments:** {comments}',
            '',
            '## Content Preview',
            '',
        ]

        if platform == 'facebook':
            lines.append(item.get('message', '(No content)')[:500])
        else:
            lines.append(item.get('caption', '(No content)')[:500])
            if permalink := item.get('permalink'):
                lines.append(f'\n**Link:** {permalink}')

        lines.extend(
            [
                '',
                '## Suggested Actions',
                '',
                '- [ ] Review the engagement',
                '- [ ] Consider responding to comments',
                '- [ ] Analyze why this content performed well',
                '- [ ] Document insights for future content',
            ]
        )

        return '\n'.join(lines)

    def _derive_priority(self, item: dict[str, Any]) -> str:
        """Derive task priority from engagement level.

        Args:
            item: Engagement detail dict.

        Returns:
            Priority string: 'high', 'medium', or 'low'.
        """
        likes = item.get('likes_count', 0)
        comments = item.get('comments_count', 0)

        # High engagement = higher priority (opportunity to engage)
        if likes >= self.HIGH_LIKE_THRESHOLD * 2 or comments >= self.HIGH_COMMENT_THRESHOLD * 2:
            return 'high'

        if likes >= self.HIGH_LIKE_THRESHOLD or comments >= self.HIGH_COMMENT_THRESHOLD:
            return 'medium'

        return 'low'
