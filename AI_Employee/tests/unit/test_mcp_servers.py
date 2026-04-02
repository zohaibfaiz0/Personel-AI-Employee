"""Tests for MCP servers (Email and LinkedIn).

Tests cover:
- JSON-RPC request handling
- Tool execution
- Error handling
- DRY_RUN mode
"""

import json
from unittest.mock import patch

from ai_employee.mcp.servers.email_server import EmailMCPServer
from ai_employee.mcp.servers.linkedin_server import LinkedInMCPServer

# ============================================================================
# Email MCP Server Tests
# ============================================================================


class TestEmailMCPServerInitialize:
    """Tests for EmailMCPServer initialization."""

    def test_initializes_with_defaults(self) -> None:
        """Test server initializes with default settings."""
        with patch.dict('os.environ', {}, clear=True):
            server = EmailMCPServer()

        assert server.gmail_enabled is False
        assert server.dry_run is True  # Default is true for safety

    def test_initializes_with_gmail_enabled(self) -> None:
        """Test server initializes with Gmail enabled."""
        with patch.dict('os.environ', {'GMAIL_ENABLED': 'true'}):
            server = EmailMCPServer()

        assert server.gmail_enabled is True

    def test_initializes_with_dry_run_false(self) -> None:
        """Test server initializes with dry_run disabled."""
        with patch.dict('os.environ', {'DRY_RUN': 'false'}):
            server = EmailMCPServer()

        assert server.dry_run is False

    def test_initializes_with_smtp_settings(self) -> None:
        """Test server initializes with SMTP settings."""
        with patch.dict(
            'os.environ',
            {
                'SMTP_HOST': 'smtp.example.com',
                'SMTP_PORT': '587',
                'SMTP_USER': 'user@example.com',
                'SMTP_PASSWORD': 'secret',
            },
        ):
            server = EmailMCPServer()

        assert server.smtp_host == 'smtp.example.com'
        assert server.smtp_port == 587
        assert server.smtp_user == 'user@example.com'
        assert server.smtp_password == 'secret'


class TestEmailMCPServerHandleRequest:
    """Tests for EmailMCPServer request handling."""

    def test_handles_initialize_request(self) -> None:
        """Test handling of initialize request."""
        server = EmailMCPServer()
        request = {
            'jsonrpc': '2.0',
            'method': 'initialize',
            'params': {
                'protocolVersion': '2024-11-05',
                'clientInfo': {'name': 'test-client'},
            },
            'id': 1,
        }

        response = server._handle_request(request)

        assert response['jsonrpc'] == '2.0'
        assert 'result' in response
        assert response['result']['protocolVersion'] == '2024-11-05'
        assert response['result']['serverInfo']['name'] == 'email-mcp-server'

    def test_handles_tools_list_request(self) -> None:
        """Test handling of tools/list request."""
        server = EmailMCPServer()
        request = {
            'jsonrpc': '2.0',
            'method': 'tools/list',
            'id': 2,
        }

        response = server._handle_request(request)

        assert 'result' in response
        tools = response['result']['tools']
        assert len(tools) == 1
        assert tools[0]['name'] == 'send_email'

    def test_handles_shutdown_request(self) -> None:
        """Test handling of shutdown request."""
        server = EmailMCPServer()
        request = {
            'jsonrpc': '2.0',
            'method': 'shutdown',
            'id': 3,
        }

        response = server._handle_request(request)

        assert response['result'] is None

    def test_returns_error_for_unknown_method(self) -> None:
        """Test error for unknown method."""
        server = EmailMCPServer()
        request = {
            'jsonrpc': '2.0',
            'method': 'unknown_method',
            'id': 4,
        }

        response = server._handle_request(request)

        assert 'error' in response
        assert response['error']['code'] == -32601

    def test_returns_error_for_invalid_jsonrpc_version(self) -> None:
        """Test error for invalid jsonrpc version."""
        server = EmailMCPServer()
        request = {
            'jsonrpc': '1.0',
            'method': 'initialize',
            'id': 5,
        }

        response = server._handle_request(request)

        assert 'error' in response
        assert response['error']['code'] == -32600


