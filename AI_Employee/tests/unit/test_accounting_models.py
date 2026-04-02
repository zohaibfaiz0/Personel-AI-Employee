"""Tests for accounting models.

Tests cover Invoice, InvoiceLine, JournalEntry, JournalEntryLine, and AccountBalance
dataclasses including creation, serialization, validation, and frontmatter support.
"""

from __future__ import annotations

from ai_employee.models.accounting import (
    AccountBalance,
    Invoice,
    InvoiceLine,
    JournalEntry,
    JournalEntryLine,
)


class TestInvoiceLine:
    """Tests for InvoiceLine dataclass."""

    def test_create_invoice_line_with_required_fields(self) -> None:
        """Test creating an invoice line with only required fields."""
        line = InvoiceLine(description='Consulting', unit_price=100.0)

        assert line.description == 'Consulting'
        assert line.unit_price == 100.0
        assert line.quantity == 1.0  # default
        assert line.tax_percent == 0.0  # default

    def test_create_invoice_line_with_all_fields(self) -> None:
        """Test creating an invoice line with all fields."""
        line = InvoiceLine(
            description='Development',
            quantity=5.0,
            unit_price=150.0,
            tax_percent=10.0,
        )

        assert line.description == 'Development'
        assert line.quantity == 5.0
        assert line.unit_price == 150.0
        assert line.tax_percent == 10.0

    def test_amount_property(self) -> None:
        """Test the amount property calculation."""
        line = InvoiceLine(description='Test', quantity=3, unit_price=50.0)

        assert line.amount == 150.0

    def test_tax_amount_property(self) -> None:
        """Test the tax_amount property calculation."""
        line = InvoiceLine(
            description='Test',
            quantity=100.0,
            unit_price=1.0,
            tax_percent=20.0,
        )

        assert line.tax_amount == 20.0

    def test_total_with_tax_property(self) -> None:
        """Test the total_with_tax property calculation."""
        line = InvoiceLine(
            description='Test',
            quantity=100.0,
            unit_price=1.0,
            tax_percent=20.0,
        )

        assert line.total_with_tax == 120.0

    def test_from_dict(self) -> None:
        """Test creating InvoiceLine from dictionary."""
        data = {
            'description': 'Service',
            'quantity': 2.5,
            'unit_price': 200.0,
            'tax_percent': 5.0,
        }

        line = InvoiceLine.from_dict(data)

        assert line.description == 'Service'
        assert line.quantity == 2.5
        assert line.unit_price == 200.0
        assert line.tax_percent == 5.0

    def test_from_dict_with_defaults(self) -> None:
        """Test creating InvoiceLine from dictionary with missing optional fields."""
        data = {'description': 'Service', 'unit_price': 100.0}

        line = InvoiceLine.from_dict(data)

        assert line.quantity == 1.0
        assert line.tax_percent == 0.0

    def test_to_dict(self) -> None:
        """Test serializing InvoiceLine to dictionary."""
        line = InvoiceLine(
            description='Test',
            quantity=2.0,
            unit_price=75.0,
            tax_percent=8.0,
        )

        result = line.to_dict()

        assert result['description'] == 'Test'
        assert result['quantity'] == 2.0
        assert result['unit_price'] == 75.0
        assert result['tax_percent'] == 8.0


