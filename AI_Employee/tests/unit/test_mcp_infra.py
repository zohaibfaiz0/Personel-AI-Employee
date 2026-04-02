"""Tests for MCP infrastructure (protocol and client).

Tests cover:
- JSON-RPC 2.0 protocol parsing and serialization
- MCPClient subprocess communication
- Error handling and edge cases
"""

import json
from io import StringIO
from unittest.mock import Mock, patch

import pytest

from ai_employee.exceptions import ActionError, TransientError
from ai_employee.mcp.client import MCPClient
from ai_employee.mcp.protocol import (
    JSONRPCError,
    JSONRPCRequest,
    JSONRPCResponse,
    create_request,
    parse_response,
)

# ============================================================================
# Protocol Tests
# ============================================================================


class TestJSONRPCRequest:
    """Tests for JSONRPCRequest model."""

    def test_creates_request_with_all_fields(self) -> None:
        """Test creating a request with all fields."""
        request = JSONRPCRequest(
            method='test/method',
            params={'key': 'value'},
            id='test-id-123',
        )

        assert request.method == 'test/method'
        assert request.params == {'key': 'value'}
        assert request.id == 'test-id-123'
        assert request.jsonrpc == '2.0'

    def test_creates_request_without_params(self) -> None:
        """Test creating a request without params."""
        request = JSONRPCRequest(method='ping', id=1)

        assert request.method == 'ping'
        assert request.params is None
        assert request.id == 1

    def test_to_json_includes_all_fields(self) -> None:
        """Test JSON serialization includes all fields."""
        request = JSONRPCRequest(
            method='tools/call',
            params={'name': 'echo'},
            id='abc',
        )

        json_str = request.to_json()
        data = json.loads(json_str)

        assert data['jsonrpc'] == '2.0'
        assert data['method'] == 'tools/call'
        assert data['params'] == {'name': 'echo'}
        assert data['id'] == 'abc'

    def test_to_json_omits_optional_fields(self) -> None:
        """Test JSON serialization omits None params and id."""
        request = JSONRPCRequest(method='notification')

        json_str = request.to_json()
        data = json.loads(json_str)

        assert data['jsonrpc'] == '2.0'
        assert data['method'] == 'notification'
        assert 'params' not in data
        assert 'id' not in data

    def test_to_json_with_list_params(self) -> None:
        """Test JSON serialization with list params."""
        request = JSONRPCRequest(
            method='add',
            params=[1, 2, 3],
            id=1,
        )

        json_str = request.to_json()
        data = json.loads(json_str)

        assert data['params'] == [1, 2, 3]


class TestJSONRPCError:
    """Tests for JSONRPCError model."""

    def test_creates_error_with_required_fields(self) -> None:
        """Test creating an error with code and message."""
        error = JSONRPCError(code=-32600, message='Invalid Request')

        assert error.code == -32600
        assert error.message == 'Invalid Request'
        assert error.data is None

    def test_creates_error_with_data(self) -> None:
        """Test creating an error with additional data."""
        error = JSONRPCError(
            code=-32602,
            message='Invalid params',
            data={'expected': ['a', 'b'], 'received': 'c'},
        )

        assert error.data == {'expected': ['a', 'b'], 'received': 'c'}

    def test_from_dict_creates_error(self) -> None:
        """Test creating an error from a dictionary."""
        error = JSONRPCError.from_dict(
            {
                'code': -32601,
                'message': 'Method not found',
            }
        )

        assert error.code == -32601
        assert error.message == 'Method not found'

    def test_from_dict_includes_data(self) -> None:
        """Test creating an error from dict includes data."""
        error = JSONRPCError.from_dict(
            {
                'code': -32603,
                'message': 'Internal error',
                'data': 'Stack trace here',
            }
        )

        assert error.data == 'Stack trace here'

    def test_standard_error_codes(self) -> None:
        """Test standard error code constants."""
        assert JSONRPCError.PARSE_ERROR == -32700
        assert JSONRPCError.INVALID_REQUEST == -32600
        assert JSONRPCError.METHOD_NOT_FOUND == -32601
        assert JSONRPCError.INVALID_PARAMS == -32602
        assert JSONRPCError.INTERNAL_ERROR == -32603


