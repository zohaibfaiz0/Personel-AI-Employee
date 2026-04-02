"""Social media summary skill for cross-platform analysis.

This module implements the SocialMediaSummarySkill class that generates
combined summaries of all social media activity (Facebook, Instagram,
Twitter, LinkedIn) for CEO briefings and reports.

Usage:
    >>> from ai_employee.reasoning.skills.social_summary import SocialMediaSummarySkill
    >>>
    >>> skill = SocialMediaSummarySkill(
    ...     llm_interface,
    ...     meta_mcp_client=meta_client,
    ...     twitter_mcp_client=twitter_client,
    ...     linkedin_mcp_client=linkedin_client,
    ... )
    >>> if skill.can_handle('social_summary'):
    ...     result = skill.generate_summary()
"""

from __future__ import annotations

import json
import logging
from typing import Any, Protocol

logger = logging.getLogger(__name__)

# Prompt template for social media summary generation
SOCIAL_SUMMARY_PROMPT_TEMPLATE = """You are a social media analyst generating a cross-platform summary. Analyze the following social media data and provide strategic insights.

## Social Media Data
{platform_data}

## Requirements
Analyze the data and provide:
1. **Overall Engagement Trends** - How is engagement across platforms?
2. **Best Performing Platform** - Which platform had the best performance and why?
3. **Top Content** - What content resonated most with audiences?
4. **Recommendations** - Suggested actions for next period
5. **Cross-Platform Comparison** - How do platforms compare?

## Output Format
Write a concise summary (3-5 paragraphs) with clear section headers.
Focus on actionable insights and strategic recommendations."""


class LLMInterface(Protocol):
    """Protocol for LLM interface objects."""

    def generate(self, prompt: str) -> str:
        """Generate a response from the LLM."""
        ...


