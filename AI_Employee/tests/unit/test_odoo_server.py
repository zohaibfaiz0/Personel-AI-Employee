"""Tests for Odoo MCP Server.

Tests cover the MCP server implementation including initialization,
tool listing, and tool execution for accounting operations.
"""

from __future__ import annotations

import json
import os

import pytest

from ai_employee.mcp.servers.odoo_server import TOOLS, OdooMCPServer

# Set mock mode before importing
os.environ['ODOO_MOCK_MODE'] = 'true'
os.environ['DRY_RUN'] = 'true'


class TestOdooMCPServerInitialization:
    """Tests for OdooMCPServer initialization."""

    def test_server_initializes_with_defaults(self) -> None:
        """Test server initializes with default environment variables."""
        server = OdooMCPServer()

        assert server.mock_mode is True
        assert server.dry_run is True

    def test_server_has_6_tools(self) -> None:
        """Test that server defines 6 tools."""
        assert len(TOOLS) == 6

        tool_names = [t['name'] for t in TOOLS]
        assert 'create_invoice' in tool_names
        assert 'list_invoices' in tool_names
        assert 'get_invoice' in tool_names
        assert 'create_journal_entry' in tool_names
        assert 'get_account_balances' in tool_names
        assert 'get_financial_summary' in tool_names


class TestOdooMCPServerHandleRequest:
    """Tests for JSON-RPC request handling."""

    @pytest.fixture
    def server(self) -> OdooMCPServer:
        """Create a server instance for testing."""
        return OdooMCPServer()

    def test_initialize_returns_server_info(self, server: OdooMCPServer) -> None:
        """Test initialize method returns server info."""
        request = {
            'jsonrpc': '2.0',
            'method': 'initialize',
            'params': {
                'protocolVersion': '2024-11-05',
                'clientInfo': {'name': 'test', 'version': '1.0'},
            },
            'id': 1,
        }

        response = server._handle_request(request)

        assert response['jsonrpc'] == '2.0'
        assert response['id'] == 1
        assert 'result' in response
        assert response['result']['serverInfo']['name'] == 'odoo-accounting-mcp-server'

    def test_list_tools_returns_6_tools(self, server: OdooMCPServer) -> None:
        """Test tools/list returns 6 tools."""
        request = {
            'jsonrpc': '2.0',
            'method': 'tools/list',
            'params': {},
            'id': 2,
        }

        response = server._handle_request(request)

        assert 'result' in response
        tools = response['result']['tools']
        assert len(tools) == 6

    def test_invalid_jsonrpc_version_returns_error(self, server: OdooMCPServer) -> None:
        """Test invalid JSON-RPC version returns error."""
        request = {
            'jsonrpc': '1.0',
            'method': 'initialize',
            'params': {},
            'id': 1,
        }

        response = server._handle_request(request)

        assert 'error' in response
        assert response['error']['code'] == -32600

    def test_unknown_method_returns_error(self, server: OdooMCPServer) -> None:
        """Test unknown method returns error."""
        request = {
            'jsonrpc': '2.0',
            'method': 'unknown_method',
            'params': {},
            'id': 1,
        }

        response = server._handle_request(request)

        assert 'error' in response
        assert response['error']['code'] == -32601

    def test_shutdown_returns_none(self, server: OdooMCPServer) -> None:
        """Test shutdown returns None result."""
        request = {
            'jsonrpc': '2.0',
            'method': 'shutdown',
            'params': {},
            'id': 1,
        }

        response = server._handle_request(request)

        assert response['result'] is None


