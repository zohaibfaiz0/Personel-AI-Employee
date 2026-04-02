"""JSON-RPC 2.0 protocol models for MCP communication.

This module implements the core JSON-RPC 2.0 specification used by
Model Context Protocol (MCP) servers. All models are dataclasses for
immutability and type safety.

Reference: https://www.jsonrpc.org/specification

Example:
    >>> from ai_employee.mcp.protocol import create_request, parse_response
    >>> request = create_request('tools/call', {'name': 'echo', 'args': {'msg': 'hi'}})
    >>> response = parse_response('{"jsonrpc": "2.0", "result": {"data": "hi"}, "id": 1}')
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from typing import Any

# JSON-RPC version constant
JSONRPC_VERSION = '2.0'


@dataclass
class JSONRPCRequest:
    """JSON-RPC 2.0 Request object.

    Attributes:
        method: The name of the method to be invoked.
        params: A Structured value that holds the parameter values to be used
            during the invocation of the method. May be omitted.
        id: A value established by the Client that MUST contain a String,
            Number, or Null value if included. If not included, it's assumed
            to be a notification.
    """

    method: str
    params: dict[str, Any] | list[Any] | None = None
    id: str | int | None = None
    jsonrpc: str = field(default=JSONRPC_VERSION, init=False)

    def to_json(self) -> str:
        """Serialize the request to a JSON string.

        Returns:
            JSON string representation of the request.

        Example:
            >>> req = JSONRPCRequest(method='test', params={'a': 1}, id=1)
            >>> req.to_json()
            '{"jsonrpc": "2.0", "method": "test", "params": {"a": 1}, "id": 1}'
        """
        data: dict[str, Any] = {
            'jsonrpc': self.jsonrpc,
            'method': self.method,
        }
        if self.params is not None:
            data['params'] = self.params
        if self.id is not None:
            data['id'] = self.id
        return json.dumps(data)


@dataclass
class JSONRPCError:
    """JSON-RPC 2.0 Error object.

    When a rpc call encounters an error, the Response Object MUST contain
    the error member with a value that is an Error Object.

    Attributes:
        code: A Number that indicates the error type that occurred.
        message: A String providing a short description of the error.
        data: A Primitive or Structured value that contains additional
            information about the error. May be omitted.
    """

    code: int
    message: str
    data: Any = None

    # Standard JSON-RPC error codes
    PARSE_ERROR = -32700
    INVALID_REQUEST = -32600
    METHOD_NOT_FOUND = -32601
    INVALID_PARAMS = -32602
    INTERNAL_ERROR = -32603

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> JSONRPCError:
        """Create an Error object from a dictionary.

        Args:
            data: Dictionary containing 'code', 'message', and optionally 'data'.

        Returns:
            A JSONRPCError instance.

        Example:
            >>> err = JSONRPCError.from_dict({'code': -32600, 'message': 'Invalid Request'})
            >>> err.code
            -32600
        """
        return cls(
            code=data['code'],
            message=data['message'],
            data=data.get('data'),
        )


@dataclass
class JSONRPCResponse:
    """JSON-RPC 2.0 Response object.

    When a rpc call is made, the Server MUST reply with a Response.
    The Response is expressed as a single JSON Object.

    Attributes:
        result: The value returned by the method that was invoked. This member
            MUST be included on success.
        error: The error object if an error occurred. This member MUST be
            included on error.
        id: It MUST be the same as the value of the id member in the Request
            Object. If there was an error in detecting the id in the Request
            object, it MUST be Null.
    """

    result: Any = None
    error: JSONRPCError | None = None
    id: str | int | None = None
    jsonrpc: str = field(default=JSONRPC_VERSION, init=False)

    @property
    def is_success(self) -> bool:
        """Check if the response indicates success.

        Returns:
            True if no error is present, False otherwise.
        """
        return self.error is None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> JSONRPCResponse:
        """Create a Response object from a dictionary.

        Args:
            data: Dictionary containing response fields.

        Returns:
            A JSONRPCResponse instance.

        Example:
            >>> resp = JSONRPCResponse.from_dict({'jsonrpc': '2.0', 'result': {'status': 'ok'}, 'id': 1})
            >>> resp.is_success
            True
        """
        error = None
        if 'error' in data and data['error'] is not None:
            error = JSONRPCError.from_dict(data['error'])

        return cls(
            result=data.get('result'),
            error=error,
            id=data.get('id'),
        )


def generate_request_id() -> str:
    """Generate a unique request ID.

    Uses UUID4 for uniqueness.

    Returns:
        A unique string identifier.
    """
    return str(uuid.uuid4())


def create_request(
    method: str,
    params: dict[str, Any] | list[Any] | None = None,
    request_id: str | int | None = None,
) -> JSONRPCRequest:
    """Create a JSON-RPC 2.0 request object.

    This is a convenience function for creating requests with auto-generated IDs.

    Args:
        method: The name of the method to invoke.
        params: Parameters for the method call.
        request_id: Optional explicit ID. If None, a UUID will be generated.

    Returns:
        A JSONRPCRequest instance ready for serialization.

    Example:
        >>> req = create_request('tools/call', {'name': 'echo'})
        >>> req.method
        'tools/call'
        >>> isinstance(req.id, str)
        True
    """
    if request_id is None:
        request_id = generate_request_id()
    return JSONRPCRequest(method=method, params=params, id=request_id)


def parse_response(json_str: str) -> JSONRPCResponse:
    """Parse a JSON-RPC 2.0 response from a JSON string.

    Args:
        json_str: The JSON string to parse.

    Returns:
        A JSONRPCResponse instance.

    Raises:
        ValueError: If the JSON is invalid or missing required fields.

    Example:
        >>> resp = parse_response('{"jsonrpc": "2.0", "result": 42, "id": 1}')
        >>> resp.result
        42
    """
    try:
        data = json.loads(json_str)
    except json.JSONDecodeError as e:
        raise ValueError(f'Invalid JSON: {e}') from e

    if not isinstance(data, dict):
        raise ValueError('Response must be a JSON object')

    # Validate jsonrpc version
    if data.get('jsonrpc') != JSONRPC_VERSION:
        raise ValueError(f"Invalid or missing 'jsonrpc' version, expected '{JSONRPC_VERSION}'")

    return JSONRPCResponse.from_dict(data)
