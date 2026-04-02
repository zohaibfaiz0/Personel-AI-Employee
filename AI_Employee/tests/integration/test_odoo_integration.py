"""Integration tests for Odoo accounting workflow.

Tests the complete flow from task creation through execution
for accounting-related actions using the Odoo MCP server.
"""

from __future__ import annotations

import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import pytest

# Set mock mode before imports
os.environ['ODOO_MOCK_MODE'] = 'true'
os.environ['DRY_RUN'] = 'true'

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.models.approval import ApprovalRequest
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import VaultManager


@pytest.fixture
def temp_vault() -> Path:
    """Create a temporary vault directory for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        vault_path = Path(tmpdir)
        yield vault_path


@pytest.fixture
def vault_manager(temp_vault: Path) -> VaultManager:
    """Create a VaultManager with a temporary vault."""
    manager = VaultManager(temp_vault)
    manager.create_structure()
    return manager


@pytest.fixture
def log_writer(temp_vault: Path) -> LogWriter:
    """Create a LogWriter with a temporary vault."""
    return LogWriter(temp_vault / 'Logs')


@pytest.fixture
def executor(vault_manager: VaultManager, log_writer: LogWriter) -> ActionExecutor:
    """Create an ActionExecutor for testing."""
    import gc

    exec_instance = ActionExecutor(vault_manager, log_writer, dry_run=True)
    yield exec_instance
    # Cleanup: shutdown MCP clients to avoid subprocess warnings
    exec_instance.shutdown()
    gc.collect()


class TestCreateInvoiceIntegration:
    """Integration tests for create_invoice action."""

    def test_create_invoice_flow_dry_run(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        executor: ActionExecutor,
    ) -> None:
        """Test the complete create_invoice flow in dry run mode."""
        # Create approval request for create_invoice
        now = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
        approval = ApprovalRequest(
            action_type='create_invoice',
            request_id='APPROVAL_create_invoice_test_001',
            created=now,
            expires='2026-12-31T23:59:59Z',
            status='approved',
            risk_level='medium',
            description='Create invoice for Acme Corp',
            task_file='TASK_test_001.md',
            proposed_action={
                'partner_name': 'Acme Corporation',
                'lines': [
                    {'description': 'Consulting Services', 'quantity': 2, 'unit_price': 500.0}
                ],
                'due_date': '2026-02-15',
                'currency': 'USD',
            },
        )

        # Write approval file to Approved folder
        frontmatter = approval.to_frontmatter()
        from ai_employee.utils.markdown import generate_frontmatter

        content = generate_frontmatter(frontmatter, '# Invoice Creation Request\n')
        approval_file = 'APPROVAL_create_invoice_test_001.md'
        vault_manager.write_task_file(approval_file, content, 'Approved')

        # Execute the approval
        result = executor.execute(approval_file)

        assert result is True

        # Verify file was moved to Done
        done_files = [f.name for f in vault_manager.scan_folder('Done')]
        assert approval_file in done_files

    def test_create_invoice_missing_partner_name_fails(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that create_invoice without partner_name fails validation."""
        import gc

        executor = ActionExecutor(vault_manager, log_writer, dry_run=False)
        try:
            # Create approval without partner_name
            now = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
            approval = ApprovalRequest(
                action_type='create_invoice',
                request_id='APPROVAL_create_invoice_test_002',
                created=now,
                expires='2026-12-31T23:59:59Z',
                status='approved',
                risk_level='medium',
                description='Create invoice',
                task_file='TASK_test_002.md',
                proposed_action={'lines': [{'description': 'Service', 'unit_price': 100.0}]},
            )

            frontmatter = approval.to_frontmatter()
            from ai_employee.utils.markdown import generate_frontmatter

            content = generate_frontmatter(frontmatter, '# Invoice Request\n')
            approval_file = 'APPROVAL_create_invoice_test_002.md'
            vault_manager.write_task_file(approval_file, content, 'Approved')

            # Execute should fail due to missing partner_name
            result = executor.execute(approval_file)

            # File should stay in In_Progress on failure
            assert result is False
            in_progress = [f.name for f in vault_manager.scan_folder('In_Progress')]
            assert approval_file in in_progress
        finally:
            # Cleanup
            executor.shutdown()
            gc.collect()