class TestInvoice:
    """Tests for Invoice dataclass."""

    def test_create_invoice_with_required_fields(self) -> None:
        """Test creating an invoice with required fields."""
        line = InvoiceLine(description='Service', unit_price=100.0)
        invoice = Invoice(
            partner_name='Acme Corp',
            invoice_date='2026-01-15',
            amount_total=100.0,
            lines=[line],
        )

        assert invoice.partner_name == 'Acme Corp'
        assert invoice.invoice_date == '2026-01-15'
        assert invoice.amount_total == 100.0
        assert len(invoice.lines) == 1
        assert invoice.currency == 'USD'  # default
        assert invoice.state == 'draft'  # default

    def test_create_invoice_with_all_fields(self) -> None:
        """Test creating an invoice with all fields."""
        invoice = Invoice(
            partner_name='Beta Inc',
            invoice_date='2026-02-01',
            amount_total=500.0,
            lines=[],
            invoice_id='INV-001',
            partner_email='billing@beta.com',
            due_date='2026-03-01',
            currency='EUR',
            state='posted',
            odoo_id=42,
        )

        assert invoice.invoice_id == 'INV-001'
        assert invoice.partner_email == 'billing@beta.com'
        assert invoice.due_date == '2026-03-01'
        assert invoice.currency == 'EUR'
        assert invoice.state == 'posted'
        assert invoice.odoo_id == 42

    def test_valid_states_constant(self) -> None:
        """Test VALID_STATES class variable."""
        assert 'draft' in Invoice.VALID_STATES
        assert 'posted' in Invoice.VALID_STATES
        assert 'cancel' in Invoice.VALID_STATES

    def test_valid_currencies_constant(self) -> None:
        """Test VALID_CURRENCIES class variable."""
        assert 'USD' in Invoice.VALID_CURRENCIES
        assert 'EUR' in Invoice.VALID_CURRENCIES
        assert 'GBP' in Invoice.VALID_CURRENCIES

    def test_from_dict(self) -> None:
        """Test creating Invoice from dictionary."""
        data = {
            'partner_name': 'Test Corp',
            'invoice_date': '2026-01-20',
            'amount_total': 750.0,
            'lines': [
                {'description': 'Item 1', 'unit_price': 500.0},
                {'description': 'Item 2', 'unit_price': 250.0},
            ],
            'currency': 'GBP',
            'state': 'posted',
        }

        invoice = Invoice.from_dict(data)

        assert invoice.partner_name == 'Test Corp'
        assert len(invoice.lines) == 2
        assert invoice.currency == 'GBP'
        assert invoice.state == 'posted'

    def test_to_dict(self) -> None:
        """Test serializing Invoice to dictionary."""
        line = InvoiceLine(description='Service', unit_price=100.0)
        invoice = Invoice(
            partner_name='Test',
            invoice_date='2026-01-15',
            amount_total=100.0,
            lines=[line],
            invoice_id='INV-001',
        )

        result = invoice.to_dict()

        assert result['partner_name'] == 'Test'
        assert result['invoice_id'] == 'INV-001'
        assert len(result['lines']) == 1

    def test_to_dict_excludes_none_values(self) -> None:
        """Test that to_dict excludes None optional fields."""
        invoice = Invoice(
            partner_name='Test',
            invoice_date='2026-01-15',
            amount_total=100.0,
            lines=[],
        )

        result = invoice.to_dict()

        assert 'invoice_id' not in result
        assert 'partner_email' not in result
        assert 'odoo_id' not in result

    def test_validate_valid_invoice(self) -> None:
        """Test validation of a valid invoice."""
        invoice = Invoice(
            partner_name='Valid Corp',
            invoice_date='2026-01-15',
            amount_total=100.0,
            lines=[],
        )

        errors = invoice.validate()

        assert errors == []

    def test_validate_missing_partner_name(self) -> None:
        """Test validation catches missing partner_name."""
        invoice = Invoice(
            partner_name='',
            invoice_date='2026-01-15',
            amount_total=100.0,
            lines=[],
        )

        errors = invoice.validate()

        assert any('partner_name' in e for e in errors)

    def test_validate_missing_invoice_date(self) -> None:
        """Test validation catches missing invoice_date."""
        invoice = Invoice(
            partner_name='Test',
            invoice_date='',
            amount_total=100.0,
            lines=[],
        )

        errors = invoice.validate()

        assert any('invoice_date' in e for e in errors)

    def test_validate_invalid_state(self) -> None:
        """Test validation catches invalid state."""
        invoice = Invoice(
            partner_name='Test',
            invoice_date='2026-01-15',
            amount_total=100.0,
            lines=[],
            state='invalid_state',
        )

        errors = invoice.validate()

        assert any('state' in e for e in errors)

    def test_validate_invalid_currency(self) -> None:
        """Test validation catches invalid currency."""
        invoice = Invoice(
            partner_name='Test',
            invoice_date='2026-01-15',
            amount_total=100.0,
            lines=[],
            currency='XYZ',
        )

        errors = invoice.validate()

        assert any('currency' in e for e in errors)

    def test_from_frontmatter(self) -> None:
        """Test creating Invoice from frontmatter dict."""
        data = {
            'partner_name': 'Partner',
            'invoice_date': '2026-03-01',
            'amount_total': 500.0,
            'lines': [{'description': 'Service', 'unit_price': 500.0}],
        }

        invoice = Invoice.from_frontmatter(data)

        assert invoice.partner_name == 'Partner'

    def test_to_frontmatter(self) -> None:
        """Test serializing Invoice to frontmatter dict."""
        invoice = Invoice(
            partner_name='Test',
            invoice_date='2026-01-15',
            amount_total=100.0,
            lines=[],
        )

        result = invoice.to_frontmatter()

        assert result['partner_name'] == 'Test'


