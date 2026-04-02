"""Browser MCP Server for web browsing capabilities.

This server implements the Model Context Protocol (MCP) for web
browsing capabilities. It can be launched as a subprocess and
communicates via JSON-RPC 2.0 over stdio.

Tools:
    navigate: Fetch and extract text from a web page
    search: Search the web (mocked for prototype)

Environment Variables:
    DRY_RUN: Set to 'true' to simulate requests without making network calls

Usage:
    $ python -m ai_employee.mcp.servers.browser_server

    The server reads JSON-RPC requests from stdin and writes
    responses to stdout.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from typing import Any

import requests

from ai_employee.utils.browser_safety import clean_html, extract_title, is_safe_url

# Configure logging to stderr (stdout is for JSON-RPC)
logging.basicConfig(
    level=logging.INFO,
    stream=sys.stderr,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger('browser_mcp_server')

# MCP Protocol Constants
JSONRPC_VERSION = '2.0'

# HTTP settings
DEFAULT_TIMEOUT = 10
DEFAULT_USER_AGENT = 'AI-Employee-Browser/0.1.0 (Research Bot)'

# Tool Definitions
TOOLS = [
    {
        'name': 'navigate',
        'description': 'Fetch a web page and extract its text content',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'url': {
                    'type': 'string',
                    'description': 'The URL to navigate to (must be HTTP or HTTPS)',
                },
                'max_length': {
                    'type': 'integer',
                    'description': 'Maximum length of text to return (default 2000)',
                },
            },
            'required': ['url'],
        },
    },
    {
        'name': 'search',
        'description': 'Search the web for information (mocked for prototype)',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'query': {
                    'type': 'string',
                    'description': 'The search query',
                },
                'num_results': {
                    'type': 'integer',
                    'description': 'Number of results to return (default 5)',
                },
            },
            'required': ['query'],
        },
    },
]


class BrowserMCPServer:
    """MCP server for web browsing capabilities.

    Implements the Model Context Protocol over stdio, providing
    'navigate' and 'search' tools for web access.

    Attributes:
        dry_run: Whether to simulate requests without making network calls.
        timeout: HTTP request timeout in seconds.
        user_agent: User-Agent header for HTTP requests.
    """

    def __init__(self) -> None:
        """Initialize the Browser MCP Server from environment variables."""
        self.dry_run = os.environ.get('DRY_RUN', 'true').lower() == 'true'
        self.timeout = int(os.environ.get('BROWSER_TIMEOUT', DEFAULT_TIMEOUT))
        self.user_agent = os.environ.get('BROWSER_USER_AGENT', DEFAULT_USER_AGENT)

        logger.info(
            'Browser MCP Server initialized (dry_run=%s, timeout=%s)',
            self.dry_run,
            self.timeout,
        )

    def run(self) -> None:
        """Run the main server loop.

        Reads JSON-RPC requests from stdin, processes them, and
        writes responses to stdout. Runs until EOF or shutdown.
        """
        logger.info('Starting Browser MCP Server')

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

            # Write response and flush
            print(json.dumps(response), flush=True)
            sys.stdout.flush()

        logger.info('Browser MCP Server stopped')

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
            params: Initialize parameters (protocolVersion, capabilities, clientInfo).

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
                    'name': 'browser-mcp-server',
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

        if tool_name == 'navigate':
            return self._navigate(request_id, arguments)
        elif tool_name == 'search':
            return self._search(request_id, arguments)
        else:
            return self._error_response(request_id, -32601, f'Tool not found: {tool_name}')

    def _navigate(self, request_id: Any, arguments: dict[str, Any]) -> dict[str, Any]:
        """Handle navigate tool call.

        Args:
            request_id: The request ID.
            arguments: Tool arguments (url, max_length).

        Returns:
            Page content result or error.
        """
        url = arguments.get('url')
        max_length = arguments.get('max_length', 2000)

        if not url:
            return self._error_response(request_id, -32602, "Missing required argument: 'url'")

        # Check URL safety
        if not is_safe_url(url):
            logger.warning('Blocked unsafe URL: %s', url)
            return {
                'jsonrpc': JSONRPC_VERSION,
                'result': {
                    'content': [
                        {
                            'type': 'text',
                            'text': json.dumps(
                                {
                                    'status': 'blocked',
                                    'url': url,
                                    'error': 'URL is not safe (private network, localhost, or disallowed scheme)',
                                }
                            ),
                        },
                    ],
                },
                'id': request_id,
            }

        # Handle dry run
        if self.dry_run:
            logger.info('[DRY RUN] Would navigate to: %s', url)
            return {
                'jsonrpc': JSONRPC_VERSION,
                'result': {
                    'content': [
                        {
                            'type': 'text',
                            'text': json.dumps(
                                {
                                    'status': 'dry_run',
                                    'url': url,
                                    'message': 'Navigation simulated (DRY_RUN=true)',
                                }
                            ),
                        },
                    ],
                },
                'id': request_id,
            }

        # Make actual request
        try:
            response = requests.get(
                url,
                timeout=self.timeout,
                headers={'User-Agent': self.user_agent},
                allow_redirects=True,
            )
            response.raise_for_status()

            # Extract content
            html = response.text
            title = extract_title(html)
            text = clean_html(html, max_length=max_length)

            logger.info('Successfully fetched %s (%d bytes, title: %s)', url, len(html), title)

            return {
                'jsonrpc': JSONRPC_VERSION,
                'result': {
                    'content': [
                        {
                            'type': 'text',
                            'text': json.dumps(
                                {
                                    'status': 'success',
                                    'url': url,
                                    'title': title,
                                    'content': text,
                                    'content_length': len(text),
                                }
                            ),
                        },
                    ],
                },
                'id': request_id,
            }

        except requests.Timeout:
            logger.warning('Request timed out for %s', url)
            return self._error_response(
                request_id, -32603, f'Request timed out after {self.timeout}s'
            )
        except requests.RequestException as e:
            logger.warning('Request failed for %s: %s', url, e)
            return self._error_response(request_id, -32603, f'Request failed: {e}')
        except Exception as e:
            logger.exception('Unexpected error fetching %s', url)
            return self._error_response(request_id, -32603, f'Unexpected error: {e}')

    def _search(self, request_id: Any, arguments: dict[str, Any]) -> dict[str, Any]:
        """Handle search tool call (mocked for prototype).

        Args:
            request_id: The request ID.
            arguments: Tool arguments (query, num_results).

        Returns:
            Mocked search results.
        """
        query = arguments.get('query')
        num_results = arguments.get('num_results', 5)

        if not query:
            return self._error_response(request_id, -32602, "Missing required argument: 'query'")

        logger.info('Search query: %s (num_results=%d)', query, num_results)

        # Mock search results for prototype
        mock_results = [
            {
                'title': f'Result {i + 1} for "{query}"',
                'snippet': f'This is a simulated search result snippet for query: {query}. '
                f'In a real implementation, this would return actual search results.',
                'url': f'https://example.com/result/{i + 1}',
            }
            for i in range(min(num_results, 5))
        ]

        return {
            'jsonrpc': JSONRPC_VERSION,
            'result': {
                'content': [
                    {
                        'type': 'text',
                        'text': json.dumps(
                            {
                                'status': 'success',
                                'query': query,
                                'results': mock_results,
                                'note': 'Mock results - search not implemented in prototype',
                            }
                        ),
                    },
                ],
            },
            'id': request_id,
        }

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
    """Entry point for the Browser MCP Server."""
    server = BrowserMCPServer()
    server.run()


if __name__ == '__main__':
    main()
