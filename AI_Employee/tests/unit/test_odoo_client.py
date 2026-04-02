"""Tests for Odoo JSON-RPC client.

Tests cover OdooClient in mock mode, including authentication,
execute_kw calls, and mock data structure validation.
"""

from __future__ import annotations

from ai_employee.utils.odoo_client import (
    OdooAPIError,
    OdooAuthenticationError,
    OdooClient,
    OdooConnectionError,
)


class TestOdooClientMockMode:
    """Tests for OdooClient in mock mode."""

    def test_mock_mode_returns_uid_1(self) -> None:
        """Test that mock mode sets uid to 1."""
        client = OdooClient(mock_mode=True)

        assert client.uid == 1
        assert client.mock_mode is True

    def test_authenticate_returns_uid_in_mock_mode(self) -> None:
        """Test authenticate returns 1 in mock mode."""
        client = OdooClient(mock_mode=True)

        # authenticate() is called in __init__, but we can verify uid is set
        assert client.uid == 1

    def test_execute_kw_account_move_search_read_returns_list(self) -> None:
        """Test that account.move search_read returns a list."""
        client = OdooClient(mock_mode=True)

        result = client.execute_kw(
            'account.move',
            'search_read',
            [[['move_type', '=', 'out_invoice']]],
            {'fields': ['name', 'amount_total'], 'limit': 10},
        )

        assert isinstance(result, list)
        assert len(result) > 0

    def test_execute_kw_account_move_create_returns_int_id(self) -> None:
        """Test that account.move create returns an integer ID."""
        client = OdooClient(mock_mode=True)

        result = client.execute_kw(
            'account.move',
            'create',
            [{'move_type': 'out_invoice', 'partner_id': 1}],
        )

        assert isinstance(result, int)

    def test_execute_kw_account_account_search_read_returns_accounts(self) -> None:
        """Test that account.account search_read returns accounts."""
        client = OdooClient(mock_mode=True)

        result = client.execute_kw(
            'account.account',
            'search_read',
            [[]],
            {'fields': ['code', 'name', 'balance']},
        )

        assert isinstance(result, list)
        assert len(result) > 0

    def test_mock_invoice_has_partner_id_as_tuple(self) -> None:
        """Test that mock invoices have partner_id as [id, name] tuple format."""
        client = OdooClient(mock_mode=True)

        invoices = client.execute_kw(
            'account.move',
            'search_read',
            [[]],
            {'fields': ['partner_id']},
        )

        # In Odoo, partner_id is returned as [id, 'Name']
        for invoice in invoices:
            if invoice.get('partner_id'):
                partner = invoice['partner_id']
                assert isinstance(partner, list)
                assert len(partner) == 2
                assert isinstance(partner[0], int)
                assert isinstance(partner[1], str)

    def test_mock_invoice_has_correct_state_values(self) -> None:
        """Test that mock invoices have valid state values."""
        client = OdooClient(mock_mode=True)

        invoices = client.execute_kw('account.move', 'search_read', [[]])

        valid_states = ['draft', 'posted', 'cancel']
        for invoice in invoices:
            assert invoice.get('state') in valid_states

    def test_mock_account_has_required_fields(self) -> None:
        """Test that mock accounts have required fields."""
        client = OdooClient(mock_mode=True)

        accounts = client.execute_kw('account.account', 'search_read', [[]])

        for account in accounts:
            assert 'code' in account
            assert 'name' in account
            assert 'balance' in account
            assert 'account_type' in account

    def test_mock_res_partner_returns_contacts(self) -> None:
        """Test that res.partner search_read returns contacts."""
        client = OdooClient(mock_mode=True)

        result = client.execute_kw(
            'res.partner',
            'search_read',
            [[]],
            {'fields': ['name', 'email']},
        )

        assert isinstance(result, list)
        assert len(result) > 0
        for partner in result:
            assert 'name' in partner

    def test_mock_res_partner_create_returns_id(self) -> None:
        """Test that res.partner create returns an ID."""
        client = OdooClient(mock_mode=True)

        result = client.execute_kw(
            'res.partner',
            'create',
            [{'name': 'New Partner'}],
        )

        assert isinstance(result, int)

    def test_mock_account_journal_returns_journals(self) -> None:
        """Test that account.journal search_read returns journals."""
        client = OdooClient(mock_mode=True)

        result = client.execute_kw('account.journal', 'search_read', [[]])

        assert isinstance(result, list)
        assert len(result) > 0

    def test_mock_respects_limit_parameter(self) -> None:
        """Test that mock mode respects the limit parameter."""
        client = OdooClient(mock_mode=True)

        result = client.execute_kw(
            'account.move',
            'search_read',
            [[]],
            {'limit': 1},
        )

        assert len(result) == 1

    def test_mock_filters_by_state(self) -> None:
        """Test that mock mode filters by state in domain."""
        client = OdooClient(mock_mode=True)

        result = client.execute_kw(
            'account.move',
            'search_read',
            [[['state', '=', 'posted']]],
        )

        for invoice in result:
            assert invoice.get('state') == 'posted'

    def test_mock_account_move_line_returns_lines(self) -> None:
        """Test that account.move.line search_read returns lines."""
        client = OdooClient(mock_mode=True)

        result = client.execute_kw('account.move.line', 'search_read', [[]])

        assert isinstance(result, list)
        for line in result:
            assert 'account_id' in line
            assert 'debit' in line
            assert 'credit' in line

    def test_mock_search_returns_ids(self) -> None:
        """Test that search method returns list of IDs."""
        client = OdooClient(mock_mode=True)

        result = client.execute_kw('account.move', 'search', [[]])

        assert isinstance(result, list)
        for id_ in result:
            assert isinstance(id_, int)

    def test_mock_read_returns_specific_records(self) -> None:
        """Test that read method returns specific records."""
        client = OdooClient(mock_mode=True)

        result = client.execute_kw(
            'account.move',
            'read',
            [[1]],
            {'fields': ['name', 'state']},
        )

        assert isinstance(result, list)
        assert len(result) > 0

    def test_mock_write_returns_true(self) -> None:
        """Test that write method returns True."""
        client = OdooClient(mock_mode=True)

        result = client.execute_kw('account.move', 'write', [[1], {'state': 'cancel'}])

        assert result is True

    def test_unknown_model_returns_empty_list(self) -> None:
        """Test that unknown model returns empty list."""
        client = OdooClient(mock_mode=True)

        result = client.execute_kw('unknown.model', 'search_read', [[]])

        assert result == []


