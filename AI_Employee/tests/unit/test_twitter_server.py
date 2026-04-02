"""Tests for Twitter MCP Server."""

from __future__ import annotations

import json
import os
from typing import Any

import pytest


class TestTwitterMCPServer:
    """Tests for TwitterMCPServer."""

    @pytest.fixture
    def server(self) -> Any:
        """Create a Twitter MCP server instance."""
        from ai_employee.mcp.servers.twitter_server import TwitterMCPServer

        # Set mock mode
        os.environ['TWITTER_MOCK_MODE'] = 'true'
        os.environ['DRY_RUN'] = 'true'
        return TwitterMCPServer()

    def test_initialize(self, server: Any) -> None:
        """Test initialize request."""
        response = server._initialize('test-id', {'clientInfo': {'name': 'test'}})

        assert response['jsonrpc'] == '2.0'
        assert response['result']['protocolVersion'] == '2024-11-05'
        assert response['result']['serverInfo']['name'] == 'twitter-mcp-server'

    def test_list_tools(self, server: Any) -> None:
        """Test tools/list request returns 4 tools."""
        response = server._list_tools('test-id')

        assert response['jsonrpc'] == '2.0'
        tools = response['result']['tools']
        assert len(tools) == 4

        tool_names = [t['name'] for t in tools]
        assert 'post_tweet' in tool_names
        assert 'get_mentions' in tool_names
        assert 'get_timeline' in tool_names
        assert 'search_tweets' in tool_names

    def test_post_tweet_valid(self, server: Any) -> None:
        """Test post_tweet with valid text."""
        response = server._call_tool(
            'test-id',
            {
                'name': 'post_tweet',
                'arguments': {'text': 'Hello Twitter! #test'},
            },
        )

        assert response['jsonrpc'] == '2.0'
        content = json.loads(response['result']['content'][0]['text'])
        assert content['status'] == 'dry_run'
        assert content['text'] == 'Hello Twitter! #test'

    def test_post_tweet_too_long(self, server: Any) -> None:
        """Test post_tweet with text > 280 chars."""
        long_text = 'a' * 300

        response = server._call_tool(
            'test-id',
            {
                'name': 'post_tweet',
                'arguments': {'text': long_text},
            },
        )

        assert 'error' in response
        assert '280' in response['error']['message']

    def test_post_tweet_empty(self, server: Any) -> None:
        """Test post_tweet with empty text."""
        response = server._call_tool(
            'test-id',
            {
                'name': 'post_tweet',
                'arguments': {'text': ''},
            },
        )

        assert 'error' in response

    def test_post_tweet_missing_text(self, server: Any) -> None:
        """Test post_tweet without text argument."""
        response = server._call_tool(
            'test-id',
            {
                'name': 'post_tweet',
                'arguments': {},
            },
        )

        assert 'error' in response

    def test_get_mentions(self, server: Any) -> None:
        """Test get_mentions returns list."""
        response = server._call_tool(
            'test-id',
            {
                'name': 'get_mentions',
                'arguments': {'limit': 5},
            },
        )

        assert response['jsonrpc'] == '2.0'
        content = json.loads(response['result']['content'][0]['text'])
        assert content['status'] == 'success'
        assert 'mentions' in content
        assert isinstance(content['mentions'], list)

    def test_get_timeline(self, server: Any) -> None:
        """Test get_timeline returns list with metrics."""
        response = server._call_tool(
            'test-id',
            {
                'name': 'get_timeline',
                'arguments': {'limit': 5},
            },
        )

        assert response['jsonrpc'] == '2.0'
        content = json.loads(response['result']['content'][0]['text'])
        assert content['status'] == 'success'
        assert 'tweets' in content

        # Check metrics in tweets
        if content['tweets']:
            assert 'metrics' in content['tweets'][0]
            assert 'likes' in content['tweets'][0]['metrics']

    def test_search_tweets(self, server: Any) -> None:
        """Test search_tweets returns results."""
        response = server._call_tool(
            'test-id',
            {
                'name': 'search_tweets',
                'arguments': {'query': 'AI', 'limit': 5},
            },
        )

        assert response['jsonrpc'] == '2.0'
        content = json.loads(response['result']['content'][0]['text'])
        assert content['status'] == 'success'
        assert content['query'] == 'AI'
        assert 'tweets' in content

    def test_search_tweets_missing_query(self, server: Any) -> None:
        """Test search_tweets without query."""
        response = server._call_tool(
            'test-id',
            {
                'name': 'search_tweets',
                'arguments': {},
            },
        )

        assert 'error' in response

    def test_unknown_tool(self, server: Any) -> None:
        """Test calling unknown tool returns error."""
        response = server._call_tool(
            'test-id',
            {
                'name': 'unknown_tool',
                'arguments': {},
            },
        )

        assert 'error' in response
        assert 'Tool not found' in response['error']['message']

    def test_shutdown(self, server: Any) -> None:
        """Test shutdown request."""
        response = server._shutdown('test-id')

        assert response['jsonrpc'] == '2.0'
        assert response['result'] is None

    def test_mock_post_tweet_in_mock_mode(self) -> None:
        """Test mock post_tweet when not in dry_run."""
        from ai_employee.mcp.servers.twitter_server import TwitterMCPServer

        os.environ['TWITTER_MOCK_MODE'] = 'true'
        os.environ['DRY_RUN'] = 'false'

        server = TwitterMCPServer()
        response = server._call_tool(
            'test-id',
            {
                'name': 'post_tweet',
                'arguments': {'text': 'Test tweet'},
            },
        )

        content = json.loads(response['result']['content'][0]['text'])
        assert content['status'] == 'posted'
        assert 'tweet_id' in content
        assert 'url' in content

    def test_mock_mentions_have_required_fields(self, server: Any) -> None:
        """Test mock mentions have all required fields."""
        response = server._call_tool(
            'test-id',
            {
                'name': 'get_mentions',
                'arguments': {'limit': 3},
            },
        )

        content = json.loads(response['result']['content'][0]['text'])

        for mention in content['mentions']:
            assert 'id' in mention
            assert 'text' in mention
            assert 'author_username' in mention
            assert 'created_at' in mention

    def test_mock_timeline_has_required_fields(self, server: Any) -> None:
        """Test mock timeline tweets have all required fields."""
        response = server._call_tool(
            'test-id',
            {
                'name': 'get_timeline',
                'arguments': {'limit': 3},
            },
        )

        content = json.loads(response['result']['content'][0]['text'])

        for tweet in content['tweets']:
            assert 'id' in tweet
            assert 'text' in tweet
            assert 'created_at' in tweet
            assert 'metrics' in tweet


