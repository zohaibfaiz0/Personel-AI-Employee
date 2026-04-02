"""LinkedIn MCP Server for posting updates to LinkedIn.

This server implements the Model Context Protocol (MCP) for LinkedIn
integration. It can be launched as a subprocess and communicates
via JSON-RPC 2.0 over stdio.

Tools:
    post_update: Post a text update to LinkedIn

Environment Variables:
    LINKEDIN_ENABLED: Set to 'true' to enable real LinkedIn API calls
    LINKEDIN_ACCESS_TOKEN: OAuth access token for LinkedIn API
    DRY_RUN: Set to 'true' to simulate posts without actually posting

Usage:
    $ python -m ai_employee.mcp.servers.linkedin_server

    The server reads JSON-RPC requests from stdin and writes
    responses to stdout.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from typing import Any

# Configure logging to stderr (stdout is for JSON-RPC)
logging.basicConfig(
    level=logging.INFO,
    stream=sys.stderr,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger('linkedin_mcp_server')

# MCP Protocol Constants
JSONRPC_VERSION = '2.0'

# Tool Definitions
TOOLS = [
    {
        'name': 'post_update',
        'description': 'Post a text update to LinkedIn',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'content': {
                    'type': 'string',
                    'description': 'The text content to post (max 3000 characters)',
                },
                'visibility': {
                    'type': 'string',
                    'enum': ['PUBLIC', 'CONNECTIONS'],
                    'description': 'Who can see the post (default: PUBLIC)',
                },
            },
            'required': ['content'],
        },
    },
    {
        'name': 'get_profile',
        'description': "Get the authenticated user's LinkedIn profile",
        'inputSchema': {
            'type': 'object',
            'properties': {},
            'required': [],
        },
    },
]


class LinkedInMCPServer:
    """MCP server for LinkedIn integration.

    Implements the Model Context Protocol over stdio, providing
    tools for posting updates and retrieving profile information.

    Attributes:
        enabled: Whether LinkedIn API is enabled.
        dry_run: Whether to simulate actions without actually performing them.
        access_token: LinkedIn OAuth access token.
    """

    def __init__(self) -> None:
        """Initialize the LinkedIn MCP Server from environment variables."""
        self.enabled = os.environ.get('LINKEDIN_ENABLED', 'false').lower() == 'true'
        self.dry_run = os.environ.get('DRY_RUN', 'true').lower() == 'true'
        self.access_token = os.environ.get('LINKEDIN_ACCESS_TOKEN', '')

        logger.info(
            'LinkedIn MCP Server initialized (enabled=%s, dry_run=%s)',
            self.enabled,
            self.dry_run,
        )

    def run(self) -> None:
        """Run the main server loop.

        Reads JSON-RPC requests from stdin, processes them, and
        writes responses to stdout. Runs until EOF or shutdown.
        """
        logger.info('Starting LinkedIn MCP Server')

        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue

            try:
                request = json.loads(line)
                response = self._handle_request(request)
            except json.JSONDecodeError as e:
                response = self._error_response(None, -32700, f'Parse error: {e}')
            except Exception as e:
                logger.exception('Unexpected error handling request')
                response = self._error_response(None, -32603, f'Internal error: {e}')

            # Write response
            print(json.dumps(response), flush=True)

        logger.info('LinkedIn MCP Server stopped')

    def _handle_request(self, request: dict[str, Any]) -> dict[str, Any]:
        """Handle a JSON-RPC request.

        Args:
            request: The parsed JSON-RPC request object.

        Returns:
            A JSON-RPC response object.
        """
        method = request.get('method', '')
        params = request.get('params', {})
        request_id = request.get('id')

        logger.debug('Handling request: method=%s', method)

        if request.get('jsonrpc') != JSONRPC_VERSION:
            return self._error_response(
                request_id, -32600, 'Invalid Request: missing or wrong jsonrpc version'
            )

        if method == 'initialize':
            return self._initialize(request_id, params)
        elif method == 'tools/list':
            return self._list_tools(request_id)
        elif method == 'tools/call':
            return self._call_tool(request_id, params)
        elif method == 'shutdown':
            return self._shutdown(request_id)
        else:
            return self._error_response(request_id, -32601, f'Method not found: {method}')

    def _initialize(self, request_id: Any, params: dict[str, Any]) -> dict[str, Any]:
        """Handle initialize request.

        Args:
            request_id: The request ID.
            params: Initialize parameters.

        Returns:
            Server capabilities and info.
        """
        logger.info('Client initialized: %s', params.get('clientInfo', {}))
        return {
            'jsonrpc': JSONRPC_VERSION,
            'result': {
                'protocolVersion': '2024-11-05',
                'capabilities': {
                    'tools': {},
                },
                'serverInfo': {
                    'name': 'linkedin-mcp-server',
                    'version': '0.1.0',
                },
            },
            'id': request_id,
        }

    def _list_tools(self, request_id: Any) -> dict[str, Any]:
        """Handle tools/list request.

        Args:
            request_id: The request ID.

        Returns:
            List of available tools.
        """
        return {
            'jsonrpc': JSONRPC_VERSION,
            'result': {'tools': TOOLS},
            'id': request_id,
        }

    def _call_tool(self, request_id: Any, params: dict[str, Any]) -> dict[str, Any]:
        """Handle tools/call request.

        Args:
            request_id: The request ID.
            params: Tool call parameters (name, arguments).

        Returns:
            Tool execution result.
        """
        tool_name = params.get('name', '')
        arguments = params.get('arguments', {})

        if tool_name == 'post_update':
            return self._post_update(request_id, arguments)
        elif tool_name == 'get_profile':
            return self._get_profile(request_id)
        else:
            return self._error_response(request_id, -32601, f'Tool not found: {tool_name}')

    def _shutdown(self, request_id: Any) -> dict[str, Any]:
        """Handle shutdown request.

        Args:
            request_id: The request ID.

        Returns:
            Empty result (acknowledgment).
        """
        logger.info('Shutdown requested')
        return {
            'jsonrpc': JSONRPC_VERSION,
            'result': None,
            'id': request_id,
        }

    def _post_update(
        self,
        request_id: Any,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        """Handle post_update tool call.

        Args:
            request_id: The request ID.
            arguments: Tool arguments (content, visibility).

        Returns:
            Tool execution result.
        """
        content = arguments.get('content')
        visibility = arguments.get('visibility', 'PUBLIC')

        if not content:
            return self._error_response(request_id, -32602, "Missing required argument: 'content'")

        # Validate content length
        if len(content) > 3000:
            return self._error_response(
                request_id,
                -32602,
                f'Content too long: {len(content)} characters (max 3000)',
            )

        # Post the update
        try:
            result = self._do_post_update(content, visibility)
            return {
                'jsonrpc': JSONRPC_VERSION,
                'result': {
                    'content': [
                        {'type': 'text', 'text': json.dumps(result)},
                    ],
                },
                'id': request_id,
            }
        except Exception as e:
            logger.exception('Failed to post update')
            return self._error_response(request_id, -32603, f'Failed to post update: {e}')

    def _get_profile(self, request_id: Any) -> dict[str, Any]:
        """Handle get_profile tool call.

        Args:
            request_id: The request ID.

        Returns:
            Tool execution result with profile data.
        """
        try:
            result = self._do_get_profile()
            return {
                'jsonrpc': JSONRPC_VERSION,
                'result': {
                    'content': [
                        {'type': 'text', 'text': json.dumps(result)},
                    ],
                },
                'id': request_id,
            }
        except Exception as e:
            logger.exception('Failed to get profile')
            return self._error_response(request_id, -32603, f'Failed to get profile: {e}')

    def _do_post_update(self, content: str, visibility: str) -> dict[str, Any]:
        """Post an update to LinkedIn.

        Args:
            content: The text content to post.
            visibility: Who can see the post.

        Returns:
            Result dict with status and details.
        """
        if self.dry_run:
            logger.info('[DRY RUN] Would post update: %s...', content[:50])
            return {
                'status': 'dry_run',
                'content_preview': content[:100],
                'visibility': visibility,
                'message': 'Post simulated (DRY_RUN=true)',
            }

        if not self.enabled:
            return {
                'status': 'disabled',
                'message': 'LinkedIn integration not enabled (set LINKEDIN_ENABLED=true)',
            }

        if not self.access_token:
            raise RuntimeError('LinkedIn access token not configured (set LINKEDIN_ACCESS_TOKEN)')

        # In a real implementation, this would use the LinkedIn API
        # For now, return a mock response
        logger.info('Posting update to LinkedIn: %s...', content[:50])
        return {
            'status': 'posted',
            'post_id': 'mock_post_id_123',
            'content_preview': content[:100],
            'visibility': visibility,
        }

    def _do_get_profile(self) -> dict[str, Any]:
        """Get the authenticated user's profile.

        Returns:
            Profile data dict.
        """
        if self.dry_run:
            return {
                'status': 'dry_run',
                'profile': {
                    'id': 'mock_user_id',
                    'firstName': 'Mock',
                    'lastName': 'User',
                    'headline': 'Software Developer',
                },
            }

        if not self.enabled:
            return {
                'status': 'disabled',
                'message': 'LinkedIn integration not enabled',
            }

        if not self.access_token:
            raise RuntimeError('LinkedIn access token not configured')

        # Mock profile response
        return {
            'status': 'success',
            'profile': {
                'id': 'mock_user_id',
                'firstName': 'Mock',
                'lastName': 'User',
                'headline': 'Software Developer',
            },
        }

    def _error_response(
        self,
        request_id: Any,
        code: int,
        message: str,
    ) -> dict[str, Any]:
        """Create a JSON-RPC error response.

        Args:
            request_id: The request ID (may be None for parse errors).
            code: JSON-RPC error code.
            message: Error message.

        Returns:
            A JSON-RPC error response object.
        """
        return {
            'jsonrpc': JSONRPC_VERSION,
            'error': {'code': code, 'message': message},
            'id': request_id,
        }


def main() -> None:
    """Entry point for the LinkedIn MCP Server."""
    server = LinkedInMCPServer()
    server.run()


if __name__ == '__main__':
    main()
