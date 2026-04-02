"""Twitter summary skill for generating activity summaries.

This module implements the TwitterSummarySkill class that generates
summaries of Twitter activity using the LLM. It retrieves recent
posts and mentions via MCP and produces executive summaries.

Usage:
    >>> from ai_employee.reasoning.skills.twitter_summary import TwitterSummarySkill
    >>>
    >>> skill = TwitterSummarySkill(llm_interface, twitter_mcp_client)
    >>> if skill.can_handle('twitter_summary'):
    ...     result = skill.generate_summary()
"""

from __future__ import annotations

import json
import logging
from typing import Any, Protocol

logger = logging.getLogger(__name__)

# Prompt template for Twitter summary generation
TWITTER_SUMMARY_PROMPT_TEMPLATE = """You are a social media analyst. Generate a summary of Twitter/X activity based on the following data.

## Recent Posts
{recent_posts}

## Recent Mentions
{mentions}

## Requirements
Analyze the data and provide:
1. **Post Performance** - Which posts performed best and why
2. **Engagement Trends** - Patterns in likes, retweets, replies
3. **Notable Mentions** - Important mentions that need attention
4. **Recommended Actions** - Suggested next steps

## Output Format
Write a concise summary (3-5 paragraphs) with clear section headers.
Focus on actionable insights, not just data reporting."""


class LLMInterface(Protocol):
    """Protocol for LLM interface objects.

    Any object with a `generate(prompt: str) -> str` method
    can be used as the LLM interface.
    """

    def generate(self, prompt: str) -> str:
        """Generate a response from the LLM.

        Args:
            prompt: The prompt to send to the LLM.

        Returns:
            The LLM's response text.
        """
        ...