class TestJournalEntryLine:
    """Tests for JournalEntryLine dataclass."""

    def test_create_journal_entry_line(self) -> None:
        """Test creating a journal entry line."""
        line = JournalEntryLine(
            account_code='4000',
            account_name='Sales',
            debit=100.0,
            credit=0.0,
            label='Test entry',
        )

        assert line.account_code == '4000'
        assert line.account_name == 'Sales'
        assert line.debit == 100.0
        assert line.credit == 0.0
        assert line.label == 'Test entry'

    def test_create_journal_entry_line_with_defaults(self) -> None:
        """Test creating a line with default values."""
        line = JournalEntryLine(account_code='1000')

        assert line.debit == 0.0
        assert line.credit == 0.0
        assert line.account_name is None
        assert line.label is None

    def test_from_dict(self) -> None:
        """Test creating JournalEntryLine from dictionary."""
        data = {
            'account_code': '1200',
            'account_name': 'AR',
            'debit': 500.0,
            'credit': 0.0,
            'label': 'Invoice payment',
        }

        line = JournalEntryLine.from_dict(data)

        assert line.account_code == '1200'
        assert line.debit == 500.0

    def test_to_dict(self) -> None:
        """Test serializing JournalEntryLine to dictionary."""
        line = JournalEntryLine(
            account_code='2000',
            debit=0.0,
            credit=100.0,
        )

        result = line.to_dict()

        assert result['account_code'] == '2000'
        assert result['debit'] == 0.0
        assert result['credit'] == 100.0

    def test_to_dict_excludes_none_values(self) -> None:
        """Test that to_dict excludes None optional fields."""
        line = JournalEntryLine(account_code='1000')

        result = line.to_dict()

        assert 'account_name' not in result
        assert 'label' not in result