class TestJSONRPCResponse:
    """Tests for JSONRPCResponse model."""

    def test_creates_success_response(self) -> None:
        """Test creating a successful response."""
        response = JSONRPCResponse(result={'status': 'ok'}, id=1)

        assert response.result == {'status': 'ok'}
        assert response.error is None
        assert response.id == 1
        assert response.is_success is True

    def test_creates_error_response(self) -> None:
        """Test creating an error response."""
        error = JSONRPCError(code=-32600, message='Invalid Request')
        response = JSONRPCResponse(error=error, id=1)

        assert response.result is None
        assert response.error == error
        assert response.is_success is False

    def test_from_dict_success_response(self) -> None:
        """Test parsing a successful response from dict."""
        response = JSONRPCResponse.from_dict(
            {
                'jsonrpc': '2.0',
                'result': {'data': [1, 2, 3]},
                'id': 'req-123',
            }
        )

        assert response.result == {'data': [1, 2, 3]}
        assert response.error is None
        assert response.id == 'req-123'
        assert response.is_success is True

    def test_from_dict_error_response(self) -> None:
        """Test parsing an error response from dict."""
        response = JSONRPCResponse.from_dict(
            {
                'jsonrpc': '2.0',
                'error': {'code': -32601, 'message': 'Method not found'},
                'id': 42,
            }
        )

        assert response.result is None
        assert response.error is not None
        assert response.error.code == -32601
        assert response.error.message == 'Method not found'
        assert response.is_success is False

    def test_from_dict_with_null_id(self) -> None:
        """Test parsing response with null id (parse error case)."""
        response = JSONRPCResponse.from_dict(
            {
                'jsonrpc': '2.0',
                'error': {'code': -32700, 'message': 'Parse error'},
                'id': None,
            }
        )

        assert response.id is None


class TestCreateRequest:
    """Tests for create_request helper function."""

    def test_creates_request_with_auto_id(self) -> None:
        """Test request creation with auto-generated ID."""
        request = create_request('test/method', {'arg': 'value'})

        assert request.method == 'test/method'
        assert request.params == {'arg': 'value'}
        assert request.id is not None
        assert isinstance(request.id, str)

    def test_creates_request_with_explicit_id(self) -> None:
        """Test request creation with explicit ID."""
        request = create_request('test', None, request_id='explicit-id')

        assert request.id == 'explicit-id'

    def test_creates_request_without_params(self) -> None:
        """Test request creation without params."""
        request = create_request('ping')

        assert request.method == 'ping'
        assert request.params is None


class TestParseResponse:
    """Tests for parse_response helper function."""

    def test_parses_valid_success_response(self) -> None:
        """Test parsing a valid success response."""
        json_str = '{"jsonrpc": "2.0", "result": {"status": "ok"}, "id": 1}'
        response = parse_response(json_str)

        assert response.is_success is True
        assert response.result == {'status': 'ok'}
        assert response.id == 1

    def test_parses_valid_error_response(self) -> None:
        """Test parsing a valid error response."""
        json_str = '{"jsonrpc": "2.0", "error": {"code": -32600, "message": "Invalid"}, "id": 1}'
        response = parse_response(json_str)

        assert response.is_success is False
        assert response.error is not None
        assert response.error.code == -32600

    def test_raises_on_invalid_json(self) -> None:
        """Test that invalid JSON raises ValueError."""
        with pytest.raises(ValueError, match='Invalid JSON'):
            parse_response('not valid json')

    def test_raises_on_non_object(self) -> None:
        """Test that non-object JSON raises ValueError."""
        with pytest.raises(ValueError, match='must be a JSON object'):
            parse_response('"a string"')

    def test_raises_on_missing_jsonrpc_version(self) -> None:
        """Test that missing jsonrpc version raises ValueError."""
        with pytest.raises(ValueError, match="Invalid or missing 'jsonrpc'"):
            parse_response('{"result": 42, "id": 1}')

    def test_raises_on_wrong_jsonrpc_version(self) -> None:
        """Test that wrong jsonrpc version raises ValueError."""
        with pytest.raises(ValueError, match="Invalid or missing 'jsonrpc'"):
            parse_response('{"jsonrpc": "1.0", "result": 42, "id": 1}')


# ============================================================================
# Client Tests
# ============================================================================


