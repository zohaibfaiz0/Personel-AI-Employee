"""Tests for Twitter skills (TwitterPosterSkill and TwitterSummarySkill)."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import MagicMock

from ai_employee.reasoning.skills.twitter_poster import TwitterPosterSkill
from ai_employee.reasoning.skills.twitter_summary import TwitterSummarySkill


class MockLLMInterface:
    """Mock LLM interface for testing."""

    def __init__(self, response: str = 'Test tweet content #test') -> None:
        self.response = response
        self.last_prompt: str | None = None

    def generate(self, prompt: str) -> str:
        self.last_prompt = prompt
        return self.response


class MockVaultManager:
    """Mock vault manager for testing."""

    def read_company_handbook(self) -> str:
        return '# Company Handbook\n\nTest handbook content.'

    def read_business_goals(self) -> str:
        return '# Business Goals\n\nTest goals content.'


class MockMCPClient:
    """Mock MCP client for testing."""

    def __init__(
        self,
        timeline_data: dict[str, Any] | None = None,
        mentions_data: dict[str, Any] | None = None,
    ) -> None:
        self._timeline_data = timeline_data or {
            'status': 'success',
            'tweets': [
                {
                    'id': '123',
                    'text': 'Test tweet 1',
                    'created_at': '2026-03-04T10:00:00Z',
                    'metrics': {'likes': 10, 'retweets': 5, 'replies': 2},
                },
                {
                    'id': '124',
                    'text': 'Test tweet 2',
                    'created_at': '2026-03-04T11:00:00Z',
                    'metrics': {'likes': 20, 'retweets': 8, 'replies': 3},
                },
            ],
            'count': 2,
        }
        self._mentions_data = mentions_data or {
            'status': 'success',
            'mentions': [
                {
                    'id': '125',
                    'text': '@user Great post!',
                    'author_username': 'testuser',
                    'created_at': '2026-03-04T12:00:00Z',
                },
            ],
            'count': 1,
        }

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        if name == 'get_timeline':
            return {'content': [{'type': 'text', 'text': json.dumps(self._timeline_data)}]}
        elif name == 'get_mentions':
            return {'content': [{'type': 'text', 'text': json.dumps(self._mentions_data)}]}
        return {}


class TestTwitterPosterSkill:
    """Tests for TwitterPosterSkill."""

    def test_name_property(self) -> None:
        """Test skill name property."""
        llm = MockLLMInterface()
        vault = MockVaultManager()

        skill = TwitterPosterSkill(llm, vault)

        assert skill.name == 'twitter_poster'

    def test_description_property(self) -> None:
        """Test skill description property."""
        llm = MockLLMInterface()
        vault = MockVaultManager()

        skill = TwitterPosterSkill(llm, vault)

        assert 'Twitter' in skill.description
        assert '280' in skill.description

    def test_can_handle_twitter_post(self) -> None:
        """Test can_handle returns True for twitter_post."""
        llm = MockLLMInterface()
        vault = MockVaultManager()

        skill = TwitterPosterSkill(llm, vault)

        assert skill.can_handle('twitter_post') is True

    def test_can_handle_other_types(self) -> None:
        """Test can_handle returns False for other task types."""
        llm = MockLLMInterface()
        vault = MockVaultManager()

        skill = TwitterPosterSkill(llm, vault)

        assert skill.can_handle('linkedin_post') is False
        assert skill.can_handle('email') is False

    def test_generate_tweet_success(self) -> None:
        """Test successful tweet generation."""
        llm = MockLLMInterface(response='Test tweet #test')
        vault = MockVaultManager()

        skill = TwitterPosterSkill(llm, vault)
        result = skill.generate_tweet()

        assert result['generated'] == 'true'
        assert result['text'] == 'Test tweet #test'

    def test_generate_tweet_with_context(self) -> None:
        """Test tweet generation with context."""
        llm = MockLLMInterface(response='Context tweet #test')
        vault = MockVaultManager()

        skill = TwitterPosterSkill(llm, vault)
        result = skill.generate_tweet(context='Focus on AI trends')

        assert result['generated'] == 'true'
        assert llm.last_prompt is not None
        assert 'AI trends' in llm.last_prompt

    def test_generate_tweet_truncates_to_280(self) -> None:
        """Test tweet truncation to 280 chars."""
        # Create a response that's too long
        long_response = 'a' * 300
        llm = MockLLMInterface(response=long_response)
        vault = MockVaultManager()

        skill = TwitterPosterSkill(llm, vault)
        result = skill.generate_tweet()

        assert result['generated'] == 'true'
        assert len(result['text']) <= 280

    def test_generate_tweet_truncates_at_word_boundary(self) -> None:
        """Test tweet truncation breaks at word boundary."""
        # Create a response that will need truncation
        long_response = 'Hello world this is a test ' + 'a' * 260
        llm = MockLLMInterface(response=long_response)
        vault = MockVaultManager()

        skill = TwitterPosterSkill(llm, vault)
        result = skill.generate_tweet()

        assert result['generated'] == 'true'
        assert len(result['text']) <= 280
        # Should not end mid-word
        if len(result['text']) < len(long_response):
            assert not result['text'].endswith('a')

    def test_generate_tweet_empty_response(self) -> None:
        """Test handling of empty LLM response."""
        llm = MockLLMInterface(response='')
        vault = MockVaultManager()

        skill = TwitterPosterSkill(llm, vault)
        result = skill.generate_tweet()

        assert result['generated'] == 'false'
        assert 'error' in result

    def test_generate_tweet_whitespace_response(self) -> None:
        """Test handling of whitespace-only response."""
        llm = MockLLMInterface(response='   ')
        vault = MockVaultManager()

        skill = TwitterPosterSkill(llm, vault)
        result = skill.generate_tweet()

        assert result['generated'] == 'false'

    def test_repr(self) -> None:
        """Test string representation."""
        llm = MockLLMInterface()
        vault = MockVaultManager()

        skill = TwitterPosterSkill(llm, vault)

        assert repr(skill) == 'TwitterPosterSkill()'

    def test_max_tweet_length_constant(self) -> None:
        """Test MAX_TWEET_LENGTH constant."""
        llm = MockLLMInterface()
        vault = MockVaultManager()

        skill = TwitterPosterSkill(llm, vault)

        assert skill.MAX_TWEET_LENGTH == 280


class TestTwitterSummarySkill:
    """Tests for TwitterSummarySkill."""

    def test_name_property(self) -> None:
        """Test skill name property."""
        llm = MockLLMInterface()
        mcp = MockMCPClient()

        skill = TwitterSummarySkill(llm, mcp)

        assert skill.name == 'twitter_summary'

    def test_description_property(self) -> None:
        """Test skill description property."""
        llm = MockLLMInterface()
        mcp = MockMCPClient()

        skill = TwitterSummarySkill(llm, mcp)

        assert 'summaries' in skill.description.lower()
        assert 'Twitter' in skill.description

    def test_can_handle_twitter_summary(self) -> None:
        """Test can_handle returns True for twitter_summary."""
        llm = MockLLMInterface()
        mcp = MockMCPClient()

        skill = TwitterSummarySkill(llm, mcp)

        assert skill.can_handle('twitter_summary') is True

    def test_can_handle_other_types(self) -> None:
        """Test can_handle returns False for other task types."""
        llm = MockLLMInterface()
        mcp = MockMCPClient()

        skill = TwitterSummarySkill(llm, mcp)

        assert skill.can_handle('twitter_post') is False
        assert skill.can_handle('email') is False

    def test_generate_summary_success(self) -> None:
        """Test successful summary generation."""
        llm = MockLLMInterface(response='# Twitter Summary\n\nGreat engagement!')
        mcp = MockMCPClient()

        skill = TwitterSummarySkill(llm, mcp)
        result = skill.generate_summary()

        assert result['generated'] == 'true'
        assert 'summary_text' in result
        assert result['post_count'] == 2
        assert result['mention_count'] == 1

    def test_generate_summary_no_mcp_client(self) -> None:
        """Test summary generation without MCP client."""
        llm = MockLLMInterface()

        skill = TwitterSummarySkill(llm, None)
        result = skill.generate_summary()

        assert result['generated'] == 'false'
        assert 'error' in result

    def test_generate_summary_empty_response(self) -> None:
        """Test handling of empty LLM response."""
        llm = MockLLMInterface(response='')
        mcp = MockMCPClient()

        skill = TwitterSummarySkill(llm, mcp)
        result = skill.generate_summary()

        assert result['generated'] == 'false'
        assert 'error' in result

    def test_generate_summary_handles_mcp_error(self) -> None:
        """Test handling of MCP client error gracefully."""
        llm = MockLLMInterface()

        failing_mcp = MagicMock()
        failing_mcp.call_tool.side_effect = Exception('MCP error')

        skill = TwitterSummarySkill(llm, failing_mcp)
        result = skill.generate_summary()

        # MCP errors are handled gracefully - summary is still generated with empty data
        assert result['generated'] == 'true'
        assert result['post_count'] == 0
        assert result['mention_count'] == 0

    def test_get_timeline_parses_response(self) -> None:
        """Test timeline parsing."""
        llm = MockLLMInterface()
        mcp = MockMCPClient()

        skill = TwitterSummarySkill(llm, mcp)
        timeline = skill._get_timeline(limit=10)

        assert 'tweets' in timeline
        assert len(timeline['tweets']) == 2

    def test_get_mentions_parses_response(self) -> None:
        """Test mentions parsing."""
        llm = MockLLMInterface()
        mcp = MockMCPClient()

        skill = TwitterSummarySkill(llm, mcp)
        mentions = skill._get_mentions(limit=10)

        assert 'mentions' in mentions
        assert len(mentions['mentions']) == 1

    def test_build_prompt_includes_data(self) -> None:
        """Test prompt building includes data."""
        llm = MockLLMInterface()
        mcp = MockMCPClient()

        skill = TwitterSummarySkill(llm, mcp)

        posts = [{'text': 'Test post', 'metrics': {'likes': 5}}]
        mentions = [{'text': '@user mention'}]

        prompt = skill._build_prompt(posts, mentions)

        assert 'Test post' in prompt
        assert '@user mention' in prompt

    def test_repr(self) -> None:
        """Test string representation."""
        llm = MockLLMInterface()
        mcp = MockMCPClient()

        skill = TwitterSummarySkill(llm, mcp)

        assert repr(skill) == 'TwitterSummarySkill()'


class TestTwitterPosterSkillTruncation:
    """Tests for tweet truncation edge cases."""

    def test_truncate_exact_280(self) -> None:
        """Test no truncation when exactly 280 chars."""
        exact_280 = 'a' * 280
        llm = MockLLMInterface(response=exact_280)
        vault = MockVaultManager()

        skill = TwitterPosterSkill(llm, vault)
        result = skill.generate_tweet()

        assert len(result['text']) == 280

    def test_truncate_preserves_content(self) -> None:
        """Test truncation preserves as much content as possible."""
        response = 'Important message here! ' + 'x' * 260
        llm = MockLLMInterface(response=response)
        vault = MockVaultManager()

        skill = TwitterPosterSkill(llm, vault)
        result = skill.generate_tweet()

        assert 'Important message here!' in result['text']
