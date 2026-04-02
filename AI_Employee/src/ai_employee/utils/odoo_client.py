"""Odoo JSON-RPC client for accounting integration.

This module provides a low-level JSON-RPC client for communicating
with Odoo Community Edition (17+). It handles authentication and
method calls via the JSON-RPC 2.0 protocol.

The client supports both real Odoo connections and a mock mode
for development/testing without a real Odoo instance.

Odoo JSON-RPC Endpoints:
    - /jsonrpc: Main JSON-RPC endpoint
    - common service: Authentication and version info
    - object service: execute_kw for model operations

Usage:
    >>> from ai_employee.utils.odoo_client import OdooClient
    >>>
    >>> # Real connection
    >>> client = OdooClient(
    ...     url='http://localhost:8069',
    ...     database='my_db',
    ...     username='admin',
    ...     password='admin',
    ... )
    >>>
    >>> # Mock mode (no real Odoo needed)
    >>> client = OdooClient(mock_mode=True)
    >>>
    >>> # Search and read invoices
    >>> invoices = client.execute_kw(
    ...     'account.move',
    ...     'search_read',
    ...     [[['move_type', '=', 'out_invoice']]],
    ...     {'fields': ['name', 'partner_id', 'amount_total'], 'limit': 10},
    ... )
"""

from __future__ import annotations

import json
import logging
from typing import Any

import requests

# Configure logging to stderr (following MCP server pattern)
logger = logging.getLogger('odoo_client')

# Default timeout for HTTP requests
DEFAULT_TIMEOUT = 30


class OdooConnectionError(Exception):
    """Raised when connection to Odoo fails."""

    pass


class OdooAuthenticationError(Exception):
    """Raised when authentication fails."""

    pass


class OdooAPIError(Exception):
    """Raised when an Odoo API call fails."""

    pass


