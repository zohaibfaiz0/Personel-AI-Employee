"""MCP servers package for AI Employee external integrations.

This package provides MCP-compatible servers that can be launched
as subprocesses and communicate via JSON-RPC 2.0 over stdio.

Servers:
    email_server: Send emails via SMTP/Gmail API
    linkedin_server: Post updates to LinkedIn
"""

from ai_employee.mcp.servers.email_server import EmailMCPServer
from ai_employee.mcp.servers.linkedin_server import LinkedInMCPServer

__all__ = [
    'EmailMCPServer',
    'LinkedInMCPServer',
]