class TestOdooMCPServerCreateInvoice:
    """Tests for create_invoice tool."""

    @pytest.fixture
    def server(self) -> OdooMCPServer:
        """Create a server instance for testing."""
        return OdooMCPServer()

    def test_create_invoice_returns_valid_response(self, server: OdooMCPServer) -> None:
        """Test create_invoice returns valid response."""
        response = server._call_tool(
            1,
            {
                'name': 'create_invoice',
                'arguments': {
                    'partner_name': 'Test Corp',
                    'lines': [{'description': 'Service', 'quantity': 1, 'unit_price': 100.0}],
                },
            },
        )

        assert 'result' in response
        content = response['result']['content'][0]
        result = json.loads(content['text'])

        assert result['status'] == 'dry_run'
        assert result['partner_name'] == 'Test Corp'
        assert 'invoice_id' in result

    def test_create_invoice_missing_partner_name_returns_error(self, server: OdooMCPServer) -> None:
        """Test create_invoice with missing partner_name returns error."""
        response = server._call_tool(
            1,
            {
                'name': 'create_invoice',
                'arguments': {'lines': [{'description': 'Service', 'unit_price': 100.0}]},
            },
        )

        assert 'error' in response
        assert 'partner_name' in response['error']['message']

    def test_create_invoice_missing_lines_returns_error(self, server: OdooMCPServer) -> None:
        """Test create_invoice with missing lines returns error."""
        response = server._call_tool(
            1,
            {
                'name': 'create_invoice',
                'arguments': {'partner_name': 'Test Corp'},
            },
        )

        assert 'error' in response
        assert 'lines' in response['error']['message']


class TestOdooMCPServerListInvoices:
    """Tests for list_invoices tool."""

    @pytest.fixture
    def server(self) -> OdooMCPServer:
        """Create a server instance for testing."""
        return OdooMCPServer()

    def test_list_invoices_returns_list(self, server: OdooMCPServer) -> None:
        """Test list_invoices returns list of invoices."""
        response = server._call_tool(
            1,
            {
                'name': 'list_invoices',
                'arguments': {},
            },
        )

        assert 'result' in response
        content = response['result']['content'][0]
        result = json.loads(content['text'])

        assert result['status'] == 'success'
        assert 'invoices' in result
        assert isinstance(result['invoices'], list)

    def test_list_invoices_with_state_filter(self, server: OdooMCPServer) -> None:
        """Test list_invoices with state filter."""
        response = server._call_tool(
            1,
            {
                'name': 'list_invoices',
                'arguments': {'state': 'posted'},
            },
        )

        assert 'result' in response
        content = response['result']['content'][0]
        result = json.loads(content['text'])

        assert result['status'] == 'success'


class TestOdooMCPServerGetInvoice:
    """Tests for get_invoice tool."""

    @pytest.fixture
    def server(self) -> OdooMCPServer:
        """Create a server instance for testing."""
        return OdooMCPServer()

    def test_get_invoice_returns_details(self, server: OdooMCPServer) -> None:
        """Test get_invoice returns invoice details."""
        response = server._call_tool(
            1,
            {
                'name': 'get_invoice',
                'arguments': {'invoice_id': 1},
            },
        )

        assert 'result' in response
        content = response['result']['content'][0]
        result = json.loads(content['text'])

        assert result['status'] == 'success'
        assert 'invoice' in result

    def test_get_invoice_missing_id_returns_error(self, server: OdooMCPServer) -> None:
        """Test get_invoice with missing invoice_id returns error."""
        response = server._call_tool(
            1,
            {
                'name': 'get_invoice',
                'arguments': {},
            },
        )

        assert 'error' in response
        assert 'invoice_id' in response['error']['message']


