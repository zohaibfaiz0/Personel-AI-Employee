"""Email MCP Server for sending emails via SMTP or Gmail API.

This server implements the Model Context Protocol (MCP) for email
sending capabilities. It can be launched as a subprocess and
communicates via JSON-RPC 2.0 over stdio.

Tools:
    send_email: Send an email to one or more recipients

Environment Variables:
    GMAIL_ENABLED: Set to 'true' to use Gmail API (requires OAuth)
    DRY_RUN: Set to 'true' to simulate sends without actually sending
    SMTP_HOST: SMTP server hostname (default: localhost)
    SMTP_PORT: SMTP server port (default: 25)
    SMTP_USER: SMTP authentication username
    SMTP_PASSWORD: SMTP authentication password

Usage:
    $ python -m ai_employee.mcp.servers.email_server

    The server reads JSON-RPC requests from stdin and writes
    responses to stdout.
"""

from __future__ import annotations

import json
import logging
import os
import smtplib
import sys
from email.mime.text import MIMEText
from typing import Any

# Configure logging to stderr (stdout is for JSON-RPC)
logging.basicConfig(
    level=logging.INFO,
    stream=sys.stderr,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger('email_mcp_server')

# MCP Protocol Constants
JSONRPC_VERSION = '2.0'

# Tool Definitions
TOOLS = [
    {
        'name': 'send_email',
        'description': 'Send an email to one or more recipients',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'to': {
                    'type': 'string',
                    'description': 'Recipient email address(es), comma-separated',
                },
                'subject': {
                    'type': 'string',
                    'description': 'Email subject line',
                },
                'body': {
                    'type': 'string',
                    'description': 'Email body content (plain text)',
                },
                'cc': {
                    'type': 'string',
                    'description': 'CC recipients, comma-separated (optional)',
                },
            },
            'required': ['to', 'subject', 'body'],
        },
    },
]


