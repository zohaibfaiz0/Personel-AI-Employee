"""Tests for BrowserMCPServer and browser safety utilities."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.utils.browser_safety import (
    clean_html,
    extract_title,
    is_safe_url,
)

if TYPE_CHECKING:
    from ai_employee.mcp.servers.browser_server import BrowserMCPServer


class TestIsSafeUrl:
    """Tests for is_safe_url SSRF protection."""

    def test_safe_url_google(self) -> None:
        """Test that google.com is considered safe."""
        assert is_safe_url('https://google.com') is True
        assert is_safe_url('http://google.com') is True

    def test_safe_url_with_path(self) -> None:
        """Test that URLs with paths are handled."""
        assert is_safe_url('https://example.com/page') is True
        assert is_safe_url('https://example.com/path/to/page?query=value') is True

    def test_unsafe_url_localhost(self) -> None:
        """Test that localhost is blocked."""
        assert is_safe_url('http://localhost') is False
        assert is_safe_url('http://localhost:8080') is False
        assert is_safe_url('http://localhost.localdomain') is False

    def test_unsafe_url_loopback_ip(self) -> None:
        """Test that loopback IP (127.0.0.1) is blocked."""
        assert is_safe_url('http://127.0.0.1') is False
        assert is_safe_url('http://127.0.0.1:8080') is False
        assert is_safe_url('http://127.0.0.1/admin') is False

    def test_unsafe_url_private_ip_192_168(self) -> None:
        """Test that 192.168.x.x is blocked."""
        assert is_safe_url('http://192.168.1.1') is False
        assert is_safe_url('http://192.168.0.1') is False
        assert is_safe_url('http://192.168.100.50:8080') is False

    def test_unsafe_url_private_ip_10(self) -> None:
        """Test that 10.x.x.x is blocked."""
        assert is_safe_url('http://10.0.0.1') is False
        assert is_safe_url('http://10.10.10.10') is False
        assert is_safe_url('https://10.0.0.1/internal') is False

    def test_unsafe_url_private_ip_172_16(self) -> None:
        """Test that 172.16.x.x - 172.31.x.x is blocked."""
        assert is_safe_url('http://172.16.0.1') is False
        assert is_safe_url('http://172.31.255.255') is False

    def test_unsafe_url_link_local(self) -> None:
        """Test that link-local addresses are blocked."""
        assert is_safe_url('http://169.254.1.1') is False

    def test_unsafe_url_cloud_metadata(self) -> None:
        """Test that cloud metadata endpoints are blocked."""
        assert is_safe_url('http://metadata.google.internal') is False
        assert is_safe_url('http://169.254.169.254') is False

    def test_unsafe_url_ftp_scheme(self) -> None:
        """Test that non-HTTP schemes are blocked."""
        assert is_safe_url('ftp://example.com') is False
        assert is_safe_url('file:///etc/passwd') is False
        assert is_safe_url('javascript:alert(1)') is False

    def test_empty_url(self) -> None:
        """Test that empty URL is blocked."""
        assert is_safe_url('') is False

    def test_malformed_url(self) -> None:
        """Test that malformed URLs are blocked."""
        assert is_safe_url('not a url') is False
        assert is_safe_url('://missing-scheme') is False


class TestCleanHtml:
    """Tests for clean_html HTML sanitization."""

    def test_removes_script_tags(self) -> None:
        """Test that script tags are removed."""
        html = '<html><script>alert("xss")</script><p>Hello</p></html>'
        result = clean_html(html)
        assert 'alert' not in result
        assert 'Hello' in result

    def test_removes_style_tags(self) -> None:
        """Test that style tags are removed."""
        html = '<html><style>body { color: red; }</style><p>Content</p></html>'
        result = clean_html(html)
        assert 'color: red' not in result
        assert 'Content' in result

    def test_removes_iframe_tags(self) -> None:
        """Test that iframe tags are removed."""
        html = '<html><iframe src="evil.com"></iframe><p>Safe content</p></html>'
        result = clean_html(html)
        assert 'evil.com' not in result
        assert 'Safe content' in result

    def test_normalizes_whitespace(self) -> None:
        """Test that whitespace is normalized."""
        html = '<p>Hello</p>\n\n\n<p>World</p>   <p>Test</p>'
        result = clean_html(html)
        assert '  ' not in result  # No double spaces
        assert 'Hello' in result
        assert 'World' in result

    def test_truncates_long_content(self) -> None:
        """Test that content is truncated to max_length."""
        long_text = 'a' * 5000
        html = f'<p>{long_text}</p>'
        result = clean_html(html, max_length=2000)
        assert len(result) <= 2003  # max_length + potential '...'

    def test_empty_html(self) -> None:
        """Test that empty HTML returns empty string."""
        assert clean_html('') == ''
        assert clean_html(None) == ''  # type: ignore[arg-type]

    def test_preserves_text_content(self) -> None:
        """Test that text content is preserved."""
        html = '<html><body><h1>Title</h1><p>Paragraph with content.</p></body></html>'
        result = clean_html(html)
        assert 'Title' in result
        assert 'Paragraph with content' in result


class TestExtractTitle:
    """Tests for extract_title function."""

    def test_extracts_title(self) -> None:
        """Test that title is extracted from HTML."""
        html = '<html><head><title>Page Title</title></head><body>Content</body></html>'
        assert extract_title(html) == 'Page Title'

    def test_returns_untitled_if_no_title(self) -> None:
        """Test that 'Untitled' is returned if no title tag."""
        html = '<html><body>Content without title</body></html>'
        assert extract_title(html) == 'Untitled'

    def test_handles_empty_html(self) -> None:
        """Test handling of empty HTML."""
        assert extract_title('') == 'Untitled'

    def test_truncates_long_titles(self) -> None:
        """Test that very long titles are truncated."""
        long_title = 'A' * 500
        html = f'<html><head><title>{long_title}</title></head></html>'
        result = extract_title(html)
        assert len(result) <= 200


class TestBrowserMCPServer:
    """Tests for BrowserMCPServer MCP implementation."""

    @pytest.fixture
    def server(self) -> BrowserMCPServer:
        """Create a BrowserMCPServer instance for testing."""
        from ai_employee.mcp.servers.browser_server import BrowserMCPServer

        return BrowserMCPServer()

    def test_server_initialization(self, server: BrowserMCPServer) -> None:
        """Test that server initializes with correct defaults."""
        assert server.dry_run is True  # Default is True
        assert server.timeout > 0
        assert server.user_agent != ''

    def test_list_tools_returns_tools(self, server: BrowserMCPServer) -> None:
        """Test that tools/list returns navigate and search tools."""
        response = server._list_tools('test-id')
        assert response['jsonrpc'] == '2.0'
        assert response['id'] == 'test-id'
        tool_names = [t['name'] for t in response['result']['tools']]
        assert 'navigate' in tool_names
        assert 'search' in tool_names

    def test_initialize_returns_capabilities(self, server: BrowserMCPServer) -> None:
        """Test that initialize returns server capabilities."""
        response = server._initialize('test-id', {'clientInfo': {'name': 'test'}})
        assert response['jsonrpc'] == '2.0'
        assert response['id'] == 'test-id'
        assert 'result' in response
        assert 'capabilities' in response['result']
        assert response['result']['serverInfo']['name'] == 'browser-mcp-server'

    def test_navigate_missing_url_returns_error(self, server: BrowserMCPServer) -> None:
        """Test that navigate without URL returns error."""
        response = server._navigate('test-id', {})
        assert 'error' in response
        assert response['error']['code'] == -32602

    def test_navigate_unsafe_url_returns_blocked(self, server: BrowserMCPServer) -> None:
        """Test that navigate with unsafe URL returns blocked status."""
        response = server._navigate('test-id', {'url': 'http://localhost'})
        assert response['jsonrpc'] == '2.0'
        content = json.loads(response['result']['content'][0]['text'])
        assert content['status'] == 'blocked'

    def test_navigate_dry_run_returns_simulated(self, server: BrowserMCPServer) -> None:
        """Test that navigate in dry_run mode returns simulated response."""
        server.dry_run = True
        response = server._navigate('test-id', {'url': 'https://example.com'})
        content = json.loads(response['result']['content'][0]['text'])
        assert content['status'] == 'dry_run'
        assert content['url'] == 'https://example.com'

    @patch('requests.get')
    def test_navigate_real_returns_content(
        self,
        mock_get: MagicMock,
        server: BrowserMCPServer,
    ) -> None:
        """Test that navigate with real request returns content."""
        server.dry_run = False
        mock_response = MagicMock()
        mock_response.text = (
            '<html><head><title>Test Page</title></head><body><p>Hello World</p></body></html>'
        )
        mock_response.raise_for_status = MagicMock()
        mock_get.return_value = mock_response

        response = server._navigate('test-id', {'url': 'https://example.com', 'max_length': 1000})
        content = json.loads(response['result']['content'][0]['text'])

        assert content['status'] == 'success'
        assert content['title'] == 'Test Page'
        assert 'Hello World' in content['content']
        mock_get.assert_called_once()

    @patch('requests.get')
    def test_navigate_timeout_returns_error(
        self,
        mock_get: MagicMock,
        server: BrowserMCPServer,
    ) -> None:
        """Test that navigate timeout returns error."""
        import requests

        server.dry_run = False
        mock_get.side_effect = requests.Timeout('Connection timed out')

        response = server._navigate('test-id', {'url': 'https://example.com'})
        assert 'error' in response
        assert 'timed out' in response['error']['message'].lower()

    def test_search_returns_mock_results(self, server: BrowserMCPServer) -> None:
        """Test that search returns mocked results."""
        response = server._search('test-id', {'query': 'test query', 'num_results': 3})
        content = json.loads(response['result']['content'][0]['text'])

        assert content['status'] == 'success'
        assert content['query'] == 'test query'
        assert len(content['results']) == 3
        assert 'mock' in content['note'].lower() or 'simulated' in content['note'].lower()

    def test_search_missing_query_returns_error(self, server: BrowserMCPServer) -> None:
        """Test that search without query returns error."""
        response = server._search('test-id', {})
        assert 'error' in response
        assert response['error']['code'] == -32602

    def test_error_response_format(self, server: BrowserMCPServer) -> None:
        """Test that error responses have correct format."""
        response = server._error_response('test-id', -12345, 'Test error message')
        assert response['jsonrpc'] == '2.0'
        assert response['id'] == 'test-id'
        assert response['error']['code'] == -12345
        assert response['error']['message'] == 'Test error message'

    def test_shutdown_returns_null_result(self, server: BrowserMCPServer) -> None:
        """Test that shutdown returns null result."""
        response = server._shutdown('test-id')
        assert response['jsonrpc'] == '2.0'
        assert response['result'] is None


class TestBrowserSafetyIntegration:
    """Integration tests for browser safety with MCP server."""

    @pytest.fixture
    def server(self) -> BrowserMCPServer:
        """Create a BrowserMCPServer instance for testing."""
        from ai_employee.mcp.servers.browser_server import BrowserMCPServer

        return BrowserMCPServer()

    def test_private_ip_blocked_before_network_call(
        self,
        server: BrowserMCPServer,
    ) -> None:
        """Test that private IPs are blocked before any network call."""
        # Should return blocked even in non-dry-run mode
        server.dry_run = False
        response = server._navigate('test-id', {'url': 'http://192.168.1.1/admin'})
        content = json.loads(response['result']['content'][0]['text'])
        assert content['status'] == 'blocked'

    def test_localhost_blocked_in_dry_run(
        self,
        server: BrowserMCPServer,
    ) -> None:
        """Test that localhost is blocked even in dry run."""
        server.dry_run = True
        response = server._navigate('test-id', {'url': 'http://localhost:8080'})
        # Should be blocked, not dry_run
        content = json.loads(response['result']['content'][0]['text'])
        assert content['status'] == 'blocked'
