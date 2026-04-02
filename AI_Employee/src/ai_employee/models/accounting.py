"""Data models for Odoo accounting objects.

This module defines dataclasses for accounting entities used in
Odoo Community Edition integration. These models represent invoices,
journal entries, and account balances.

All models follow the same patterns as Task and ApprovalRequest:
- ClassVar for valid value lists
- from_dict/to_dict for serialization
- validate() method returning list of errors
- from_frontmatter/to_frontmatter for vault file representation

Usage:
    >>> from ai_employee.models.accounting import Invoice, InvoiceLine
    >>>
    >>> line = InvoiceLine(description='Consulting', quantity=2, unit_price=100.0)
    >>> invoice = Invoice(
    ...     partner_name='Acme Corp',
    ...     invoice_date='2026-01-15',
    ...     amount_total=line.amount,
    ...     lines=[line],
    ... )
    >>> errors = invoice.validate()
"""

from dataclasses import dataclass, field
from typing import Any, ClassVar


@dataclass
class InvoiceLine:
    """Represents a line item on an invoice.

    Attributes:
        description: Description of the product or service.
        quantity: Quantity of items (default 1.0).
        unit_price: Price per unit.
        tax_percent: Tax percentage (default 0.0).
    """

    description: str
    unit_price: float
    quantity: float = 1.0
    tax_percent: float = 0.0

    @property
    def amount(self) -> float:
        """Calculate the line total (quantity * unit_price).

        Returns:
            The total amount for this line before tax.
        """
        return self.quantity * self.unit_price

    @property
    def tax_amount(self) -> float:
        """Calculate the tax amount for this line.

        Returns:
            The tax amount (amount * tax_percent / 100).
        """
        return self.amount * (self.tax_percent / 100)

    @property
    def total_with_tax(self) -> float:
        """Calculate the total including tax.

        Returns:
            The total amount including tax.
        """
        return self.amount + self.tax_amount

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> 'InvoiceLine':
        """Create an InvoiceLine from a dictionary.

        Args:
            data: Dictionary containing line fields.

        Returns:
            InvoiceLine instance.

        Example:
            >>> data = {'description': 'Service', 'quantity': 2, 'unit_price': 50.0}
            >>> line = InvoiceLine.from_dict(data)
            >>> line.amount
            100.0
        """
        return cls(
            description=data.get('description', ''),
            quantity=float(data.get('quantity', 1.0)),
            unit_price=float(data.get('unit_price', 0.0)),
            tax_percent=float(data.get('tax_percent', 0.0)),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a dictionary.

        Returns:
            Dictionary representation.
        """
        return {
            'description': self.description,
            'quantity': self.quantity,
            'unit_price': self.unit_price,
            'tax_percent': self.tax_percent,
        }


@dataclass
class Invoice:
    """Represents an invoice in Odoo.

    In Odoo, invoices are stored in the account.move model with
    move_type='out_invoice' for customer invoices.

    Attributes:
        partner_name: Name of the customer/partner.
        invoice_date: Date of the invoice (YYYY-MM-DD).
        amount_total: Total amount including taxes.
        lines: List of invoice line items.
        invoice_id: Internal invoice identifier (optional).
        partner_email: Partner email address (optional).
        due_date: Payment due date (optional).
        currency: Currency code (default 'USD').
        state: Invoice state (default 'draft').
        odoo_id: Odoo database record ID (optional).
    """

    # Required fields
    partner_name: str
    invoice_date: str
    amount_total: float
    lines: list[InvoiceLine] = field(default_factory=list)

    # Optional fields
    invoice_id: str | None = None
    partner_email: str | None = None
    due_date: str | None = None
    currency: str = 'USD'
    state: str = 'draft'
    odoo_id: int | None = None

    # Class variables for valid values
    VALID_STATES: ClassVar[list[str]] = ['draft', 'posted', 'cancel']
    VALID_CURRENCIES: ClassVar[list[str]] = ['USD', 'EUR', 'GBP', 'CAD', 'AUD']

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> 'Invoice':
        """Create an Invoice from a dictionary.

        Args:
            data: Dictionary containing invoice fields.

        Returns:
            Invoice instance.

        Example:
            >>> data = {
            ...     'partner_name': 'Acme Corp',
            ...     'invoice_date': '2026-01-15',
            ...     'amount_total': 1500.0,
            ...     'lines': [{'description': 'Service', 'unit_price': 1500.0}],
            ... }
            >>> invoice = Invoice.from_dict(data)
            >>> invoice.partner_name
            'Acme Corp'
        """
        lines_data = data.get('lines', [])
        lines = [InvoiceLine.from_dict(line) for line in lines_data]

        return cls(
            partner_name=data.get('partner_name', ''),
            invoice_date=data.get('invoice_date', ''),
            amount_total=float(data.get('amount_total', 0.0)),
            lines=lines,
            invoice_id=data.get('invoice_id'),
            partner_email=data.get('partner_email'),
            due_date=data.get('due_date'),
            currency=data.get('currency', 'USD'),
            state=data.get('state', 'draft'),
            odoo_id=data.get('odoo_id'),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a dictionary.

        Returns:
            Dictionary representation.
        """
        result: dict[str, Any] = {
            'partner_name': self.partner_name,
            'invoice_date': self.invoice_date,
            'amount_total': self.amount_total,
            'currency': self.currency,
            'state': self.state,
            'lines': [line.to_dict() for line in self.lines],
        }

        if self.invoice_id is not None:
            result['invoice_id'] = self.invoice_id
        if self.partner_email is not None:
            result['partner_email'] = self.partner_email
        if self.due_date is not None:
            result['due_date'] = self.due_date
        if self.odoo_id is not None:
            result['odoo_id'] = self.odoo_id

        return result

    def validate(self) -> list[str]:
        """Validate the invoice fields.

        Returns:
            List of validation error messages. Empty if valid.
        """
        errors: list[str] = []

        if not self.partner_name:
            errors.append('partner_name is required')

        if not self.invoice_date:
            errors.append('invoice_date is required')

        if self.state not in self.VALID_STATES:
            errors.append(f'Invalid state: {self.state}. Must be one of {self.VALID_STATES}')

        if self.currency not in self.VALID_CURRENCIES:
            errors.append(
                f'Invalid currency: {self.currency}. Must be one of {self.VALID_CURRENCIES}'
            )

        return errors

    @classmethod
    def from_frontmatter(cls, data: dict[str, Any]) -> 'Invoice':
        """Create an Invoice from frontmatter dictionary.

        Args:
            data: Parsed YAML frontmatter.

        Returns:
            Invoice instance.
        """
        return cls.from_dict(data)

    def to_frontmatter(self) -> dict[str, Any]:
        """Serialize to frontmatter-compatible dictionary.

        Returns:
            Dictionary for YAML frontmatter.
        """
        return self.to_dict()


@dataclass
class JournalEntryLine:
    """Represents a line in a journal entry.

    In double-entry accounting, each line is a debit or credit
    to a specific account. Total debits must equal total credits.

    Attributes:
        account_code: The account code (e.g., '4000' for Sales).
        account_name: Human-readable account name (optional).
        debit: Debit amount (default 0.0).
        credit: Credit amount (default 0.0).
        label: Description for this line (optional).
    """

    account_code: str
    account_name: str | None = None
    debit: float = 0.0
    credit: float = 0.0
    label: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> 'JournalEntryLine':
        """Create a JournalEntryLine from a dictionary.

        Args:
            data: Dictionary containing line fields.

        Returns:
            JournalEntryLine instance.
        """
        return cls(
            account_code=data.get('account_code', ''),
            account_name=data.get('account_name'),
            debit=float(data.get('debit', 0.0)),
            credit=float(data.get('credit', 0.0)),
            label=data.get('label'),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a dictionary.

        Returns:
            Dictionary representation.
        """
        result: dict[str, Any] = {
            'account_code': self.account_code,
            'debit': self.debit,
            'credit': self.credit,
        }

        if self.account_name is not None:
            result['account_name'] = self.account_name
        if self.label is not None:
            result['label'] = self.label

        return result


@dataclass
class JournalEntry:
    """Represents a journal entry in Odoo.

    Journal entries are the core of double-entry accounting.
    Each entry has multiple lines where total debits = total credits.

    Attributes:
        date: Entry date (YYYY-MM-DD).
        lines: List of journal entry lines.
        entry_id: Internal entry identifier (optional).
        ref: Reference/description (optional).
        journal_name: Name of the journal (default 'Miscellaneous').
        state: Entry state (default 'draft').
        odoo_id: Odoo database record ID (optional).
    """

    # Required fields
    date: str
    lines: list[JournalEntryLine] = field(default_factory=list)

    # Optional fields
    entry_id: str | None = None
    ref: str | None = None
    journal_name: str = 'Miscellaneous'
    state: str = 'draft'
    odoo_id: int | None = None

    # Class variables
    VALID_STATES: ClassVar[list[str]] = ['draft', 'posted']

    @property
    def total_debits(self) -> float:
        """Calculate total debit amount.

        Returns:
            Sum of all debit amounts.
        """
        return sum(line.debit for line in self.lines)

    @property
    def total_credits(self) -> float:
        """Calculate total credit amount.

        Returns:
            Sum of all credit amounts.
        """
        return sum(line.credit for line in self.lines)

    @property
    def is_balanced(self) -> bool:
        """Check if the entry is balanced (debits == credits).

        Returns:
            True if total debits equal total credits.
        """
        return abs(self.total_debits - self.total_credits) < 0.01

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> 'JournalEntry':
        """Create a JournalEntry from a dictionary.

        Args:
            data: Dictionary containing entry fields.

        Returns:
            JournalEntry instance.
        """
        lines_data = data.get('lines', [])
        lines = [JournalEntryLine.from_dict(line) for line in lines_data]

        return cls(
            date=data.get('date', ''),
            lines=lines,
            entry_id=data.get('entry_id'),
            ref=data.get('ref'),
            journal_name=data.get('journal_name', 'Miscellaneous'),
            state=data.get('state', 'draft'),
            odoo_id=data.get('odoo_id'),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a dictionary.

        Returns:
            Dictionary representation.
        """
        result: dict[str, Any] = {
            'date': self.date,
            'journal_name': self.journal_name,
            'state': self.state,
            'lines': [line.to_dict() for line in self.lines],
        }

        if self.entry_id is not None:
            result['entry_id'] = self.entry_id
        if self.ref is not None:
            result['ref'] = self.ref
        if self.odoo_id is not None:
            result['odoo_id'] = self.odoo_id

        return result

    def validate(self) -> list[str]:
        """Validate the journal entry.

        Returns:
            List of validation error messages. Empty if valid.
        """
        errors: list[str] = []

        if not self.date:
            errors.append('date is required')

        if self.state not in self.VALID_STATES:
            errors.append(f'Invalid state: {self.state}. Must be one of {self.VALID_STATES}')

        if not self.is_balanced:
            errors.append(
                f'Entry is not balanced: debits={self.total_debits}, credits={self.total_credits}'
            )

        if not self.lines:
            errors.append('At least one line is required')

        return errors

    @classmethod
    def from_frontmatter(cls, data: dict[str, Any]) -> 'JournalEntry':
        """Create a JournalEntry from frontmatter dictionary.

        Args:
            data: Parsed YAML frontmatter.

        Returns:
            JournalEntry instance.
        """
        return cls.from_dict(data)

    def to_frontmatter(self) -> dict[str, Any]:
        """Serialize to frontmatter-compatible dictionary.

        Returns:
            Dictionary for YAML frontmatter.
        """
        return self.to_dict()


@dataclass
class AccountBalance:
    """Represents an account balance from the chart of accounts.

    Used for financial reporting and the CEO Briefing integration.

    Attributes:
        account_code: The account code (e.g., '1000' for Cash).
        account_name: Human-readable account name.
        balance: Current balance (positive or negative).
        account_type: Type of account (asset, liability, etc.).
    """

    account_code: str
    account_name: str
    balance: float
    account_type: str

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> 'AccountBalance':
        """Create an AccountBalance from a dictionary.

        Args:
            data: Dictionary containing account fields.

        Returns:
            AccountBalance instance.
        """
        return cls(
            account_code=data.get('account_code', ''),
            account_name=data.get('account_name', ''),
            balance=float(data.get('balance', 0.0)),
            account_type=data.get('account_type', ''),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a dictionary.

        Returns:
            Dictionary representation.
        """
        return {
            'account_code': self.account_code,
            'account_name': self.account_name,
            'balance': self.balance,
            'account_type': self.account_type,
        }
