"""MCP Client for communicating with local MCP servers via stdio.

This module provides a client for launching MCP servers as subprocesses
and communicating with them using JSON-RPC 2.0 over stdin/stdout.

Example:
    >>> from ai_employee.mcp.client import MCPClient
    >>> client = MCPClient(['python', '-m', 'my_mcp_server'])
    >>> result = client.call_tool('echo', {'message': 'hello'})
    >>> client.shutdown()
"""

from __future__ import annotations

import logging
import subprocess
import threading
from typing import Any

from ai_employee.exceptions import ActionError, TransientError
from ai_employee.mcp.protocol import (
    JSONRPCRequest,
    JSONRPCResponse,
    create_request,
    parse_response,
)

logger = logging.getLogger(__name__)

# Default timeout for tool calls in seconds
DEFAULT_TIMEOUT = 10.0

# MCP protocol method names
METHOD_INITIALIZE = 'initialize'
METHOD_LIST_TOOLS = 'tools/list'
METHOD_CALL_TOOL = 'tools/call'
METHOD_SHUTDOWN = 'shutdown'


class MCPClient:
    """Client for communicating with MCP servers via stdio.

    This client launches an MCP server as a subprocess and communicates
    with it using JSON-RPC 2.0 over stdin/stdout.

    Attributes:
        command: The command used to launch the MCP server.
        timeout: Default timeout for tool calls in seconds.
    """

    def __init__(
        self,
        command: list[str],
        timeout: float = DEFAULT_TIMEOUT,
        env: dict[str, str] | None = None,
    ) -> None:
        """Initialize and start the MCP server subprocess.

        Args:
            command: The command to launch the MCP server (e.g., ['python', '-m', 'server']).
            timeout: Default timeout for tool calls in seconds.
            env: Optional environment variables to pass to the subprocess.

        Raises:
            ConfigurationError: If the server fails to start.
        """
        self.command = command
        self.timeout = timeout
        self._process: subprocess.Popen | None = None
        self._lock = threading.Lock()
        self._env = env

        self._start_server()

    def _start_server(self) -> None:
        """Start the MCP server subprocess.

        Raises:
            ConfigurationError: If the server fails to start.
        """
        logger.info(f'Starting MCP server: {" ".join(self.command)}')

        try:
            self._process = subprocess.Popen(
                self.command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,  # Line buffered
                env=self._env,
            )
        except FileNotFoundError as e:
            raise TransientError(f'MCP server command not found: {self.command[0]}') from e
        except Exception as e:
            raise TransientError(f'Failed to start MCP server: {e}') from e

        logger.debug(f'MCP server started with PID: {self._process.pid}')

    def _send_request(self, request: JSONRPCRequest) -> JSONRPCResponse:
        """Send a JSON-RPC request and receive the response.

        Args:
            request: The JSON-RPC request to send.

        Returns:
            The JSON-RPC response.

        Raises:
            ActionError: If the server returns an error.
            TransientError: If communication fails or times out.
        """
        if self._process is None:
            raise TransientError('MCP server not running')

        if self._process.stdin is None or self._process.stdout is None:
            raise TransientError('MCP server pipes not available')

        with self._lock:
            try:
                # Write request to stdin
                json_str = request.to_json()
                logger.debug(f'Sending request: {json_str}')
                self._process.stdin.write(json_str + '\n')
                self._process.stdin.flush()

                # Read response from stdout
                response_line = self._process.stdout.readline()
                if not response_line:
                    raise TransientError('MCP server closed connection')

                logger.debug(f'Received response: {response_line.strip()}')
                return parse_response(response_line.strip())

            except TransientError:
                raise
            except Exception as e:
                raise TransientError(f'Communication error: {e}') from e

    def initialize(self) -> dict[str, Any]:
        """Initialize the MCP connection.

        Returns:
            Server capabilities and information.

        Raises:
            ActionError: If initialization fails.
        """
        request = create_request(
            METHOD_INITIALIZE,
            params={
                'protocolVersion': '2024-11-05',
                'capabilities': {},
                'clientInfo': {'name': 'ai-employee', 'version': '0.1.0'},
            },
        )

        response = self._send_request(request)

        if not response.is_success:
            raise ActionError(f'Initialization failed: {response.error}')

        return response.result or {}

    def list_tools(self) -> list[dict[str, Any]]:
        """List available tools from the MCP server.

        Returns:
            List of tool definitions.

        Raises:
            ActionError: If the request fails.
        """
        request = create_request(METHOD_LIST_TOOLS)
        response = self._send_request(request)

        if not response.is_success:
            raise ActionError(f'Failed to list tools: {response.error}')

        result = response.result or {}
        return result.get('tools', [])

    def call_tool(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Call a tool on the MCP server.

        Args:
            name: The name of the tool to call.
            arguments: Arguments to pass to the tool.
            timeout: Optional timeout override for this call.

        Returns:
            The tool's result as a dictionary.

        Raises:
            ActionError: If the tool call fails or returns an error.
            TransientError: If communication fails or times out.
        """
        params = {
            'name': name,
            'arguments': arguments or {},
        }

        request = create_request(METHOD_CALL_TOOL, params=params)
        response = self._send_request(request)

        if not response.is_success:
            error_msg = response.error.message if response.error else 'Unknown error'
            error_code = response.error.code if response.error else 0
            raise ActionError(f'Tool "{name}" failed (code {error_code}): {error_msg}')

        # MCP tools return content as a list of content items
        result = response.result or {}

        # Extract text content if present
        content = result.get('content', [])
        if content and len(content) == 1 and content[0].get('type') == 'text':
            return {'text': content[0].get('text', '')}

        return result

    def shutdown(self) -> None:
        """Shutdown the MCP server gracefully.

        Sends a shutdown request and terminates the subprocess.
        """
        if self._process is None:
            return

        logger.info('Shutting down MCP server')

        try:
            # Try graceful shutdown
            request = create_request(METHOD_SHUTDOWN)
            self._send_request(request)
        except Exception:
            logger.debug('Graceful shutdown failed, terminating process')

        finally:
            if self._process:
                self._process.terminate()
                try:
                    self._process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self._process.kill()
                self._process = None

            logger.info('MCP server shutdown complete')

    def is_alive(self) -> bool:
        """Check if the MCP server process is running.

        Returns:
            True if the process is running, False otherwise.
        """
        if self._process is None:
            return False
        return self._process.poll() is None

    def __enter__(self) -> MCPClient:
        """Context manager entry.

        Returns:
            The MCPClient instance.
        """
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit - ensures cleanup.

        Args:
            exc_type: Exception type if an exception occurred.
            exc_val: Exception value if an exception occurred.
            exc_tb: Exception traceback if an exception occurred.
        """
        self.shutdown()

    def __repr__(self) -> str:
        """String representation of the client.

        Returns:
            A string representation including the command and process status.
        """
        status = 'running' if self.is_alive() else 'stopped'
        return f'MCPClient(command={self.command!r}, status={status})'
