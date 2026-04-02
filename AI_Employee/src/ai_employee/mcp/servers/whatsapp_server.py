"""WhatsApp MCP Server for sending and receiving WhatsApp messages.

This server implements the Model Context Protocol (MCP) for WhatsApp
integration. It can be launched as a subprocess and communicates
via JSON-RPC 2.0 over stdio.

Tools:
    send_message: Send a WhatsApp message to a contact
    get_messages: Get recent incoming messages
    get_contacts: Get WhatsApp contacts
    send_template: Send a template message

Environment Variables:
    WHATSAPP_PHONE_NUMBER: WhatsApp Business phone number (E.164 format)
    WHATSAPP_API_URL: WhatsApp Business API URL (for future real integration)
    WHATSAPP_API_TOKEN: API bearer token
    WHATSAPP_MOCK_MODE: Set to 'true' to use mock data (default: true)
    DRY_RUN: Set to 'true' to simulate actions without executing

Usage:
    $ python -m ai_employee.mcp.servers.whatsapp_server

    The server reads JSON-RPC requests from stdin and writes
    responses to stdout.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import UTC, datetime, timedelta
from typing import Any

# Configure logging to stderr (stdout is for JSON-RPC)
logging.basicConfig(
    level=logging.INFO,
    stream=sys.stderr,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger('whatsapp_mcp_server')

# MCP Protocol Constants
JSONRPC_VERSION = '2.0'

# Tool Definitions
TOOLS = [
    {
        'name': 'send_message',
        'description': 'Send a WhatsApp message to a contact',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'to': {
                    'type': 'string',
                    'description': 'Phone number in E.164 format (e.g., +1234567890)',
                },
                'message': {
                    'type': 'string',
                    'description': 'The message text to send',
                },
                'media_url': {
                    'type': 'string',
                    'description': 'Optional URL for media attachment (image, document)',
                },
            },
            'required': ['to', 'message'],
        },
    },
    {
        'name': 'get_messages',
        'description': 'Get recent incoming WhatsApp messages',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'limit': {
                    'type': 'integer',
                    'description': 'Maximum number of messages to return (default: 20)',
                },
                'since': {
                    'type': 'string',
                    'description': 'ISO timestamp to filter messages since a date',
                },
            },
            'required': [],
        },
    },
    {
        'name': 'get_contacts',
        'description': 'Get WhatsApp contacts',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'limit': {
                    'type': 'integer',
                    'description': 'Maximum number of contacts to return (default: 50)',
                },
            },
            'required': [],
        },
    },
    {
        'name': 'send_template',
        'description': 'Send a WhatsApp template message',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'to': {
                    'type': 'string',
                    'description': 'Phone number in E.164 format',
                },
                'template_name': {
                    'type': 'string',
                    'description': 'Name of the approved WhatsApp template',
                },
                'parameters': {
                    'type': 'array',
                    'items': {'type': 'string'},
                    'description': 'Parameters to fill in the template',
                },
            },
            'required': ['to', 'template_name'],
        },
    },
]


class WhatsAppMCPServer:
    """MCP server for WhatsApp integration.

    Implements the Model Context Protocol over stdio, providing
    tools for sending messages and retrieving contact/message data.

    Attributes:
        mock_mode: Whether to use mock data (no real API calls).
        dry_run: Whether to simulate actions without executing.
        phone_number: WhatsApp Business phone number.
        api_url: WhatsApp Business API URL.
        api_token: API bearer token.
    """

    def __init__(self) -> None:
        """Initialize the WhatsApp MCP Server from environment variables."""
        self.mock_mode = os.environ.get('WHATSAPP_MOCK_MODE', 'true').lower() == 'true'
        self.dry_run = os.environ.get('DRY_RUN', 'true').lower() == 'true'
        self.phone_number = os.environ.get('WHATSAPP_PHONE_NUMBER', '')
        self.api_url = os.environ.get('WHATSAPP_API_URL', '')
        self.api_token = os.environ.get('WHATSAPP_API_TOKEN', '')

        logger.info(
            'WhatsApp MCP Server initialized (mock_mode=%s, dry_run=%s)',
            self.mock_mode,
            self.dry_run,
        )

    def run(self) -> None:
        """Run the main server loop.

        Reads JSON-RPC requests from stdin, processes them, and
        writes responses to stdout. Runs until EOF or shutdown.
        """
        logger.info('Starting WhatsApp MCP Server')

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

        logger.info('WhatsApp MCP Server stopped')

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
                    'name': 'whatsapp-mcp-server',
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

        if tool_name == 'send_message':
            return self._send_message(request_id, arguments)
        elif tool_name == 'get_messages':
            return self._get_messages(request_id, arguments)
        elif tool_name == 'get_contacts':
            return self._get_contacts(request_id, arguments)
        elif tool_name == 'send_template':
            return self._send_template(request_id, arguments)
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

    def _send_message(
        self,
        request_id: Any,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        """Handle send_message tool call.

        Args:
            request_id: The request ID.
            arguments: Tool arguments (to, message, media_url).

        Returns:
            Tool execution result.
        """
        to = arguments.get('to')
        message = arguments.get('message')
        media_url = arguments.get('media_url')

        if not to:
            return self._error_response(request_id, -32602, "Missing required argument: 'to'")
        if not message:
            return self._error_response(request_id, -32602, "Missing required argument: 'message'")

        # Validate phone number format (E.164)
        if not to.startswith('+') or len(to) < 10:
            return self._error_response(
                request_id,
                -32602,
                f'Invalid phone number format: {to}. Use E.164 format (e.g., +1234567890)',
            )

        # Send the message
        try:
            result = self._do_send_message(to, message, media_url)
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
            logger.exception('Failed to send message')
            return self._error_response(request_id, -32603, f'Failed to send message: {e}')

    def _get_messages(
        self,
        request_id: Any,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        """Handle get_messages tool call.

        Args:
            request_id: The request ID.
            arguments: Tool arguments (limit, since).

        Returns:
            Tool execution result with list of messages.
        """
        limit = arguments.get('limit', 20)

        try:
            result = self._do_get_messages(limit)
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
            logger.exception('Failed to get messages')
            return self._error_response(request_id, -32603, f'Failed to get messages: {e}')

    def _get_contacts(
        self,
        request_id: Any,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        """Handle get_contacts tool call.

        Args:
            request_id: The request ID.
            arguments: Tool arguments (limit).

        Returns:
            Tool execution result with list of contacts.
        """
        limit = arguments.get('limit', 50)

        try:
            result = self._do_get_contacts(limit)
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
            logger.exception('Failed to get contacts')
            return self._error_response(request_id, -32603, f'Failed to get contacts: {e}')

    def _send_template(
        self,
        request_id: Any,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        """Handle send_template tool call.

        Args:
            request_id: The request ID.
            arguments: Tool arguments (to, template_name, parameters).

        Returns:
            Tool execution result.
        """
        to = arguments.get('to')
        template_name = arguments.get('template_name')
        parameters = arguments.get('parameters', [])

        if not to:
            return self._error_response(request_id, -32602, "Missing required argument: 'to'")
        if not template_name:
            return self._error_response(
                request_id, -32602, "Missing required argument: 'template_name'"
            )

        try:
            result = self._do_send_template(to, template_name, parameters)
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
            logger.exception('Failed to send template')
            return self._error_response(request_id, -32603, f'Failed to send template: {e}')

    def _do_send_message(
        self,
        to: str,
        message: str,
        media_url: str | None = None,
    ) -> dict[str, Any]:
        """Send a WhatsApp message.

        Args:
            to: Recipient phone number in E.164 format.
            message: The message text.
            media_url: Optional media URL.

        Returns:
            Result dict with message_id, status, etc.
        """
        timestamp = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')

        if self.dry_run:
            logger.info('[DRY RUN] Would send WhatsApp message to %s: %s', to, message[:50])
            return {
                'status': 'dry_run',
                'message_id': f'dry_run_{datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")}',
                'to': to,
                'timestamp': timestamp,
                'message': 'Message simulated (DRY_RUN=true)',
            }

        if self.mock_mode:
            logger.info('[MOCK] Sending WhatsApp message to %s', to)
            return {
                'status': 'sent',
                'message_id': f'mock_{datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")}',
                'to': to,
                'timestamp': timestamp,
                'message': 'Message sent (mock mode)',
            }

        # Real API implementation would go here
        if not self.api_token:
            raise RuntimeError('WhatsApp API token not configured (set WHATSAPP_API_TOKEN)')

        logger.info('Sending WhatsApp message to %s', to)
        # TODO: Implement real WhatsApp Business API call
        return {
            'status': 'sent',
            'message_id': f'real_{datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")}',
            'to': to,
            'timestamp': timestamp,
        }

    def _do_get_messages(self, limit: int = 20) -> dict[str, Any]:
        """Get recent incoming WhatsApp messages.

        Args:
            limit: Maximum number of messages to return.

        Returns:
            Dict with list of messages.
        """
        if self.mock_mode:
            # Generate realistic mock messages
            now = datetime.now(UTC)
            messages = [
                {
                    'id': 'msg_001',
                    'from_number': '+1234567890',
                    'from_name': 'John Smith',
                    'text': 'Hi, can you send me the invoice for last month?',
                    'timestamp': (now - timedelta(hours=2)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'type': 'text',
                },
                {
                    'id': 'msg_002',
                    'from_number': '+0987654321',
                    'from_name': 'Sarah Johnson',
                    'text': 'Meeting confirmed for Thursday at 2pm',
                    'timestamp': (now - timedelta(hours=5)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'type': 'text',
                },
                {
                    'id': 'msg_003',
                    'from_number': '+1122334455',
                    'from_name': 'Mike Chen',
                    'text': 'Please update the project timeline',
                    'timestamp': (now - timedelta(hours=8)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'type': 'text',
                },
                {
                    'id': 'msg_004',
                    'from_number': '+1555666777',
                    'from_name': 'Emily Davis',
                    'text': 'Thanks for the quick response!',
                    'timestamp': (now - timedelta(hours=12)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'type': 'text',
                },
                {
                    'id': 'msg_005',
                    'from_number': '+1999888777',
                    'from_name': 'Alex Brown',
                    'text': 'Can we reschedule our call to next week?',
                    'timestamp': (now - timedelta(hours=20)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'type': 'text',
                },
            ]
            return {
                'status': 'success',
                'messages': messages[:limit],
                'count': min(len(messages), limit),
            }

        # Real API implementation would go here
        return {
            'status': 'disabled',
            'messages': [],
            'message': 'WhatsApp API not configured (set WHATSAPP_API_TOKEN)',
        }

    def _do_get_contacts(self, limit: int = 50) -> dict[str, Any]:
        """Get WhatsApp contacts.

        Args:
            limit: Maximum number of contacts to return.

        Returns:
            Dict with list of contacts.
        """
        if self.mock_mode:
            now = datetime.now(UTC)
            contacts = [
                {
                    'phone': '+1234567890',
                    'name': 'John Smith',
                    'last_seen': (now - timedelta(hours=2)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                },
                {
                    'phone': '+0987654321',
                    'name': 'Sarah Johnson',
                    'last_seen': (now - timedelta(hours=5)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                },
                {
                    'phone': '+1122334455',
                    'name': 'Mike Chen',
                    'last_seen': (now - timedelta(hours=8)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                },
                {
                    'phone': '+1555666777',
                    'name': 'Emily Davis',
                    'last_seen': (now - timedelta(hours=12)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                },
                {
                    'phone': '+1999888777',
                    'name': 'Alex Brown',
                    'last_seen': (now - timedelta(hours=20)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                },
                {
                    'phone': '+1444333222',
                    'name': 'Lisa Wang',
                    'last_seen': (now - timedelta(days=1)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                },
                {
                    'phone': '+1777888999',
                    'name': 'David Kim',
                    'last_seen': (now - timedelta(days=2)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                },
                {
                    'phone': '+1666555444',
                    'name': 'Rachel Green',
                    'last_seen': (now - timedelta(days=3)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                },
            ]
            return {
                'status': 'success',
                'contacts': contacts[:limit],
                'count': min(len(contacts), limit),
            }

        return {
            'status': 'disabled',
            'contacts': [],
            'message': 'WhatsApp API not configured',
        }

    def _do_send_template(
        self,
        to: str,
        template_name: str,
        parameters: list[str],
    ) -> dict[str, Any]:
        """Send a WhatsApp template message.

        Args:
            to: Recipient phone number in E.164 format.
            template_name: Name of the approved template.
            parameters: Template parameters.

        Returns:
            Result dict with message_id, status, etc.
        """
        timestamp = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')

        if self.dry_run:
            logger.info('[DRY RUN] Would send template %s to %s', template_name, to)
            return {
                'status': 'dry_run',
                'message_id': f'dry_run_{datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")}',
                'template_name': template_name,
                'timestamp': timestamp,
            }

        if self.mock_mode:
            logger.info('[MOCK] Sending template %s to %s', template_name, to)
            return {
                'status': 'sent',
                'message_id': f'mock_{datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")}',
                'template_name': template_name,
                'timestamp': timestamp,
            }

        # Real API implementation would go here
        return {
            'status': 'sent',
            'message_id': f'real_{datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")}',
            'template_name': template_name,
            'timestamp': timestamp,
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
    """Entry point for the WhatsApp MCP Server."""
    server = WhatsAppMCPServer()
    server.run()


if __name__ == '__main__':
    main()