class TestEmailMCPServerSendEmail:
    """Tests for EmailMCPServer send_email tool."""

    def test_sends_email_in_dry_run_mode(self) -> None:
        """Test send_email in dry_run mode."""
        with patch.dict('os.environ', {'DRY_RUN': 'true'}):
            server = EmailMCPServer()
            request = {
                'jsonrpc': '2.0',
                'method': 'tools/call',
                'params': {
                    'name': 'send_email',
                    'arguments': {
                        'to': 'test@example.com',
                        'subject': 'Test Subject',
                        'body': 'Test body content',
                    },
                },
                'id': 1,
            }

            response = server._handle_request(request)

        assert 'result' in response
        content = json.loads(response['result']['content'][0]['text'])
        assert content['status'] == 'dry_run'
        assert content['to'] == 'test@example.com'

    def test_returns_error_for_missing_to(self) -> None:
        """Test error when 'to' is missing."""
        server = EmailMCPServer()
        request = {
            'jsonrpc': '2.0',
            'method': 'tools/call',
            'params': {
                'name': 'send_email',
                'arguments': {
                    'subject': 'Test',
                    'body': 'Body',
                },
            },
            'id': 1,
        }

        response = server._handle_request(request)

        assert 'error' in response
        assert 'to' in response['error']['message']

    def test_returns_error_for_missing_subject(self) -> None:
        """Test error when 'subject' is missing."""
        server = EmailMCPServer()
        request = {
            'jsonrpc': '2.0',
            'method': 'tools/call',
            'params': {
                'name': 'send_email',
                'arguments': {
                    'to': 'test@example.com',
                    'body': 'Body',
                },
            },
            'id': 1,
        }

        response = server._handle_request(request)

        assert 'error' in response
        assert 'subject' in response['error']['message']

    def test_returns_error_for_missing_body(self) -> None:
        """Test error when 'body' is missing."""
        server = EmailMCPServer()
        request = {
            'jsonrpc': '2.0',
            'method': 'tools/call',
            'params': {
                'name': 'send_email',
                'arguments': {
                    'to': 'test@example.com',
                    'subject': 'Test',
                },
            },
            'id': 1,
        }

        response = server._handle_request(request)

        assert 'error' in response
        assert 'body' in response['error']['message']

    def test_returns_error_for_unknown_tool(self) -> None:
        """Test error for unknown tool name."""
        server = EmailMCPServer()
        request = {
            'jsonrpc': '2.0',
            'method': 'tools/call',
            'params': {
                'name': 'unknown_tool',
                'arguments': {},
            },
            'id': 1,
        }

        response = server._handle_request(request)

        assert 'error' in response
        assert response['error']['code'] == -32601


# ============================================================================
# LinkedIn MCP Server Tests
# ============================================================================


class TestLinkedInMCPServerInitialize:
    """Tests for LinkedInMCPServer initialization."""

    def test_initializes_with_defaults(self) -> None:
        """Test server initializes with default settings."""
        with patch.dict('os.environ', {}, clear=True):
            server = LinkedInMCPServer()

        assert server.enabled is False
        assert server.dry_run is True

    def test_initializes_with_linkedin_enabled(self) -> None:
        """Test server initializes with LinkedIn enabled."""
        with patch.dict(
            'os.environ',
            {'LINKEDIN_ENABLED': 'true', 'LINKEDIN_ACCESS_TOKEN': 'test_token'},
        ):
            server = LinkedInMCPServer()

        assert server.enabled is True
        assert server.access_token == 'test_token'