class TestMCPClientInitialization:
    """Tests for MCPClient initialization."""

    def test_initializes_with_command(self) -> None:
        """Test client initialization with command."""
        mock_process = Mock()
        mock_process.stdin = StringIO()
        mock_process.stdout = StringIO()
        mock_process.pid = 12345
        mock_process.poll.return_value = None

        with patch('subprocess.Popen', return_value=mock_process):
            client = MCPClient(['python', '-m', 'test_server'])

        assert client.command == ['python', '-m', 'test_server']
        assert client.timeout == 10.0
        client.shutdown()

    def test_initializes_with_custom_timeout(self) -> None:
        """Test client initialization with custom timeout."""
        mock_process = Mock()
        mock_process.stdin = StringIO()
        mock_process.stdout = StringIO()
        mock_process.pid = 12345
        mock_process.poll.return_value = None

        with patch('subprocess.Popen', return_value=mock_process):
            client = MCPClient(['test'], timeout=30.0)

        assert client.timeout == 30.0
        client.shutdown()

    def test_raises_on_command_not_found(self) -> None:
        """Test that FileNotFoundError is converted to TransientError."""
        with (
            patch('subprocess.Popen', side_effect=FileNotFoundError('Command not found')),
            pytest.raises(TransientError, match='command not found'),
        ):
            MCPClient(['nonexistent_command'])


class TestMCPClientCommunication:
    """Tests for MCPClient communication methods."""

    def test_call_tool_success(self) -> None:
        """Test successful tool call."""
        mock_process = Mock()
        mock_stdin = Mock()
        mock_stdout = Mock()

        # Set up mock to return a valid response
        response_json = json.dumps(
            {
                'jsonrpc': '2.0',
                'result': {'content': [{'type': 'text', 'text': 'Hello, World!'}]},
                'id': 'test-id',
            }
        )
        mock_stdout.readline.return_value = response_json + '\n'
        mock_stdin.write = Mock()
        mock_stdin.flush = Mock()

        mock_process.stdin = mock_stdin
        mock_process.stdout = mock_stdout
        mock_process.stderr = Mock()
        mock_process.poll.return_value = None
        mock_process.pid = 12345

        with (
            patch('subprocess.Popen', return_value=mock_process),
            patch('ai_employee.mcp.protocol.generate_request_id', return_value='test-id'),
        ):
            client = MCPClient(['test'])
            result = client.call_tool('echo', {'message': 'Hello'})

        assert result == {'text': 'Hello, World!'}
        client.shutdown()

    def test_call_tool_with_error_response(self) -> None:
        """Test tool call that returns an error."""
        mock_process = Mock()
        mock_stdin = Mock()
        mock_stdout = Mock()

        response_json = json.dumps(
            {
                'jsonrpc': '2.0',
                'error': {'code': -32602, 'message': 'Invalid params'},
                'id': 'test-id',
            }
        )
        mock_stdout.readline.return_value = response_json + '\n'
        mock_stdin.write = Mock()
        mock_stdin.flush = Mock()

        mock_process.stdin = mock_stdin
        mock_process.stdout = mock_stdout
        mock_process.stderr = Mock()
        mock_process.poll.return_value = None
        mock_process.pid = 12345

        with (
            patch('subprocess.Popen', return_value=mock_process),
            patch('ai_employee.mcp.protocol.generate_request_id', return_value='test-id'),
        ):
            client = MCPClient(['test'])
            with pytest.raises(ActionError, match='Invalid params'):
                client.call_tool('bad_tool')

        client.shutdown()

    def test_list_tools(self) -> None:
        """Test listing tools from server."""
        mock_process = Mock()
        mock_stdin = Mock()
        mock_stdout = Mock()

        response_json = json.dumps(
            {
                'jsonrpc': '2.0',
                'result': {
                    'tools': [
                        {'name': 'echo', 'description': 'Echo a message'},
                        {'name': 'add', 'description': 'Add two numbers'},
                    ]
                },
                'id': 'test-id',
            }
        )
        mock_stdout.readline.return_value = response_json + '\n'
        mock_stdin.write = Mock()
        mock_stdin.flush = Mock()

        mock_process.stdin = mock_stdin
        mock_process.stdout = mock_stdout
        mock_process.stderr = Mock()
        mock_process.poll.return_value = None
        mock_process.pid = 12345

        with (
            patch('subprocess.Popen', return_value=mock_process),
            patch('ai_employee.mcp.protocol.generate_request_id', return_value='test-id'),
        ):
            client = MCPClient(['test'])
            tools = client.list_tools()

        assert len(tools) == 2
        assert tools[0]['name'] == 'echo'
        client.shutdown()

    def test_initialize(self) -> None:
        """Test initialization handshake."""
        mock_process = Mock()
        mock_stdin = Mock()
        mock_stdout = Mock()

        response_json = json.dumps(
            {
                'jsonrpc': '2.0',
                'result': {
                    'protocolVersion': '2024-11-05',
                    'capabilities': {'tools': {}},
                    'serverInfo': {'name': 'test-server', 'version': '1.0.0'},
                },
                'id': 'test-id',
            }
        )
        mock_stdout.readline.return_value = response_json + '\n'
        mock_stdin.write = Mock()
        mock_stdin.flush = Mock()

        mock_process.stdin = mock_stdin
        mock_process.stdout = mock_stdout
        mock_process.stderr = Mock()
        mock_process.poll.return_value = None
        mock_process.pid = 12345

        with (
            patch('subprocess.Popen', return_value=mock_process),
            patch('ai_employee.mcp.protocol.generate_request_id', return_value='test-id'),
        ):
            client = MCPClient(['test'])
            result = client.initialize()

        assert result['protocolVersion'] == '2024-11-05'
        client.shutdown()


