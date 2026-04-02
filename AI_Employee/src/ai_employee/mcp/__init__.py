"""MCP (Model Context Protocol) infrastructure for AI Employee.

This package provides a lightweight client for communicating with
MCP servers via stdio (subprocess-based JSON-RPC 2.0).

Modules:
    protocol: JSON-RPC 2.0 request/response models and helpers.
    client: MCPClient for subprocess-based tool execution.
"""

from ai_employee.mcp.client import MCPClient
from ai_employee.mcp.protocol import (
    JSONRPCError,
    JSONRPCRequest,
    JSONRPCResponse,
    create_request,
    parse_response,
)

__all__ = [
    'JSONRPCError',
    'JSONRPCRequest',
    'JSONRPCResponse',
    'MCPClient',
    'create_request',
    'parse_response',
]