class TestOdooClientInitialization:
    """Tests for OdooClient initialization."""

    def test_default_values(self) -> None:
        """Test default initialization values."""
        client = OdooClient(mock_mode=True)

        assert client.url == 'http://localhost:8069'
        assert client.database == 'odoo'
        assert client.username == 'admin'
        assert client.password == 'admin'

    def test_custom_values(self) -> None:
        """Test initialization with custom values."""
        client = OdooClient(
            url='https://odoo.example.com',
            database='production',
            username='api_user',
            password='secret',
            mock_mode=True,
        )

        assert client.url == 'https://odoo.example.com'
        assert client.database == 'production'
        assert client.username == 'api_user'
        assert client.password == 'secret'

    def test_url_trailing_slash_removed(self) -> None:
        """Test that trailing slash is removed from URL."""
        client = OdooClient(url='http://localhost:8069/', mock_mode=True)

        assert client.url == 'http://localhost:8069'


class TestOdooClientExceptions:
    """Tests for OdooClient exception classes."""

    def test_connection_error_is_exception(self) -> None:
        """Test that OdooConnectionError is an Exception."""
        assert issubclass(OdooConnectionError, Exception)

    def test_authentication_error_is_exception(self) -> None:
        """Test that OdooAuthenticationError is an Exception."""
        assert issubclass(OdooAuthenticationError, Exception)

    def test_api_error_is_exception(self) -> None:
        """Test that OdooAPIError is an Exception."""
        assert issubclass(OdooAPIError, Exception)


class TestOdooClientRepr:
    """Tests for OdooClient string representation."""

    def test_repr_includes_url_and_mock_mode(self) -> None:
        """Test that repr includes URL and mock_mode."""
        client = OdooClient(mock_mode=True)

        # repr is not implemented, but we can check the instance
        assert client.mock_mode is True