class TestLinkedInMCPServerHandleRequest:
    """Tests for LinkedInMCPServer request handling."""

    def test_handles_initialize_request(self) -> None:
        """Test handling of initialize request."""
        server = LinkedInMCPServer()
        request = {
            'jsonrpc': '2.0',
            'method': 'initialize',
            'params': {},
            'id': 1,
        }

        response = server._handle_request(request)

        assert response['jsonrpc'] == '2.0'
        assert 'result' in response
        assert response['result']['serverInfo']['name'] == 'linkedin-mcp-server'

    def test_handles_tools_list_request(self) -> None:
        """Test handling of tools/list request."""
        server = LinkedInMCPServer()
        request = {
            'jsonrpc': '2.0',
            'method': 'tools/list',
            'id': 2,
        }

        response = server._handle_request(request)

        assert 'result' in response
        tools = response['result']['tools']
        tool_names = [t['name'] for t in tools]
        assert 'post_update' in tool_names
        assert 'get_profile' in tool_names


class TestLinkedInMCPServerPostUpdate:
    """Tests for LinkedInMCPServer post_update tool."""

    def test_posts_update_in_dry_run_mode(self) -> None:
        """Test post_update in dry_run mode."""
        with patch.dict('os.environ', {'DRY_RUN': 'true'}):
            server = LinkedInMCPServer()
            request = {
                'jsonrpc': '2.0',
                'method': 'tools/call',
                'params': {
                    'name': 'post_update',
                    'arguments': {
                        'content': 'Test post content',
                        'visibility': 'PUBLIC',
                    },
                },
                'id': 1,
            }

            response = server._handle_request(request)

        assert 'result' in response
        content = json.loads(response['result']['content'][0]['text'])
        assert content['status'] == 'dry_run'

    def test_returns_error_for_missing_content(self) -> None:
        """Test error when 'content' is missing."""
        server = LinkedInMCPServer()
        request = {
            'jsonrpc': '2.0',
            'method': 'tools/call',
            'params': {
                'name': 'post_update',
                'arguments': {},
            },
            'id': 1,
        }

        response = server._handle_request(request)

        assert 'error' in response
        assert 'content' in response['error']['message']

    def test_returns_error_for_content_too_long(self) -> None:
        """Test error when content exceeds max length."""
        server = LinkedInMCPServer()
        request = {
            'jsonrpc': '2.0',
            'method': 'tools/call',
            'params': {
                'name': 'post_update',
                'arguments': {
                    'content': 'x' * 3001,  # Over 3000 limit
                },
            },
            'id': 1,
        }

        response = server._handle_request(request)

        assert 'error' in response
        assert 'too long' in response['error']['message']

    def test_get_profile_in_dry_run_mode(self) -> None:
        """Test get_profile in dry_run mode."""
        with patch.dict('os.environ', {'DRY_RUN': 'true'}):
            server = LinkedInMCPServer()
            request = {
                'jsonrpc': '2.0',
                'method': 'tools/call',
                'params': {
                    'name': 'get_profile',
                    'arguments': {},
                },
                'id': 1,
            }

            response = server._handle_request(request)

        assert 'result' in response
        content = json.loads(response['result']['content'][0]['text'])
        assert content['status'] == 'dry_run'
        assert 'profile' in content


class TestLinkedInMCPServerDisabledMode:
    """Tests for LinkedInMCPServer when disabled."""

    def test_post_update_returns_disabled_status(self) -> None:
        """Test post_update returns disabled when not enabled."""
        with patch.dict(
            'os.environ',
            {'DRY_RUN': 'false', 'LINKEDIN_ENABLED': 'false'},
        ):
            server = LinkedInMCPServer()
            result = server._do_post_update('Test content', 'PUBLIC')

        assert result['status'] == 'disabled'

    def test_get_profile_returns_disabled_status(self) -> None:
        """Test get_profile returns disabled when not enabled."""
        with patch.dict(
            'os.environ',
            {'DRY_RUN': 'false', 'LINKEDIN_ENABLED': 'false'},
        ):
            server = LinkedInMCPServer()
            result = server._do_get_profile()

        assert result['status'] == 'disabled'