class TestTwitterMCPServerRequestHandling:
    """Tests for JSON-RPC request handling."""

    def test_handle_request_initialize(self) -> None:
        from ai_employee.mcp.servers.twitter_server import TwitterMCPServer

        os.environ['TWITTER_MOCK_MODE'] = 'true'
        server = TwitterMCPServer()

        request = {
            'jsonrpc': '2.0',
            'method': 'initialize',
            'id': 1,
            'params': {'clientInfo': {'name': 'test'}},
        }

        response = server._handle_request(request)
        assert response['id'] == 1
        assert 'result' in response

    def test_handle_request_invalid_jsonrpc(self) -> None:
        from ai_employee.mcp.servers.twitter_server import TwitterMCPServer

        server = TwitterMCPServer()

        request = {
            'jsonrpc': '1.0',  # Invalid version
            'method': 'initialize',
            'id': 1,
        }

        response = server._handle_request(request)
        assert 'error' in response

    def test_handle_request_unknown_method(self) -> None:
        from ai_employee.mcp.servers.twitter_server import TwitterMCPServer

        server = TwitterMCPServer()

        request = {
            'jsonrpc': '2.0',
            'method': 'unknown_method',
            'id': 1,
        }

        response = server._handle_request(request)
        assert 'error' in response
        assert 'Method not found' in response['error']['message']

    def test_error_response_format(self) -> None:
        from ai_employee.mcp.servers.twitter_server import TwitterMCPServer

        server = TwitterMCPServer()
        response = server._error_response('test-id', -32600, 'Test error')

        assert response['jsonrpc'] == '2.0'
        assert response['error']['code'] == -32600
        assert response['error']['message'] == 'Test error'
        assert response['id'] == 'test-id'