class MCPClientInterface(Protocol):
    """Protocol for MCP client objects.

    Any object with a `call_tool(name, arguments)` method
    can be used as the MCP client interface.
    """

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Call a tool on the MCP server.

        Args:
            name: The name of the tool to call.
            arguments: Arguments to pass to the tool.

        Returns:
            The tool's result.
        """
        ...


class TwitterSummarySkill:
    """Skill for generating Twitter activity summaries.

    Retrieves recent posts and mentions via MCP, then uses the LLM
    to generate a summary for CEO briefings and audit reports.

    Attributes:
        _llm_interface: Interface for calling the LLM.
        _twitter_mcp_client: MCP client for Twitter API calls.

    Example:
        >>> skill = TwitterSummarySkill(llm, twitter_client)
        >>> skill.can_handle('twitter_summary')
        True
        >>> result = skill.generate_summary()
    """

    def __init__(
        self,
        llm_interface: LLMInterface,
        twitter_mcp_client: MCPClientInterface | None,
    ) -> None:
        """Initialize the TwitterSummarySkill.

        Args:
            llm_interface: Interface for calling the LLM.
            twitter_mcp_client: Optional MCP client for Twitter API calls.
        """
        self._llm_interface = llm_interface
        self._twitter_mcp_client = twitter_mcp_client
        logger.info('TwitterSummarySkill initialized')

    @property
    def name(self) -> str:
        """Unique identifier for the skill.

        Returns:
            'twitter_summary'
        """
        return 'twitter_summary'

    @property
    def description(self) -> str:
        """Human-readable description of the skill.

        Returns:
            Description string.
        """
        return 'Generates summaries of Twitter activity for reports and briefings'

    def can_handle(self, task_type: str) -> bool:
        """Check if this skill can handle the given task type.

        Only handles 'twitter_summary' tasks.

        Args:
            task_type: The type of task to check.

        Returns:
            True only for 'twitter_summary' task type.
        """
        return task_type == 'twitter_summary'

    def generate_summary(self) -> dict[str, Any]:
        """Generate a summary of Twitter activity.

        Retrieves recent posts and mentions, then uses the LLM
        to generate a comprehensive summary.

        Returns:
            Dict with keys:
            - 'summary_text': The generated summary (empty on failure)
            - 'post_count': Number of posts analyzed
            - 'mention_count': Number of mentions analyzed
            - 'generated': 'true' if successful, 'false' otherwise
            - 'error': Error message if generation failed
        """
        result: dict[str, Any] = {
            'summary_text': '',
            'post_count': 0,
            'mention_count': 0,
            'generated': 'false',
        }

        # If no MCP client, return early
        if self._twitter_mcp_client is None:
            result['error'] = 'Twitter MCP client not configured'
            return result

        try:
            # Get recent timeline/posts
            timeline_data = self._get_timeline()
            posts = timeline_data.get('tweets', [])
            result['post_count'] = len(posts)

            # Get recent mentions
            mentions_data = self._get_mentions()
            mentions = mentions_data.get('mentions', [])
            result['mention_count'] = len(mentions)

            # Build prompt
            prompt = self._build_prompt(posts, mentions)

            # Call LLM
            response = self._llm_interface.generate(prompt)

            if not response or not response.strip():
                logger.warning('LLM returned empty response for Twitter summary')
                result['error'] = 'LLM returned empty response'
                return result

            result['summary_text'] = response.strip()
            result['generated'] = 'true'

            logger.info('Successfully generated Twitter summary')
            return result

        except Exception as e:
            logger.error('Failed to generate Twitter summary: %s', e)
            result['error'] = str(e)
            return result

    def _get_timeline(self, limit: int = 20) -> dict[str, Any]:
        """Get recent timeline tweets.

        Args:
            limit: Maximum number of tweets to retrieve.

        Returns:
            Dict with tweets list.
        """
        if self._twitter_mcp_client is None:
            return {'tweets': [], 'count': 0, 'error': 'MCP client not configured'}

        try:
            result = self._twitter_mcp_client.call_tool('get_timeline', {'limit': limit})

            # Parse MCP response
            if 'content' in result:
                content_list = result.get('content', [])
                if content_list and isinstance(content_list, list):
                    text_content = content_list[0].get('text', '{}')
                    try:
                        return json.loads(text_content)
                    except json.JSONDecodeError:
                        pass

            return {'tweets': [], 'count': 0}

        except Exception as e:
            logger.warning('Failed to get timeline: %s', e)
            return {'tweets': [], 'count': 0, 'error': str(e)}

    def _get_mentions(self, limit: int = 10) -> dict[str, Any]:
        """Get recent mentions.

        Args:
            limit: Maximum number of mentions to retrieve.

        Returns:
            Dict with mentions list.
        """
        if self._twitter_mcp_client is None:
            return {'mentions': [], 'count': 0, 'error': 'MCP client not configured'}

        try:
            result = self._twitter_mcp_client.call_tool('get_mentions', {'limit': limit})

            # Parse MCP response
            if 'content' in result:
                content_list = result.get('content', [])
                if content_list and isinstance(content_list, list):
                    text_content = content_list[0].get('text', '{}')
                    try:
                        return json.loads(text_content)
                    except json.JSONDecodeError:
                        pass

            return {'mentions': [], 'count': 0}

        except Exception as e:
            logger.warning('Failed to get mentions: %s', e)
            return {'mentions': [], 'count': 0, 'error': str(e)}

    def _build_prompt(
        self,
        posts: list[dict[str, Any]],
        mentions: list[dict[str, Any]],
    ) -> str:
        """Build the LLM prompt with gathered data.

        Args:
            posts: List of recent posts.
            mentions: List of recent mentions.

        Returns:
            Formatted prompt string.
        """
        # Format posts
        if posts:
            posts_text = '\n'.join(
                f'- [{p.get("created_at", "unknown")}] {p.get("text", "")[:100]} '
                f'(likes: {p.get("metrics", {}).get("likes", 0)}, '
                f'retweets: {p.get("metrics", {}).get("retweets", 0)})'
                for p in posts[:10]
            )
        else:
            posts_text = 'No recent posts.'

        # Format mentions
        if mentions:
            mentions_text = '\n'.join(
                f'- [@{m.get("author_username", "unknown")}] {m.get("text", "")[:100]}'
                for m in mentions[:10]
            )
        else:
            mentions_text = 'No recent mentions.'

        return TWITTER_SUMMARY_PROMPT_TEMPLATE.format(
            recent_posts=posts_text,
            mentions=mentions_text,
        )

    def __repr__(self) -> str:
        """String representation of the skill.

        Returns:
            A concise string representation.
        """
        return 'TwitterSummarySkill()'
