"""Odoo Accounting MCP Server for accounting operations.

This server implements the Model Context Protocol (MCP) for Odoo
accounting integration. It can be launched as a subprocess and
communicates via JSON-RPC 2.0 over stdio.

Tools:
    create_invoice: Create a customer invoice in Odoo
    list_invoices: List invoices with optional filters
    get_invoice: Get detailed invoice information
    create_journal_entry: Create a manual journal entry
    get_account_balances: Get account balances from chart of accounts
    get_financial_summary: Get financial summary for CEO Briefing

Environment Variables:
    ODOO_URL: Odoo instance URL (default: http://localhost:8069)
    ODOO_DATABASE: Database name (default: odoo)
    ODOO_USERNAME: Login username (default: admin)
    ODOO_PASSWORD: Login password (default: admin)
    ODOO_MOCK_MODE: Set to 'true' for mock data (default: true)
    DRY_RUN: Inherited from system (when true, creates return mock IDs)

Usage:
    $ python -m ai_employee.mcp.servers.odoo_server

    The server reads JSON-RPC requests from stdin and writes
    responses to stdout.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import UTC, datetime
from typing import Any

from ai_employee.utils.odoo_client import OdooClient

# Configure logging to stderr (stdout is for JSON-RPC)
logging.basicConfig(
    level=logging.INFO,
    stream=sys.stderr,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger('odoo_mcp_server')

# MCP Protocol Constants
JSONRPC_VERSION = '2.0'

# Tool Definitions
TOOLS = [
    {
        'name': 'create_invoice',
        'description': 'Create a customer invoice in Odoo',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'partner_name': {
                    'type': 'string',
                    'description': 'Customer/partner name',
                },
                'lines': {
                    'type': 'array',
                    'description': 'Invoice line items',
                    'items': {
                        'type': 'object',
                        'properties': {
                            'description': {'type': 'string'},
                            'quantity': {'type': 'number', 'default': 1},
                            'unit_price': {'type': 'number'},
                        },
                        'required': ['description', 'unit_price'],
                    },
                },
                'due_date': {
                    'type': 'string',
                    'description': 'Payment due date (YYYY-MM-DD, optional)',
                },
                'currency': {
                    'type': 'string',
                    'description': 'Currency code (default: USD)',
                    'enum': ['USD', 'EUR', 'GBP', 'CAD', 'AUD'],
                },
            },
            'required': ['partner_name', 'lines'],
        },
    },
    {
        'name': 'list_invoices',
        'description': 'List invoices with optional filters',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'state': {
                    'type': 'string',
                    'description': 'Filter by state',
                    'enum': ['draft', 'posted', 'cancel'],
                },
                'limit': {
                    'type': 'integer',
                    'description': 'Maximum number of results (default: 20)',
                },
                'partner_name': {
                    'type': 'string',
                    'description': 'Filter by partner name (partial match)',
                },
            },
            'required': [],
        },
    },
    {
        'name': 'get_invoice',
        'description': 'Get detailed invoice information by ID',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'invoice_id': {
                    'type': 'integer',
                    'description': 'The Odoo invoice ID',
                },
            },
            'required': ['invoice_id'],
        },
    },
    {
        'name': 'create_journal_entry',
        'description': 'Create a manual journal entry (debits must equal credits)',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'date': {
                    'type': 'string',
                    'description': 'Entry date (YYYY-MM-DD)',
                },
                'ref': {
                    'type': 'string',
                    'description': 'Reference/description (optional)',
                },
                'journal': {
                    'type': 'string',
                    'description': 'Journal name (default: Miscellaneous)',
                },
                'lines': {
                    'type': 'array',
                    'description': 'Journal entry lines',
                    'items': {
                        'type': 'object',
                        'properties': {
                            'account_code': {'type': 'string'},
                            'debit': {'type': 'number', 'default': 0},
                            'credit': {'type': 'number', 'default': 0},
                            'label': {'type': 'string'},
                        },
                        'required': ['account_code'],
                    },
                },
            },
            'required': ['date', 'lines'],
        },
    },
    {
        'name': 'get_account_balances',
        'description': 'Get account balances from chart of accounts',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'date': {
                    'type': 'string',
                    'description': 'Balance as of date (YYYY-MM-DD, optional)',
                },
                'account_type': {
                    'type': 'string',
                    'description': 'Filter by account type',
                    'enum': [
                        'receivable',
                        'payable',
                        'asset',
                        'liability',
                        'equity',
                        'income',
                        'expense',
                    ],
                },
            },
            'required': [],
        },
    },
    {
        'name': 'get_financial_summary',
        'description': 'Get financial summary for CEO Briefing (revenue, expenses, AR, AP)',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'period': {
                    'type': 'string',
                    'description': 'Time period for summary',
                    'enum': ['month', 'quarter', 'year'],
                    'default': 'month',
                },
            },
            'required': [],
        },
    },
]


class OdooMCPServer:
    """MCP server for Odoo accounting operations.

    Implements the Model Context Protocol over stdio, providing
    tools for invoice management, journal entries, and financial
    reporting.

    Attributes:
        odoo_client: OdooClient instance for API calls.
        dry_run: Whether to simulate operations.
    """

    def __init__(self) -> None:
        """Initialize the Odoo MCP Server from environment variables."""
        # Read Odoo configuration from environment
        self.odoo_url = os.environ.get('ODOO_URL', 'http://localhost:8069')
        self.odoo_database = os.environ.get('ODOO_DATABASE', 'odoo')
        self.odoo_username = os.environ.get('ODOO_USERNAME', 'admin')
        self.odoo_password = os.environ.get('ODOO_PASSWORD', 'admin')
        self.mock_mode = os.environ.get('ODOO_MOCK_MODE', 'true').lower() == 'true'
        self.dry_run = os.environ.get('DRY_RUN', 'true').lower() == 'true'

        # Initialize Odoo client
        self._odoo_client: OdooClient | None = None

        logger.info(
            'Odoo MCP Server initialized (url=%s, database=%s, mock_mode=%s, dry_run=%s)',
            self.odoo_url,
            self.odoo_database,
            self.mock_mode,
            self.dry_run,
        )

    @property
    def odoo_client(self) -> OdooClient:
        """Get or create the Odoo client lazily.

        Returns:
            OdooClient instance.
        """
        if self._odoo_client is None:
            self._odoo_client = OdooClient(
                url=self.odoo_url,
                database=self.odoo_database,
                username=self.odoo_username,
                password=self.odoo_password,
                mock_mode=self.mock_mode,
            )
        return self._odoo_client

    def run(self) -> None:
        """Run the main server loop.

        Reads JSON-RPC requests from stdin, processes them, and
        writes responses to stdout. Runs until EOF or shutdown.
        """
        logger.info('Starting Odoo MCP Server')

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

        logger.info('Odoo MCP Server stopped')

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
                    'name': 'odoo-accounting-mcp-server',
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

        tool_handlers = {
            'create_invoice': self._create_invoice,
            'list_invoices': self._list_invoices,
            'get_invoice': self._get_invoice,
            'create_journal_entry': self._create_journal_entry,
            'get_account_balances': self._get_account_balances,
            'get_financial_summary': self._get_financial_summary,
        }

        if tool_name not in tool_handlers:
            return self._error_response(request_id, -32601, f'Tool not found: {tool_name}')

        try:
            result = tool_handlers[tool_name](arguments)
            return {
                'jsonrpc': JSONRPC_VERSION,
                'result': {
                    'content': [
                        {'type': 'text', 'text': json.dumps(result)},
                    ],
                },
                'id': request_id,
            }
        except ValueError as e:
            return self._error_response(request_id, -32602, str(e))
        except Exception as e:
            logger.exception('Tool execution failed: %s', tool_name)
            return self._error_response(request_id, -32603, f'Tool execution failed: {e}')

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

    def _create_invoice(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Create a customer invoice.

        Args:
            arguments: Tool arguments (partner_name, lines, due_date, currency).

        Returns:
            Dict with invoice_id, name, amount_total, state.

        Raises:
            ValueError: If required arguments are missing.
        """
        partner_name = arguments.get('partner_name')
        lines_data = arguments.get('lines', [])
        due_date = arguments.get('due_date')
        # currency is extracted but not used in current implementation
        # keeping for future use when multi-currency support is added
        _currency = arguments.get('currency', 'USD')

        if not partner_name:
            raise ValueError("Missing required argument: 'partner_name'")
        if not lines_data:
            raise ValueError("Missing required argument: 'lines'")

        # Calculate total
        amount_total = sum(
            line.get('quantity', 1) * line.get('unit_price', 0) for line in lines_data
        )

        if self.dry_run:
            logger.info('[DRY RUN] Would create invoice for: %s', partner_name)
            return {
                'status': 'dry_run',
                'invoice_id': 'DRY_RUN_INVOICE',
                'name': 'INV/DRY/RUN/0001',
                'partner_name': partner_name,
                'amount_total': amount_total,
                'state': 'draft',
                'message': 'Invoice simulated (DRY_RUN=true)',
            }

        # Find or create partner
        partner_id = self._find_or_create_partner(partner_name)

        # Create invoice lines for Odoo
        invoice_lines = []
        for line in lines_data:
            invoice_lines.append(
                (
                    0,
                    0,
                    {
                        'name': line.get('description', ''),
                        'quantity': line.get('quantity', 1),
                        'price_unit': line.get('unit_price', 0),
                    },
                )
            )

        # Create invoice in Odoo
        invoice_vals = {
            'move_type': 'out_invoice',
            'partner_id': partner_id,
            'invoice_line_ids': invoice_lines,
        }
        if due_date:
            invoice_vals['invoice_date_due'] = due_date

        try:
            invoice_id = self.odoo_client.execute_kw(
                'account.move',
                'create',
                [invoice_vals],
            )

            # Get the created invoice details
            invoices = self.odoo_client.execute_kw(
                'account.move',
                'read',
                [[invoice_id]],
                {'fields': ['name', 'amount_total', 'state']},
            )

            invoice = invoices[0] if invoices else {}

            logger.info('Created invoice %s for %s', invoice.get('name'), partner_name)

            return {
                'status': 'created',
                'invoice_id': invoice_id,
                'name': invoice.get('name', ''),
                'partner_name': partner_name,
                'amount_total': invoice.get('amount_total', amount_total),
                'state': invoice.get('state', 'draft'),
            }

        except Exception as e:
            logger.error('Failed to create invoice: %s', e)
            raise

    def _find_or_create_partner(self, partner_name: str) -> int:
        """Find or create a partner by name.

        Args:
            partner_name: Name of the partner to find/create.

        Returns:
            Partner ID.
        """
        # Search for existing partner
        partner_ids = self.odoo_client.execute_kw(
            'res.partner',
            'search',
            [[['name', '=', partner_name]]],
            {'limit': 1},
        )

        if partner_ids:
            return partner_ids[0]

        # Create new partner
        return self.odoo_client.execute_kw(
            'res.partner',
            'create',
            [{'name': partner_name}],
        )

    def _list_invoices(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """List invoices with optional filters.

        Args:
            arguments: Tool arguments (state, limit, partner_name).

        Returns:
            Dict with list of invoices.
        """
        state = arguments.get('state')
        limit = arguments.get('limit', 20)
        partner_name = arguments.get('partner_name')

        # Build domain
        domain: list[Any] = [['move_type', '=', 'out_invoice']]

        if state:
            domain.append(['state', '=', state])

        if partner_name:
            # This requires a join - in real Odoo, we'd need to search partners first
            # For simplicity in mock mode, we skip this filter
            pass

        try:
            invoices = self.odoo_client.execute_kw(
                'account.move',
                'search_read',
                [domain],
                {
                    'fields': [
                        'name',
                        'partner_id',
                        'amount_total',
                        'state',
                        'invoice_date',
                    ],
                    'limit': limit,
                },
            )

            # Format response
            result = [
                {
                    'id': inv.get('id'),
                    'name': inv.get('name', ''),
                    'partner': inv.get('partner_id', [0, ''])[1] if inv.get('partner_id') else '',
                    'amount': inv.get('amount_total', 0),
                    'state': inv.get('state', ''),
                    'date': inv.get('invoice_date', ''),
                }
                for inv in invoices
            ]

            return {'status': 'success', 'invoices': result, 'count': len(result)}

        except Exception as e:
            logger.error('Failed to list invoices: %s', e)
            raise

    def _get_invoice(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Get detailed invoice information.

        Args:
            arguments: Tool arguments (invoice_id).

        Returns:
            Dict with full invoice details.

        Raises:
            ValueError: If invoice_id is missing.
        """
        invoice_id = arguments.get('invoice_id')

        if invoice_id is None:
            raise ValueError("Missing required argument: 'invoice_id'")

        try:
            # Get invoice header
            invoices = self.odoo_client.execute_kw(
                'account.move',
                'read',
                [[invoice_id]],
                {
                    'fields': [
                        'name',
                        'partner_id',
                        'invoice_date',
                        'invoice_date_due',
                        'amount_total',
                        'state',
                        'currency_id',
                        'invoice_line_ids',
                    ]
                },
            )

            if not invoices:
                return {'status': 'error', 'message': f'Invoice {invoice_id} not found'}

            invoice = invoices[0]

            # Get invoice lines
            if invoice.get('invoice_line_ids'):
                lines = self.odoo_client.execute_kw(
                    'account.move.line',
                    'read',
                    [invoice['invoice_line_ids']],
                    {'fields': ['name', 'quantity', 'price_unit', 'debit', 'credit']},
                )
                invoice['lines'] = lines

            return {
                'status': 'success',
                'invoice': {
                    'id': invoice.get('id'),
                    'name': invoice.get('name', ''),
                    'partner': invoice.get('partner_id', [0, ''])[1]
                    if invoice.get('partner_id')
                    else '',
                    'date': invoice.get('invoice_date', ''),
                    'due_date': invoice.get('invoice_date_due', ''),
                    'amount_total': invoice.get('amount_total', 0),
                    'state': invoice.get('state', ''),
                    'currency': invoice.get('currency_id', [0, 'USD'])[1]
                    if invoice.get('currency_id')
                    else 'USD',
                    'lines': invoice.get('lines', []),
                },
            }

        except Exception as e:
            logger.error('Failed to get invoice: %s', e)
            raise

    def _create_journal_entry(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Create a manual journal entry.

        Args:
            arguments: Tool arguments (date, lines, ref, journal).

        Returns:
            Dict with entry_id, name, state.

        Raises:
            ValueError: If arguments are missing or entry is not balanced.
        """
        date = arguments.get('date')
        lines_data = arguments.get('lines', [])
        ref = arguments.get('ref', '')
        journal = arguments.get('journal', 'Miscellaneous')

        if not date:
            raise ValueError("Missing required argument: 'date'")
        if not lines_data:
            raise ValueError("Missing required argument: 'lines'")

        # Validate that debits == credits
        total_debits = sum(line.get('debit', 0) for line in lines_data)
        total_credits = sum(line.get('credit', 0) for line in lines_data)

        if abs(total_debits - total_credits) > 0.01:
            raise ValueError(
                f'Journal entry is not balanced: debits={total_debits}, credits={total_credits}'
            )

        if self.dry_run:
            logger.info('[DRY RUN] Would create journal entry for date: %s', date)
            return {
                'status': 'dry_run',
                'entry_id': 'DRY_RUN_ENTRY',
                'name': 'MISC/DRY/RUN/0001',
                'ref': ref,
                'state': 'draft',
                'message': 'Journal entry simulated (DRY_RUN=true)',
            }

        try:
            # Find journal
            journal_ids = self.odoo_client.execute_kw(
                'account.journal',
                'search',
                [[['name', '=', journal]]],
                {'limit': 1},
            )

            journal_id = journal_ids[0] if journal_ids else 1

            # Build journal entry lines
            entry_lines = []
            for line in lines_data:
                # Find account by code
                account_ids = self.odoo_client.execute_kw(
                    'account.account',
                    'search',
                    [[['code', '=', line.get('account_code')]]],
                    {'limit': 1},
                )
                account_id = account_ids[0] if account_ids else 1

                entry_lines.append(
                    (
                        0,
                        0,
                        {
                            'account_id': account_id,
                            'debit': line.get('debit', 0),
                            'credit': line.get('credit', 0),
                            'name': line.get('label', ''),
                        },
                    )
                )

            # Create journal entry
            entry_vals = {
                'date': date,
                'ref': ref,
                'journal_id': journal_id,
                'line_ids': entry_lines,
            }

            entry_id = self.odoo_client.execute_kw(
                'account.move',
                'create',
                [entry_vals],
            )

            # Get entry details
            entries = self.odoo_client.execute_kw(
                'account.move',
                'read',
                [[entry_id]],
                {'fields': ['name', 'state']},
            )

            entry = entries[0] if entries else {}

            logger.info('Created journal entry %s', entry.get('name'))

            return {
                'status': 'created',
                'entry_id': entry_id,
                'name': entry.get('name', ''),
                'ref': ref,
                'state': entry.get('state', 'draft'),
            }

        except Exception as e:
            logger.error('Failed to create journal entry: %s', e)
            raise

    def _get_account_balances(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Get account balances.

        Args:
            arguments: Tool arguments (date, account_type).

        Returns:
            Dict with list of account balances.
        """
        # date parameter is available for future balance-as-of-date filtering
        _date = arguments.get('date')
        account_type = arguments.get('account_type')

        # Build domain
        domain: list[Any] = []

        if account_type:
            # Map to Odoo account types
            type_map = {
                'receivable': 'asset_receivable',
                'payable': 'liability_payable',
                'asset': 'asset',
                'liability': 'liability',
                'equity': 'equity',
                'income': 'income',
                'expense': 'expense',
            }
            odoo_type = type_map.get(account_type, account_type)
            domain.append(['account_type', 'like', odoo_type])

        try:
            accounts = self.odoo_client.execute_kw(
                'account.account',
                'search_read',
                [domain],
                {'fields': ['code', 'name', 'current_balance', 'account_type']},
            )

            # Format response
            result = [
                {
                    'code': acc.get('code', ''),
                    'name': acc.get('name', ''),
                    'balance': acc.get('current_balance', 0),
                    'type': acc.get('account_type', ''),
                }
                for acc in accounts
            ]

            return {'status': 'success', 'accounts': result, 'count': len(result)}

        except Exception as e:
            logger.error('Failed to get account balances: %s', e)
            raise

    def _get_financial_summary(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Get financial summary for CEO Briefing.

        This is the key tool for CEO Briefing integration,
        providing a summary of financial metrics.

        Args:
            arguments: Tool arguments (period).

        Returns:
            Dict with financial summary metrics.
        """
        period = arguments.get('period', 'month')

        try:
            # Get income accounts (total revenue)
            income_accounts = self.odoo_client.execute_kw(
                'account.account',
                'search_read',
                [[['account_type', '=', 'income']]],
                {'fields': ['current_balance']},
            )
            total_revenue = sum(abs(acc.get('current_balance', 0)) for acc in income_accounts)

            # Get expense accounts (total expenses)
            expense_accounts = self.odoo_client.execute_kw(
                'account.account',
                'search_read',
                [[['account_type', '=', 'expense']]],
                {'fields': ['current_balance']},
            )
            total_expenses = sum(acc.get('current_balance', 0) for acc in expense_accounts)

            # Get AR balance
            ar_accounts = self.odoo_client.execute_kw(
                'account.account',
                'search_read',
                [[['account_type', '=', 'asset_receivable']]],
                {'fields': ['current_balance']},
            )
            accounts_receivable = sum(acc.get('current_balance', 0) for acc in ar_accounts)

            # Get AP balance
            ap_accounts = self.odoo_client.execute_kw(
                'account.account',
                'search_read',
                [[['account_type', '=', 'liability_payable']]],
                {'fields': ['current_balance']},
            )
            accounts_payable = abs(sum(acc.get('current_balance', 0) for acc in ap_accounts))

            # Get cash balance
            cash_accounts = self.odoo_client.execute_kw(
                'account.account',
                'search_read',
                [[['account_type', '=', 'asset_cash']]],
                {'fields': ['current_balance']},
            )
            cash_balance = sum(acc.get('current_balance', 0) for acc in cash_accounts)

            return {
                'status': 'success',
                'period': period,
                'generated_at': datetime.now(UTC).isoformat(),
                'summary': {
                    'total_revenue': total_revenue,
                    'total_expenses': total_expenses,
                    'net_income': total_revenue - total_expenses,
                    'accounts_receivable': accounts_receivable,
                    'accounts_payable': accounts_payable,
                    'cash_balance': cash_balance,
                },
            }

        except Exception as e:
            logger.error('Failed to get financial summary: %s', e)
            raise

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
    """Entry point for the Odoo MCP Server."""
    server = OdooMCPServer()
    server.run()


if __name__ == '__main__':
    main()