class OdooClient:
    """JSON-RPC client for Odoo Community Edition.

    Provides low-level access to Odoo's JSON-RPC API for accounting
    operations. Supports mock mode for development without a real
    Odoo instance.

    Attributes:
        url: Odoo instance URL.
        database: Database name.
        username: Login username.
        password: Login password or API key.
        mock_mode: Whether to use mock data instead of real API.
        uid: Authenticated user ID (None in mock mode or before auth).

    Example:
        >>> client = OdooClient(mock_mode=True)
        >>> invoices = client.execute_kw('account.move', 'search_read', [[]])
        >>> len(invoices) > 0
        True
    """

    def __init__(
        self,
        url: str = 'http://localhost:8069',
        database: str = 'odoo',
        username: str = 'admin',
        password: str = 'admin',
        mock_mode: bool = False,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        """Initialize the Odoo client.

        Args:
            url: Odoo instance URL (default: http://localhost:8069).
            database: Database name (default: odoo).
            username: Login username (default: admin).
            password: Login password (default: admin).
            mock_mode: If True, use mock data instead of real API.
            timeout: HTTP request timeout in seconds.

        Raises:
            OdooConnectionError: If connection fails (non-mock mode).
            OdooAuthenticationError: If authentication fails (non-mock mode).
        """
        self.url = url.rstrip('/')
        self.database = database
        self.username = username
        self.password = password
        self.mock_mode = mock_mode
        self.timeout = timeout
        self.uid: int | None = None

        logger.info(
            'OdooClient initialized (url=%s, database=%s, mock_mode=%s)',
            self.url,
            self.database,
            self.mock_mode,
        )

        # Authenticate if not in mock mode
        if not self.mock_mode:
            try:
                self.uid = self.authenticate()
                logger.info('Authenticated as user ID: %s', self.uid)
            except Exception as e:
                logger.error('Authentication failed: %s', e)
                raise
        else:
            # In mock mode, use a fake UID
            self.uid = 1
            logger.info('Mock mode: using fake UID=1')

    def authenticate(self) -> int:
        """Authenticate with Odoo and get user ID.

        Calls the 'common' service's 'authenticate' method.

        Returns:
            The authenticated user ID.

        Raises:
            OdooConnectionError: If the connection fails.
            OdooAuthenticationError: If authentication fails.
        """
        logger.debug('Authenticating with Odoo...')

        try:
            result = self._jsonrpc_call(
                service='common',
                method='authenticate',
                args=[self.database, self.username, self.password, {}],
            )
        except OdooAPIError as e:
            raise OdooConnectionError(f'Failed to connect to Odoo: {e}') from e

        if not result:
            raise OdooAuthenticationError(
                f'Authentication failed for user {self.username} on database {self.database}'
            )

        return result

    def execute_kw(
        self,
        model: str,
        method: str,
        args: list[Any],
        kwargs: dict[str, Any] | None = None,
    ) -> Any:
        """Execute a method on an Odoo model.

        This is the core Odoo API method for reading and writing data.
        In mock mode, routes to _mock_execute_kw instead.

        Args:
            model: Odoo model name (e.g., 'account.move', 'res.partner').
            method: Method name (e.g., 'search_read', 'create', 'write').
            args: Positional arguments for the method.
                First arg is usually a domain list for search methods.
            kwargs: Keyword arguments for the method.

        Returns:
            The result from Odoo (varies by method).

        Raises:
            OdooAPIError: If the API call fails.

        Example:
            >>> client = OdooClient(mock_mode=True)
            >>> # Search for posted customer invoices
            >>> invoices = client.execute_kw(
            ...     'account.move',
            ...     'search_read',
            ...     [[['move_type', '=', 'out_invoice'], ['state', '=', 'posted']]],
            ...     {'fields': ['name', 'amount_total'], 'limit': 10},
            ... )
        """
        if self.mock_mode:
            return self._mock_execute_kw(model, method, args, kwargs)

        if self.uid is None:
            raise OdooAPIError('Not authenticated. Call authenticate() first.')

        logger.debug(
            'execute_kw: model=%s, method=%s, args=%s, kwargs=%s',
            model,
            method,
            args,
            kwargs,
        )

        # Build the full args list for Odoo execute_kw:
        # [database, uid, password, model, method, [positional_args], {keyword_args}]
        # Positional args (like domain) must be wrapped in a list
        # Keyword args (like fields, limit) must be a dict
        full_args = [self.database, self.uid, self.password, model, method, args, kwargs or {}]

        try:
            result = self._jsonrpc_call(
                service='object',
                method='execute_kw',
                args=full_args,
                kwargs=None,  # kwargs already included in full_args
            )
        except OdooAPIError:
            raise
        except Exception as e:
            raise OdooAPIError(f'API call failed: {e}') from e

        return result

    def _jsonrpc_call(
        self,
        service: str,
        method: str,
        args: list[Any],
        kwargs: dict[str, Any] | None = None,
    ) -> Any:
        """Make a raw JSON-RPC call to Odoo.

        Args:
            service: Service name ('common' or 'object').
            method: Method name.
            args: Positional arguments.
            kwargs: Keyword arguments (optional).

        Returns:
            The result from the JSON-RPC response.

        Raises:
            OdooAPIError: If the call fails or returns an error.
        """
        endpoint = f'{self.url}/jsonrpc'

        # Build JSON-RPC 2.0 request
        params = list(args)
        if kwargs:
            params.append(kwargs)

        payload = {
            'jsonrpc': '2.0',
            'method': 'call',
            'params': {
                'service': service,
                'method': method,
                'args': params,
            },
            'id': 1,
        }

        logger.debug('JSON-RPC request to %s: %s', endpoint, json.dumps(payload))

        try:
            response = requests.post(
                endpoint,
                json=payload,
                timeout=self.timeout,
                headers={'Content-Type': 'application/json'},
            )
            response.raise_for_status()
        except requests.exceptions.ConnectionError as e:
            logger.error('Connection error: %s', e)
            raise OdooConnectionError(f'Failed to connect to Odoo at {self.url}: {e}') from e
        except requests.exceptions.Timeout as e:
            logger.error('Request timeout: %s', e)
            raise OdooConnectionError(f'Request to Odoo timed out after {self.timeout}s') from e
        except requests.exceptions.RequestException as e:
            logger.error('Request error: %s', e)
            raise OdooAPIError(f'HTTP request failed: {e}') from e

        try:
            data = response.json()
        except json.JSONDecodeError as e:
            raise OdooAPIError(f'Invalid JSON response: {e}') from e

        # Check for JSON-RPC error
        if 'error' in data:
            error = data['error']
            message = error.get('message', 'Unknown error')
            data_detail = error.get('data', {})
            if isinstance(data_detail, dict):
                message = data_detail.get('message', message)
            logger.error('Odoo error: %s', message)
            raise OdooAPIError(f'Odoo error: {message}')

        return data.get('result')

    def _mock_execute_kw(
        self,
        model: str,
        method: str,
        args: list[Any],
        kwargs: dict[str, Any] | None = None,
    ) -> Any:
        """Return mock data for Odoo API calls.

        Provides realistic mock data based on the model and method.
        This allows development without a real Odoo instance.

        Args:
            model: Odoo model name.
            method: Method name.
            args: Positional arguments.
            kwargs: Keyword arguments.

        Returns:
            Mock data matching what Odoo would return.
        """
        logger.debug('Mock execute_kw: model=%s, method=%s', model, method)

        kwargs = kwargs or {}

        if model == 'account.move':
            return self._mock_account_move(method, args, kwargs)
        elif model == 'account.move.line':
            return self._mock_account_move_line(method, args, kwargs)
        elif model == 'account.account':
            return self._mock_account_account(method, args, kwargs)
        elif model == 'res.partner':
            return self._mock_res_partner(method, args, kwargs)
        elif model == 'account.journal':
            return self._mock_account_journal(method, args, kwargs)
        else:
            logger.warning('Unknown model in mock mode: %s', model)
            return []

    def _mock_account_move(
        self,
        method: str,
        args: list[Any],
        kwargs: dict[str, Any],
    ) -> Any:
        """Mock data for account.move (invoices).

        Returns realistic invoice data with proper Odoo field structures.
        """
        if method == 'search_read':
            limit = kwargs.get('limit', 20)
            # Note: fields param could be used to filter returned fields

            # Default mock invoices
            mock_invoices = [
                {
                    'id': 1,
                    'name': 'INV/2026/0001',
                    'partner_id': [1, 'Acme Corporation'],
                    'invoice_date': '2026-01-15',
                    'date': '2026-01-15',
                    'invoice_date_due': '2026-02-15',
                    'amount_total': 1500.00,
                    'amount_residual': 1500.00,
                    'state': 'posted',
                    'move_type': 'out_invoice',
                    'currency_id': [1, 'USD'],
                    'payment_state': 'not_paid',
                },
                {
                    'id': 2,
                    'name': 'INV/2026/0002',
                    'partner_id': [2, 'Beta Industries'],
                    'invoice_date': '2026-01-20',
                    'date': '2026-01-20',
                    'invoice_date_due': '2026-02-20',
                    'amount_total': 2750.50,
                    'amount_residual': 0.0,
                    'state': 'posted',
                    'move_type': 'out_invoice',
                    'currency_id': [1, 'USD'],
                    'payment_state': 'paid',
                },
                {
                    'id': 3,
                    'name': 'INV/2026/0003',
                    'partner_id': [3, 'Gamma Solutions'],
                    'invoice_date': '2026-02-01',
                    'date': '2026-02-01',
                    'invoice_date_due': '2026-03-01',
                    'amount_total': 3200.00,
                    'amount_residual': 3200.00,
                    'state': 'draft',
                    'move_type': 'out_invoice',
                    'currency_id': [1, 'USD'],
                    'payment_state': 'not_paid',
                },
            ]

            # Filter by state if specified in domain
            domain = args[0] if args else []
            for condition in domain:
                if len(condition) == 3 and condition[0] == 'state':
                    state_value = condition[2]
                    mock_invoices = [inv for inv in mock_invoices if inv['state'] == state_value]

            # Limit results
            return mock_invoices[:limit]

        elif method == 'create':
            # Return a fake new ID
            return 100

        elif method == 'write':
            # Return True (success)
            return True

        elif method == 'read':
            # Return specific invoice(s)
            ids = args[0] if args else []
            # Note: fields param could be used to filter returned fields
            return [
                {
                    'id': ids[0] if ids else 1,
                    'name': 'INV/2026/0001',
                    'partner_id': [1, 'Acme Corporation'],
                    'invoice_date': '2026-01-15',
                    'amount_total': 1500.00,
                    'state': 'posted',
                }
            ]

        elif method == 'search':
            # Return list of IDs
            return [1, 2, 3]

        return []

    def _mock_account_move_line(
        self,
        method: str,
        args: list[Any],
        kwargs: dict[str, Any],
    ) -> Any:
        """Mock data for account.move.line (journal item lines)."""
        if method == 'search_read':
            limit = kwargs.get('limit', 100)

            return [
                {
                    'id': 1,
                    'move_id': [1, 'INV/2026/0001'],
                    'account_id': [4000, 'Product Sales'],
                    'partner_id': [1, 'Acme Corporation'],
                    'name': 'Consulting Services',
                    'debit': 0.0,
                    'credit': 1500.00,
                    'quantity': 1.0,
                    'price_unit': 1500.00,
                },
                {
                    'id': 2,
                    'move_id': [1, 'INV/2026/0001'],
                    'account_id': [1200, 'Accounts Receivable'],
                    'partner_id': [1, 'Acme Corporation'],
                    'name': '',
                    'debit': 1500.00,
                    'credit': 0.0,
                },
            ][:limit]

        elif method == 'search':
            return [1, 2]

        return []

    def _mock_account_account(
        self,
        method: str,
        args: list[Any],
        kwargs: dict[str, Any],
    ) -> Any:
        """Mock data for account.account (chart of accounts)."""
        if method == 'search_read':
            limit = kwargs.get('limit', 50)

            return [
                {
                    'id': 1,
                    'code': '1000',
                    'name': 'Cash',
                    'account_type': 'asset_cash',
                    'balance': 15000.00,
                },
                {
                    'id': 2,
                    'code': '1200',
                    'name': 'Accounts Receivable',
                    'account_type': 'asset_receivable',
                    'balance': 8500.00,
                },
                {
                    'id': 3,
                    'code': '2000',
                    'name': 'Accounts Payable',
                    'account_type': 'liability_payable',
                    'balance': -4200.00,
                },
                {
                    'id': 4,
                    'code': '4000',
                    'name': 'Product Sales',
                    'account_type': 'income',
                    'balance': -25000.00,
                },
                {
                    'id': 5,
                    'code': '5000',
                    'name': 'Cost of Goods Sold',
                    'account_type': 'expense',
                    'balance': 12000.00,
                },
                {
                    'id': 6,
                    'code': '6000',
                    'name': 'Office Expenses',
                    'account_type': 'expense',
                    'balance': 3500.00,
                },
            ][:limit]

        elif method == 'search':
            return [1, 2, 3, 4, 5, 6]

        return []

    def _mock_res_partner(
        self,
        method: str,
        args: list[Any],
        kwargs: dict[str, Any],
    ) -> Any:
        """Mock data for res.partner (contacts/customers)."""
        if method == 'search_read':
            limit = kwargs.get('limit', 50)

            return [
                {
                    'id': 1,
                    'name': 'Acme Corporation',
                    'email': 'billing@acme.com',
                    'phone': '+1-555-0100',
                    'is_company': True,
                    'customer_rank': 1,
                },
                {
                    'id': 2,
                    'name': 'Beta Industries',
                    'email': 'accounts@beta.com',
                    'phone': '+1-555-0200',
                    'is_company': True,
                    'customer_rank': 1,
                },
                {
                    'id': 3,
                    'name': 'Gamma Solutions',
                    'email': 'finance@gamma.com',
                    'phone': '+1-555-0300',
                    'is_company': True,
                    'customer_rank': 1,
                },
            ][:limit]

        elif method == 'search':
            # Support searching by name
            domain = args[0] if args else []
            for condition in domain:
                if len(condition) == 3 and condition[0] == 'name':
                    # Return matching partner ID
                    return [1]
            return [1, 2, 3]

        elif method == 'create':
            return 100  # New partner ID

        return []

    def _mock_account_journal(
        self,
        method: str,
        args: list[Any],
        kwargs: dict[str, Any],
    ) -> Any:
        """Mock data for account.journal."""
        if method == 'search_read':
            return [
                {
                    'id': 1,
                    'name': 'Customer Invoices',
                    'code': 'INV',
                    'type': 'sale',
                },
                {
                    'id': 2,
                    'name': 'Vendor Bills',
                    'code': 'BILL',
                    'type': 'purchase',
                },
                {
                    'id': 3,
                    'name': 'Miscellaneous',
                    'code': 'MISC',
                    'type': 'general',
                },
            ]

        elif method == 'search':
            return [1, 2, 3]

        return []