class TestOdooMCPServerCreateJournalEntry:
    """Tests for create_journal_entry tool."""

    @pytest.fixture
    def server(self) -> OdooMCPServer:
        """Create a server instance for testing."""
        return OdooMCPServer()

    def test_create_journal_entry_balanced(self, server: OdooMCPServer) -> None:
        """Test create_journal_entry with balanced lines."""
        response = server._call_tool(
            1,
            {
                'name': 'create_journal_entry',
                'arguments': {
                    'date': '2026-01-15',
                    'lines': [
                        {'account_code': '1000', 'debit': 100.0},
                        {'account_code': '4000', 'credit': 100.0},
                    ],
                },
            },
        )

        assert 'result' in response
        content = response['result']['content'][0]
        result = json.loads(content['text'])

        assert result['status'] == 'dry_run'
        assert 'entry_id' in result

    def test_create_journal_entry_unbalanced_returns_error(self, server: OdooMCPServer) -> None:
        """Test create_journal_entry with unbalanced lines returns error."""
        response = server._call_tool(
            1,
            {
                'name': 'create_journal_entry',
                'arguments': {
                    'date': '2026-01-15',
                    'lines': [
                        {'account_code': '1000', 'debit': 100.0},
                        {'account_code': '4000', 'credit': 50.0},
                    ],
                },
            },
        )

        assert 'error' in response
        assert 'balanced' in response['error']['message'].lower()

    def test_create_journal_entry_missing_date_returns_error(self, server: OdooMCPServer) -> None:
        """Test create_journal_entry with missing date returns error."""
        response = server._call_tool(
            1,
            {
                'name': 'create_journal_entry',
                'arguments': {
                    'lines': [
                        {'account_code': '1000', 'debit': 100.0},
                        {'account_code': '4000', 'credit': 100.0},
                    ]
                },
            },
        )

        assert 'error' in response
        assert 'date' in response['error']['message']


class TestOdooMCPServerGetAccountBalances:
    """Tests for get_account_balances tool."""

    @pytest.fixture
    def server(self) -> OdooMCPServer:
        """Create a server instance for testing."""
        return OdooMCPServer()

    def test_get_account_balances_returns_list(self, server: OdooMCPServer) -> None:
        """Test get_account_balances returns account list."""
        response = server._call_tool(
            1,
            {
                'name': 'get_account_balances',
                'arguments': {},
            },
        )

        assert 'result' in response
        content = response['result']['content'][0]
        result = json.loads(content['text'])

        assert result['status'] == 'success'
        assert 'accounts' in result
        assert isinstance(result['accounts'], list)

    def test_get_account_balances_with_type_filter(self, server: OdooMCPServer) -> None:
        """Test get_account_balances with account_type filter."""
        response = server._call_tool(
            1,
            {
                'name': 'get_account_balances',
                'arguments': {'account_type': 'receivable'},
            },
        )

        assert 'result' in response
        content = response['result']['content'][0]
        result = json.loads(content['text'])

        assert result['status'] == 'success'


class TestOdooMCPServerGetFinancialSummary:
    """Tests for get_financial_summary tool."""

    @pytest.fixture
    def server(self) -> OdooMCPServer:
        """Create a server instance for testing."""
        return OdooMCPServer()

    def test_get_financial_summary_returns_summary_dict(self, server: OdooMCPServer) -> None:
        """Test get_financial_summary returns summary dict."""
        response = server._call_tool(
            1,
            {
                'name': 'get_financial_summary',
                'arguments': {},
            },
        )

        assert 'result' in response
        content = response['result']['content'][0]
        result = json.loads(content['text'])

        assert result['status'] == 'success'
        assert 'summary' in result

        summary = result['summary']
        assert 'total_revenue' in summary
        assert 'total_expenses' in summary
        assert 'net_income' in summary
        assert 'accounts_receivable' in summary
        assert 'accounts_payable' in summary
        assert 'cash_balance' in summary

    def test_get_financial_summary_with_period(self, server: OdooMCPServer) -> None:
        """Test get_financial_summary with period parameter."""
        response = server._call_tool(
            1,
            {
                'name': 'get_financial_summary',
                'arguments': {'period': 'quarter'},
            },
        )

        assert 'result' in response
        content = response['result']['content'][0]
        result = json.loads(content['text'])

        assert result['period'] == 'quarter'


class TestOdooMCPServerInvalidTool:
    """Tests for invalid tool handling."""

    @pytest.fixture
    def server(self) -> OdooMCPServer:
        """Create a server instance for testing."""
        return OdooMCPServer()

    def test_invalid_tool_name_returns_error(self, server: OdooMCPServer) -> None:
        """Test that invalid tool name returns error."""
        response = server._call_tool(
            1,
            {
                'name': 'invalid_tool',
                'arguments': {},
            },
        )

        assert 'error' in response
        assert response['error']['code'] == -32601