class TestCreateJournalEntryIntegration:
    """Integration tests for create_journal_entry action."""

    def test_create_journal_entry_balanced_flow(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        executor: ActionExecutor,
    ) -> None:
        """Test balanced journal entry creation flow."""
        now = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
        approval = ApprovalRequest(
            action_type='create_journal_entry',
            request_id='APPROVAL_journal_entry_test_001',
            created=now,
            expires='2026-12-31T23:59:59Z',
            status='approved',
            risk_level='low',
            description='Record monthly depreciation',
            task_file='TASK_journal_001.md',
            proposed_action={
                'date': '2026-01-31',
                'ref': 'Monthly depreciation',
                'journal': 'Miscellaneous',
                'lines': [
                    {'account_code': '6000', 'debit': 500.0, 'label': 'Depreciation expense'},
                    {'account_code': '1500', 'credit': 500.0, 'label': 'Accumulated depreciation'},
                ],
            },
        )

        frontmatter = approval.to_frontmatter()
        from ai_employee.utils.markdown import generate_frontmatter

        content = generate_frontmatter(frontmatter, '# Journal Entry\n')
        approval_file = 'APPROVAL_journal_entry_test_001.md'
        vault_manager.write_task_file(approval_file, content, 'Approved')

        result = executor.execute(approval_file)

        assert result is True
        done_files = [f.name for f in vault_manager.scan_folder('Done')]
        assert approval_file in done_files

    def test_create_journal_entry_unbalanced_fails(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that unbalanced journal entry fails validation."""
        import gc

        executor = ActionExecutor(vault_manager, log_writer, dry_run=False)
        try:
            now = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
            approval = ApprovalRequest(
                action_type='create_journal_entry',
                request_id='APPROVAL_journal_entry_test_002',
                created=now,
                expires='2026-12-31T23:59:59Z',
                status='approved',
                risk_level='low',
                description='Unbalanced entry',
                task_file='TASK_journal_002.md',
                proposed_action={
                    'date': '2026-01-31',
                    'lines': [
                        {'account_code': '1000', 'debit': 100.0},
                        {'account_code': '4000', 'credit': 50.0},  # Unbalanced!
                    ],
                },
            )

            frontmatter = approval.to_frontmatter()
            from ai_employee.utils.markdown import generate_frontmatter

            content = generate_frontmatter(frontmatter, '# Unbalanced Entry\n')
            approval_file = 'APPROVAL_journal_entry_test_002.md'
            vault_manager.write_task_file(approval_file, content, 'Approved')

            result = executor.execute(approval_file)

            # Should fail due to unbalanced entry
            assert result is False
            in_progress = [f.name for f in vault_manager.scan_folder('In_Progress')]
            assert approval_file in in_progress
        finally:
            # Cleanup
            executor.shutdown()
            gc.collect()


class TestApprovalRequestValidation:
    """Tests for ApprovalRequest with new action types."""

    def test_create_invoice_is_valid_action_type(self) -> None:
        """Test that create_invoice is a valid action type."""
        assert 'create_invoice' in ApprovalRequest.VALID_ACTION_TYPES

    def test_create_journal_entry_is_valid_action_type(self) -> None:
        """Test that create_journal_entry is a valid action type."""
        assert 'create_journal_entry' in ApprovalRequest.VALID_ACTION_TYPES

    def test_approval_with_create_invoice_validates(self) -> None:
        """Test that approval with create_invoice validates successfully."""
        approval = ApprovalRequest(
            action_type='create_invoice',
            request_id='TEST_001',
            created='2026-01-01T00:00:00Z',
            expires='2026-12-31T23:59:59Z',
            status='pending',
            risk_level='medium',
            description='Test invoice',
            task_file='test.md',
        )

        errors = approval.validate()
        assert errors == []

    def test_approval_with_create_journal_entry_validates(self) -> None:
        """Test that approval with create_journal_entry validates successfully."""
        approval = ApprovalRequest(
            action_type='create_journal_entry',
            request_id='TEST_002',
            created='2026-01-01T00:00:00Z',
            expires='2026-12-31T23:59:59Z',
            status='pending',
            risk_level='low',
            description='Test journal entry',
            task_file='test.md',
        )

        errors = approval.validate()
        assert errors == []


class TestOdooMCPClientIntegration:
    """Integration tests for MCP client with Odoo server.

    Note: These tests require subprocess communication which can be
    problematic on Windows. They are skipped on Windows platforms.
    """

    @pytest.mark.skipif(
        os.sys.platform == 'win32',
        reason='MCP subprocess tests are unreliable on Windows',
    )
    def test_mcp_client_can_start_odoo_server(self) -> None:
        """Test that MCP client can start the Odoo server subprocess."""
        from ai_employee.mcp.client import MCPClient

        client = MCPClient(
            [os.sys.executable, '-m', 'ai_employee.mcp.servers.odoo_server'],
            timeout=10,
            env={'ODOO_MOCK_MODE': 'true', 'DRY_RUN': 'true'},
        )

        try:
            # Initialize the connection
            info = client.initialize()

            assert 'serverInfo' in info
            assert info['serverInfo']['name'] == 'odoo-accounting-mcp-server'

            # List tools
            tools = client.list_tools()
            assert len(tools) == 6

        finally:
            client.shutdown()

    @pytest.mark.skipif(
        os.sys.platform == 'win32',
        reason='MCP subprocess tests are unreliable on Windows',
    )
    def test_mcp_client_can_call_list_invoices(self) -> None:
        """Test that MCP client can call list_invoices tool."""
        from ai_employee.mcp.client import MCPClient

        client = MCPClient(
            [os.sys.executable, '-m', 'ai_employee.mcp.servers.odoo_server'],
            timeout=10,
            env={'ODOO_MOCK_MODE': 'true', 'DRY_RUN': 'true'},
        )

        try:
            client.initialize()

            result = client.call_tool('list_invoices', {})

            assert 'text' in result
            import json

            data = json.loads(result['text'])
            assert data['status'] == 'success'

        finally:
            client.shutdown()

    @pytest.mark.skipif(
        os.sys.platform == 'win32',
        reason='MCP subprocess tests are unreliable on Windows',
    )
    def test_mcp_client_can_get_financial_summary(self) -> None:
        """Test that MCP client can call get_financial_summary tool."""
        from ai_employee.mcp.client import MCPClient

        client = MCPClient(
            [os.sys.executable, '-m', 'ai_employee.mcp.servers.odoo_server'],
            timeout=10,
            env={'ODOO_MOCK_MODE': 'true', 'DRY_RUN': 'true'},
        )

        try:
            client.initialize()

            result = client.call_tool('get_financial_summary', {'period': 'month'})

            assert 'text' in result
            import json

            data = json.loads(result['text'])
            assert data['status'] == 'success'
            assert 'summary' in data

        finally:
            client.shutdown()