class TestMCPClientLifecycle:
    """Tests for MCPClient lifecycle management."""

    def test_is_alive_when_running(self) -> None:
        """Test is_alive returns True when process is running."""
        mock_process = Mock()
        mock_process.stdin = StringIO()
        mock_process.stdout = StringIO()
        mock_process.poll.return_value = None  # Process is running
        mock_process.pid = 12345

        with patch('subprocess.Popen', return_value=mock_process):
            client = MCPClient(['test'])

        assert client.is_alive() is True
        client.shutdown()

    def test_is_alive_when_stopped(self) -> None:
        """Test is_alive returns False when process has exited."""
        mock_process = Mock()
        mock_process.stdin = StringIO()
        mock_process.stdout = StringIO()
        mock_process.poll.return_value = 0  # Process has exited
        mock_process.pid = 12345

        with patch('subprocess.Popen', return_value=mock_process):
            client = MCPClient(['test'])

        assert client.is_alive() is False
        client.shutdown()

    def test_shutdown_terminates_process(self) -> None:
        """Test shutdown terminates the process."""
        mock_process = Mock()
        mock_process.stdin = StringIO()
        mock_process.stdout = StringIO()
        mock_process.poll.return_value = None
        mock_process.pid = 12345
        mock_process.terminate = Mock()
        mock_process.wait = Mock()
        mock_process.kill = Mock()

        with patch('subprocess.Popen', return_value=mock_process):
            client = MCPClient(['test'])
            client.shutdown()

        mock_process.terminate.assert_called_once()
        mock_process.wait.assert_called_once()

    def test_context_manager(self) -> None:
        """Test using client as context manager."""
        mock_process = Mock()
        mock_process.stdin = StringIO()
        mock_process.stdout = StringIO()
        mock_process.poll.return_value = None
        mock_process.pid = 12345
        mock_process.terminate = Mock()
        mock_process.wait = Mock()

        with (
            patch('subprocess.Popen', return_value=mock_process),
            MCPClient(['test']) as client,
        ):
            assert client.is_alive() is True

        # After context exit, shutdown should be called
        mock_process.terminate.assert_called_once()

    def test_repr(self) -> None:
        """Test string representation of client."""
        mock_process = Mock()
        mock_process.stdin = StringIO()
        mock_process.stdout = StringIO()
        mock_process.poll.return_value = None
        mock_process.pid = 12345

        with patch('subprocess.Popen', return_value=mock_process):
            client = MCPClient(['test', 'arg'])

        repr_str = repr(client)
        assert 'MCPClient' in repr_str
        assert 'test' in repr_str
        assert 'running' in repr_str

        client.shutdown()


class TestMCPClientErrorHandling:
    """Tests for MCPClient error handling."""

    def test_raises_on_closed_connection(self) -> None:
        """Test that closed connection raises TransientError."""
        mock_process = Mock()
        mock_stdin = Mock()
        mock_stdout = Mock()

        mock_stdout.readline.return_value = ''  # Empty = connection closed
        mock_stdin.write = Mock()
        mock_stdin.flush = Mock()

        mock_process.stdin = mock_stdin
        mock_process.stdout = mock_stdout
        mock_process.stderr = Mock()
        mock_process.poll.return_value = None
        mock_process.pid = 12345

        with patch('subprocess.Popen', return_value=mock_process):
            client = MCPClient(['test'])
            with pytest.raises(TransientError, match='closed connection'):
                client.call_tool('test')

        client.shutdown()

    def test_raises_on_not_running(self) -> None:
        """Test that calling on non-running client raises TransientError."""
        mock_process = Mock()
        mock_process.stdin = StringIO()
        mock_process.stdout = StringIO()
        mock_process.poll.return_value = None
        mock_process.pid = 12345

        with patch('subprocess.Popen', return_value=mock_process):
            client = MCPClient(['test'])

        # Simulate process being stopped
        client._process = None

        with pytest.raises(TransientError, match='not running'):
            client.call_tool('test')