class TestJournalEntry:
    """Tests for JournalEntry dataclass."""

    def test_create_journal_entry(self) -> None:
        """Test creating a journal entry."""
        entry = JournalEntry(
            date='2026-01-15',
            lines=[
                JournalEntryLine(account_code='1000', debit=100.0),
                JournalEntryLine(account_code='4000', credit=100.0),
            ],
        )

        assert entry.date == '2026-01-15'
        assert len(entry.lines) == 2
        assert entry.journal_name == 'Miscellaneous'  # default
        assert entry.state == 'draft'  # default

    def test_create_journal_entry_with_all_fields(self) -> None:
        """Test creating a journal entry with all fields."""
        entry = JournalEntry(
            date='2026-02-01',
            lines=[],
            entry_id='JE-001',
            ref='Monthly adjustment',
            journal_name='General',
            state='posted',
            odoo_id=10,
        )

        assert entry.entry_id == 'JE-001'
        assert entry.ref == 'Monthly adjustment'
        assert entry.journal_name == 'General'
        assert entry.state == 'posted'
        assert entry.odoo_id == 10

    def test_total_debits(self) -> None:
        """Test total_debits property."""
        entry = JournalEntry(
            date='2026-01-15',
            lines=[
                JournalEntryLine(account_code='1000', debit=100.0),
                JournalEntryLine(account_code='1200', debit=50.0),
            ],
        )

        assert entry.total_debits == 150.0

    def test_total_credits(self) -> None:
        """Test total_credits property."""
        entry = JournalEntry(
            date='2026-01-15',
            lines=[
                JournalEntryLine(account_code='4000', credit=100.0),
                JournalEntryLine(account_code='5000', credit=50.0),
            ],
        )

        assert entry.total_credits == 150.0

    def test_is_balanced_true(self) -> None:
        """Test is_balanced property when balanced."""
        entry = JournalEntry(
            date='2026-01-15',
            lines=[
                JournalEntryLine(account_code='1000', debit=100.0),
                JournalEntryLine(account_code='4000', credit=100.0),
            ],
        )

        assert entry.is_balanced is True

    def test_is_balanced_false(self) -> None:
        """Test is_balanced property when not balanced."""
        entry = JournalEntry(
            date='2026-01-15',
            lines=[
                JournalEntryLine(account_code='1000', debit=100.0),
                JournalEntryLine(account_code='4000', credit=50.0),
            ],
        )

        assert entry.is_balanced is False

    def test_valid_states_constant(self) -> None:
        """Test VALID_STATES class variable."""
        assert 'draft' in JournalEntry.VALID_STATES
        assert 'posted' in JournalEntry.VALID_STATES

    def test_from_dict(self) -> None:
        """Test creating JournalEntry from dictionary."""
        data = {
            'date': '2026-03-01',
            'lines': [
                {'account_code': '1000', 'debit': 200.0},
                {'account_code': '4000', 'credit': 200.0},
            ],
            'ref': 'Test entry',
        }

        entry = JournalEntry.from_dict(data)

        assert entry.date == '2026-03-01'
        assert len(entry.lines) == 2
        assert entry.ref == 'Test entry'

    def test_to_dict(self) -> None:
        """Test serializing JournalEntry to dictionary."""
        entry = JournalEntry(
            date='2026-01-15',
            lines=[JournalEntryLine(account_code='1000', debit=100.0)],
            ref='Test',
        )

        result = entry.to_dict()

        assert result['date'] == '2026-01-15'
        assert result['ref'] == 'Test'
        assert len(result['lines']) == 1

    def test_validate_valid_entry(self) -> None:
        """Test validation of a valid journal entry."""
        entry = JournalEntry(
            date='2026-01-15',
            lines=[
                JournalEntryLine(account_code='1000', debit=100.0),
                JournalEntryLine(account_code='4000', credit=100.0),
            ],
        )

        errors = entry.validate()

        assert errors == []

    def test_validate_missing_date(self) -> None:
        """Test validation catches missing date."""
        entry = JournalEntry(
            date='',
            lines=[
                JournalEntryLine(account_code='1000', debit=100.0),
                JournalEntryLine(account_code='4000', credit=100.0),
            ],
        )

        errors = entry.validate()

        assert any('date' in e for e in errors)

    def test_validate_invalid_state(self) -> None:
        """Test validation catches invalid state."""
        entry = JournalEntry(
            date='2026-01-15',
            lines=[],
            state='invalid',
        )

        errors = entry.validate()

        assert any('state' in e for e in errors)

    def test_validate_not_balanced(self) -> None:
        """Test validation catches unbalanced entry."""
        entry = JournalEntry(
            date='2026-01-15',
            lines=[
                JournalEntryLine(account_code='1000', debit=100.0),
                JournalEntryLine(account_code='4000', credit=50.0),
            ],
        )

        errors = entry.validate()

        assert any('balanced' in e for e in errors)

    def test_validate_empty_lines(self) -> None:
        """Test validation catches empty lines."""
        entry = JournalEntry(date='2026-01-15', lines=[])

        errors = entry.validate()

        assert any('line' in e for e in errors)

    def test_from_frontmatter(self) -> None:
        """Test creating JournalEntry from frontmatter dict."""
        data = {
            'date': '2026-03-01',
            'lines': [
                {'account_code': '1000', 'debit': 100.0},
                {'account_code': '4000', 'credit': 100.0},
            ],
        }

        entry = JournalEntry.from_frontmatter(data)

        assert entry.date == '2026-03-01'

    def test_to_frontmatter(self) -> None:
        """Test serializing JournalEntry to frontmatter dict."""
        entry = JournalEntry(date='2026-01-15', lines=[])

        result = entry.to_frontmatter()

        assert result['date'] == '2026-01-15'


class TestAccountBalance:
    """Tests for AccountBalance dataclass."""

    def test_create_account_balance(self) -> None:
        """Test creating an account balance."""
        balance = AccountBalance(
            account_code='1000',
            account_name='Cash',
            balance=5000.0,
            account_type='asset_cash',
        )

        assert balance.account_code == '1000'
        assert balance.account_name == 'Cash'
        assert balance.balance == 5000.0
        assert balance.account_type == 'asset_cash'

    def test_from_dict(self) -> None:
        """Test creating AccountBalance from dictionary."""
        data = {
            'account_code': '1200',
            'account_name': 'Accounts Receivable',
            'balance': 3500.0,
            'account_type': 'asset_receivable',
        }

        balance = AccountBalance.from_dict(data)

        assert balance.account_code == '1200'
        assert balance.balance == 3500.0

    def test_to_dict(self) -> None:
        """Test serializing AccountBalance to dictionary."""
        balance = AccountBalance(
            account_code='2000',
            account_name='Accounts Payable',
            balance=-1500.0,
            account_type='liability_payable',
        )

        result = balance.to_dict()

        assert result['account_code'] == '2000'
        assert result['balance'] == -1500.0
        assert result['account_type'] == 'liability_payable'