class EmailMCPServer:
    """MCP server for email sending capabilities.

    Implements the Model Context Protocol over stdio, providing
    a 'send_email' tool that can use SMTP or Gmail API.

    Attributes:
        gmail_enabled: Whether Gmail API is enabled.
        dry_run: Whether to simulate sends without actually sending.
        smtp_host: SMTP server hostname.
        smtp_port: SMTP server port.
        smtp_user: SMTP authentication username.
        smtp_password: SMTP authentication password.
    """

    def __init__(self) -> None:
        """Initialize the Email MCP Server from environment variables."""
        self.gmail_enabled = os.environ.get('GMAIL_ENABLED', 'false').lower() == 'true'
        self.dry_run = os.environ.get('DRY_RUN', 'true').lower() == 'true'
        self.smtp_host = os.environ.get('SMTP_HOST', 'localhost')
        self.smtp_port = int(os.environ.get('SMTP_PORT', '25'))
        self.smtp_user = os.environ.get('SMTP_USER', '')
        self.smtp_password = os.environ.get('SMTP_PASSWORD', '')

        logger.info(
            'Email MCP Server initialized (gmail=%s, dry_run=%s)',
            self.gmail_enabled,
            self.dry_run,
        )

    def run(self) -> None:
        """Run the main server loop.

        Reads JSON-RPC requests from stdin, processes them, and
        writes responses to stdout. Runs until EOF or shutdown.
        """
        logger.info('Starting Email MCP Server')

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

        logger.info('Email MCP Server stopped')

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
                    'name': 'email-mcp-server',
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

        if tool_name != 'send_email':
            return self._error_response(request_id, -32601, f'Tool not found: {tool_name}')

        # Validate required arguments
        to = arguments.get('to')
        subject = arguments.get('subject')
        body = arguments.get('body')

        if not to:
            return self._error_response(request_id, -32602, "Missing required argument: 'to'")
        if not subject:
            return self._error_response(request_id, -32602, "Missing required argument: 'subject'")
        if not body:
            return self._error_response(request_id, -32602, "Missing required argument: 'body'")

        # Send the email
        try:
            result = self._send_email(
                to=to,
                subject=subject,
                body=body,
                cc=arguments.get('cc'),
            )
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
            logger.exception('Failed to send email')
            return self._error_response(request_id, -32603, f'Failed to send email: {e}')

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

    def _send_email(
        self,
        to: str,
        subject: str,
        body: str,
        cc: str | None = None,
    ) -> dict[str, Any]:
        """Send an email via SMTP or Gmail API.

        Args:
            to: Recipient email address(es), comma-separated.
            subject: Email subject line.
            body: Email body content.
            cc: Optional CC recipients.

        Returns:
            Result dict with status and details.
        """
        if self.dry_run:
            logger.info('[DRY RUN] Would send email to: %s', to)
            return {
                'status': 'dry_run',
                'to': to,
                'subject': subject,
                'message': 'Email simulated (DRY_RUN=true)',
            }

        if self.gmail_enabled:
            return self._send_via_gmail(to, subject, body, cc)
        else:
            return self._send_via_smtp(to, subject, body, cc)

    def _send_via_smtp(
        self,
        to: str,
        subject: str,
        body: str,
        cc: str | None = None,
    ) -> dict[str, Any]:
        """Send email via SMTP.

        Args:
            to: Recipient email address(es).
            subject: Email subject line.
            body: Email body content.
            cc: Optional CC recipients.

        Returns:
            Result dict with status.
        """
        msg = MIMEText(body)
        msg['Subject'] = subject
        msg['To'] = to
        if cc:
            msg['Cc'] = cc

        # Connect and send
        with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
            if self.smtp_user and self.smtp_password:
                server.starttls()
                server.login(self.smtp_user, self.smtp_password)

            recipients = [addr.strip() for addr in to.split(',')]
            if cc:
                recipients.extend(addr.strip() for addr in cc.split(','))

            server.sendmail(
                self.smtp_user or 'noreply@localhost',
                recipients,
                msg.as_string(),
            )

        logger.info('Email sent via SMTP to: %s', to)
        return {
            'status': 'sent',
            'to': to,
            'subject': subject,
            'method': 'smtp',
        }

    def _send_via_gmail(
        self,
        to: str,
        subject: str,
        body: str,
        cc: str | None = None,
    ) -> dict[str, Any]:
        """Send email via Gmail API.

        Args:
            to: Recipient email address(es).
            subject: Email subject line.
            body: Email body content.
            cc: Optional CC recipients.

        Returns:
            Result dict with status.

        Raises:
            RuntimeError: If Gmail API is not available or credentials not configured.
        """
        import base64
        from pathlib import Path

        try:
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build
        except ImportError as e:
            raise RuntimeError(
                'Google API libraries not installed. '
                'Install with: uv add google-api-python-client google-auth-oauthlib'
            ) from e

        # Get credentials from environment variables
        client_id = os.environ.get('GMAIL_CLIENT_ID')
        client_secret = os.environ.get('GMAIL_CLIENT_SECRET')
        refresh_token = os.environ.get('GMAIL_REFRESH_TOKEN')

        if not all([client_id, client_secret, refresh_token]):
            raise RuntimeError(
                'Gmail credentials not configured. Set GMAIL_CLIENT_ID, '
                'GMAIL_CLIENT_SECRET, and GMAIL_REFRESH_TOKEN in .env'
            )

        # Create credentials from refresh token
        try:
            creds = Credentials(
                token=None,
                refresh_token=refresh_token,
                token_uri='https://oauth2.googleapis.com/token',
                client_id=client_id,
                client_secret=client_secret,
                scopes=['https://www.googleapis.com/auth/gmail.modify'],
            )
            # Refresh to get a valid access token
            from google.auth.transport.requests import Request
            creds.refresh(Request())
        except Exception as e:
            raise RuntimeError(f'Failed to create Gmail credentials: {e}') from e

        # Build Gmail service
        try:
            service = build('gmail', 'v1', credentials=creds)
        except Exception as e:
            raise RuntimeError(f'Failed to build Gmail service: {e}') from e

        # Create message
        msg = MIMEText(body)
        msg['to'] = to
        msg['subject'] = subject
        if cc:
            msg['cc'] = cc

        # Encode and send
        try:
            raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
            result = service.users().messages().send(userId='me', body={'raw': raw}).execute()
        except Exception as e:
            raise RuntimeError(f'Failed to send email via Gmail API: {e}') from e

        logger.info('Email sent via Gmail API to: %s', to)
        return {
            'status': 'sent',
            'to': to,
            'subject': subject,
            'method': 'gmail_api',
            'message_id': result.get('id', ''),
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
    """Entry point for the Email MCP Server."""
    server = EmailMCPServer()
    server.run()


if __name__ == '__main__':
    main()