class MCPClientInterface(Protocol):
    """Protocol for MCP client objects."""

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Call a tool on the MCP server."""
        ...


class SocialMediaSummarySkill:
    """Skill for generating cross-platform social media summaries.

    Retrieves data from Facebook, Instagram, Twitter, and LinkedIn,
    then uses the LLM to generate a comprehensive summary for
    CEO briefings and strategic planning.

    This skill gracefully handles unavailable platforms - if a platform's
    MCP client is None or returns an error, it continues with available data.

    Attributes:
        _llm_interface: Interface for calling the LLM.
        _meta_mcp_client: Optional MCP client for Meta (Facebook/Instagram).
        _twitter_mcp_client: Optional MCP client for Twitter.
        _linkedin_mcp_client: Optional MCP client for LinkedIn.

    Example:
        >>> skill = SocialMediaSummarySkill(llm, meta_client, twitter_client)
        >>> skill.can_handle('social_summary')
        True
        >>> result = skill.generate_summary()
    """

    def __init__(
        self,
        llm_interface: LLMInterface,
        meta_mcp_client: MCPClientInterface | None = None,
        twitter_mcp_client: MCPClientInterface | None = None,
        linkedin_mcp_client: MCPClientInterface | None = None,
    ) -> None:
        """Initialize the SocialMediaSummarySkill.

        Args:
            llm_interface: Interface for calling the LLM.
            meta_mcp_client: Optional MCP client for Meta (Facebook/Instagram).
            twitter_mcp_client: Optional MCP client for Twitter.
            linkedin_mcp_client: Optional MCP client for LinkedIn.
        """
        self._llm_interface = llm_interface
        self._meta_mcp_client = meta_mcp_client
        self._twitter_mcp_client = twitter_mcp_client
        self._linkedin_mcp_client = linkedin_mcp_client
        logger.info('SocialMediaSummarySkill initialized')

    @property
    def name(self) -> str:
        """Unique identifier for the skill."""
        return 'social_summary'

    @property
    def description(self) -> str:
        """Human-readable description of the skill."""
        return 'Generates cross-platform social media summaries for CEO briefings and reports'

    def can_handle(self, task_type: str) -> bool:
        """Check if this skill can handle the given task type."""
        return task_type == 'social_summary'

    def generate_summary(self) -> dict[str, Any]:
        """Generate a cross-platform social media summary.

        Gathers data from all available platforms, then uses the LLM
        to generate a comprehensive summary.

        Returns:
            Dict with keys:
            - 'summary_text': The generated summary (empty on failure)
            - 'platform_data': Raw gathered data per platform
            - 'platforms_available': List of platform names that returned data
            - 'generated': 'true' if successful, 'false' otherwise
            - 'error': Error message if generation failed
        """
        result: dict[str, Any] = {
            'summary_text': '',
            'platform_data': {},
            'platforms_available': [],
            'generated': 'false',
        }

        try:
            # Gather data from each platform
            platform_data: dict[str, Any] = {}
            platforms_available: list[str] = []

            # Meta (Facebook + Instagram)
            meta_data = self._gather_meta_data()
            if meta_data is not None:
                platform_data['meta'] = meta_data
                if 'error' not in meta_data:
                    platforms_available.append('meta')

            # Twitter
            twitter_data = self._gather_twitter_data()
            if twitter_data is not None:
                platform_data['twitter'] = twitter_data
                if 'error' not in twitter_data:
                    platforms_available.append('twitter')

            # LinkedIn
            linkedin_data = self._gather_linkedin_data()
            if linkedin_data is not None:
                platform_data['linkedin'] = linkedin_data
                if 'error' not in linkedin_data:
                    platforms_available.append('linkedin')

            result['platform_data'] = platform_data
            result['platforms_available'] = platforms_available

            # Check if any data was gathered
            if not platforms_available:
                logger.warning('No social media platforms available for summary')
                result['summary_text'] = (
                    'No social media platforms are configured. '
                    'To enable social media summaries, configure at least one of: '
                    'Meta (Facebook/Instagram), Twitter, or LinkedIn MCP clients.'
                )
                result['generated'] = 'true'
                return result

            # Build prompt and call LLM
            prompt = self._build_prompt(platform_data)
            response = self._llm_interface.generate(prompt)

            if not response or not response.strip():
                logger.warning('LLM returned empty response for social media summary')
                result['error'] = 'LLM returned empty response'
                result['summary_text'] = self._generate_fallback_summary(platform_data)
                return result

            result['summary_text'] = response.strip()
            result['generated'] = 'true'

            logger.info('Successfully generated social media summary')
            return result

        except Exception as e:
            logger.error('Failed to generate social media summary: %s', e)
            result['error'] = str(e)
            return result

    def _gather_meta_data(self) -> dict[str, Any] | None:
        """Gather data from Meta (Facebook + Instagram).

        Returns None if client not configured.
        Returns dict with error key on failure.
        """
        if self._meta_mcp_client is None:
            return None

        try:
            result = self._meta_mcp_client.call_tool('get_social_summary', {'platform': 'both'})

            # Parse MCP response
            if 'content' in result:
                content_list = result.get('content', [])
                if content_list and isinstance(content_list, list):
                    text_content = content_list[0].get('text', '{}')
                    try:
                        return json.loads(text_content)
                    except json.JSONDecodeError:
                        pass

            return {'error': 'Failed to parse Meta response'}

        except Exception as e:
            logger.warning('Failed to gather Meta data: %s', e)
            return {'error': str(e)}

    def _gather_twitter_data(self) -> dict[str, Any] | None:
        """Gather data from Twitter.

        Returns None if client not configured.
        Returns dict with error key on failure.
        """
        if self._twitter_mcp_client is None:
            return None

        try:
            # Get timeline
            timeline_result = self._twitter_mcp_client.call_tool('get_timeline', {'limit': 20})
            timeline_data = self._parse_mcp_response(timeline_result)

            # Get mentions
            mentions_result = self._twitter_mcp_client.call_tool('get_mentions', {'limit': 10})
            mentions_data = self._parse_mcp_response(mentions_result)

            tweets = timeline_data.get('tweets', [])
            mentions = mentions_data.get('mentions', [])

            total_likes = sum(t.get('metrics', {}).get('likes', 0) for t in tweets)
            total_retweets = sum(t.get('metrics', {}).get('retweets', 0) for t in tweets)
            total_replies = sum(t.get('metrics', {}).get('replies', 0) for t in tweets)

            return {
                'post_count': len(tweets),
                'mention_count': len(mentions),
                'total_likes': total_likes,
                'total_retweets': total_retweets,
                'total_replies': total_replies,
                'recent_tweets': tweets[:5],
                'recent_mentions': mentions[:5],
            }

        except Exception as e:
            logger.warning('Failed to gather Twitter data: %s', e)
            return {'error': str(e)}

    def _gather_linkedin_data(self) -> dict[str, Any] | None:
        """Gather data from LinkedIn.

        Returns None if client not configured.
        Returns dict with error key on failure.
        """
        if self._linkedin_mcp_client is None:
            return None

        try:
            # LinkedIn server has limited tools - get profile for now
            profile_result = self._linkedin_mcp_client.call_tool('get_profile', {})
            profile_data = self._parse_mcp_response(profile_result)

            return {
                'profile': profile_data.get('profile', {}),
                'status': profile_data.get('status', 'unknown'),
            }

        except Exception as e:
            logger.warning('Failed to gather LinkedIn data: %s', e)
            return {'error': str(e)}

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

    def _build_prompt(self, platform_data: dict[str, Any]) -> str:
        """Build the LLM prompt with gathered data.

        Args:
            platform_data: Dict of platform name -> data.

        Returns:
            Formatted prompt string.
        """
        sections: list[str] = []

        # Meta data
        if 'meta' in platform_data:
            meta = platform_data['meta']
            if 'error' not in meta:
                fb = meta.get('facebook', {})
                ig = meta.get('instagram', {})
                sections.append(
                    f'### Facebook\n'
                    f'- Posts: {fb.get("post_count", 0)}\n'
                    f'- Total Likes: {fb.get("total_likes", 0)}\n'
                    f'- Total Comments: {fb.get("total_comments", 0)}\n'
                    f'- Impressions: {fb.get("impressions", 0)}\n\n'
                    f'### Instagram\n'
                    f'- Posts: {ig.get("post_count", 0)}\n'
                    f'- Total Likes: {ig.get("total_likes", 0)}\n'
                    f'- Total Comments: {ig.get("total_comments", 0)}\n'
                    f'- Reach: {ig.get("reach", 0)}'
                )
            else:
                sections.append(f'### Meta\n- Error: {meta["error"]}')

        # Twitter data
        if 'twitter' in platform_data:
            twitter = platform_data['twitter']
            if 'error' not in twitter:
                sections.append(
                    f'### Twitter/X\n'
                    f'- Posts: {twitter.get("post_count", 0)}\n'
                    f'- Mentions: {twitter.get("mention_count", 0)}\n'
                    f'- Total Likes: {twitter.get("total_likes", 0)}\n'
                    f'- Total Retweets: {twitter.get("total_retweets", 0)}'
                )
            else:
                sections.append(f'### Twitter/X\n- Error: {twitter["error"]}')

        # LinkedIn data
        if 'linkedin' in platform_data:
            linkedin = platform_data['linkedin']
            if 'error' not in linkedin:
                profile = linkedin.get('profile', {})
                sections.append(
                    f'### LinkedIn\n'
                    f'- Status: {linkedin.get("status", "unknown")}\n'
                    f'- Profile: {profile.get("firstName", "")} {profile.get("lastName", "")}'
                )
            else:
                sections.append(f'### LinkedIn\n- Error: {linkedin["error"]}')

        platform_text = '\n\n'.join(sections) if sections else 'No platform data available.'

        return SOCIAL_SUMMARY_PROMPT_TEMPLATE.format(platform_data=platform_text)

    def _generate_fallback_summary(self, platform_data: dict[str, Any]) -> str:
        """Generate a fallback summary when LLM fails.

        Args:
            platform_data: Gathered platform data.

        Returns:
            Basic summary string.
        """
        lines = ['## Social Media Summary\n']
        lines.append('### Platform Statistics\n')

        for platform, data in platform_data.items():
            if 'error' in data:
                lines.append(f'- **{platform.title()}**: Data unavailable ({data["error"]})')
            else:
                lines.append(f'- **{platform.title()}**: Data collected')

        return '\n'.join(lines)

    def __repr__(self) -> str:
        """String representation of the skill."""
        return 'SocialMediaSummarySkill()'
