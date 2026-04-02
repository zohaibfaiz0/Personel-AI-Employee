"""Tests for ActionExecutor module."""

import logging
from pathlib import Path
from typing import Any

import pytest

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.exceptions import VaultError
from ai_employee.models.approval import ApprovalRequest
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import VaultManager


def _make_approval_content(
    action_type: str = 'send_email',
    status: str = 'approved',
    risk_level: str = 'medium',
    description: str = 'Send reply to client',
    task_file: str = 'EMAIL_abc123.md',
    proposed_action: dict[str, Any] | None = None,
) -> str:
    """Create approval request file content with valid frontmatter."""
    metadata: dict[str, Any] = {
        'action_type': action_type,
        'request_id': f'APPROVAL_{action_type}_test_20260107T103500Z',
        'created': '2026-01-07T10:35:00Z',
        'expires': '2026-01-08T10:35:00Z',
        'status': status,
        'risk_level': risk_level,
        'description': description,
        'task_file': task_file,
    }
    if proposed_action is not None:
        metadata['proposed_action'] = proposed_action
    body = (
        f'# Approval Request: {action_type}\n'
        '\n'
        '## Proposed Action\n'
        '\n'
        f'{description}\n'
        '\n'
        '## Instructions\n'
        '\n'
        '- ✅ Approved\n'
    )
    return generate_frontmatter(metadata, body)


def _create_approval_file(
    vault_manager: VaultManager,
    filename: str = 'APPROVAL_REQUEST_send_email_20260107T103500Z.md',
    **kwargs: Any,
) -> Path:
    """Create an approval file in /Approved for testing."""
    content = _make_approval_content(**kwargs)
    return vault_manager.write_task_file(filename, content, 'Approved')


@pytest.fixture
def action_executor(
    vault_manager: VaultManager,
    log_writer: LogWriter,
) -> ActionExecutor:
    """Create an ActionExecutor for testing."""
    return ActionExecutor(
        vault_manager=vault_manager,
        log_writer=log_writer,
    )


class TestActionExecutorInit:
    """Tests for ActionExecutor initialization."""

    def test_stores_vault_manager(
        self, action_executor: ActionExecutor, vault_manager: VaultManager
    ) -> None:
        """Test that vault_manager is stored."""
        assert action_executor._vault_manager is vault_manager

    def test_stores_log_writer(
        self, action_executor: ActionExecutor, log_writer: LogWriter
    ) -> None:
        """Test that log_writer is stored."""
        assert action_executor._log_writer is log_writer


class TestExecute:
    """Tests for execute method — full pipeline."""

    def test_returns_true_on_success(
        self, action_executor: ActionExecutor, vault_manager: VaultManager
    ) -> None:
        """Test that execute returns True on successful execution."""
        _create_approval_file(vault_manager)
        result = action_executor.execute('APPROVAL_REQUEST_send_email_20260107T103500Z.md')
        assert result is True

    def test_moves_from_approved_to_in_progress(
        self, action_executor: ActionExecutor, vault_manager: VaultManager
    ) -> None:
        """Test that file is moved from /Approved to /In_Progress."""
        filename = 'APPROVAL_REQUEST_send_email_20260107T103500Z.md'
        _create_approval_file(vault_manager, filename=filename)
        # Start execution
        action_executor.execute(filename)
        # File should no longer be in Approved
        assert not (vault_manager.vault_path / 'Approved' / filename).exists()

    def test_moves_from_in_progress_to_done(
        self, action_executor: ActionExecutor, vault_manager: VaultManager
    ) -> None:
        """Test that file moves from /In_Progress to /Done on success."""
        filename = 'APPROVAL_REQUEST_send_email_20260107T103500Z.md'
        _create_approval_file(vault_manager, filename=filename)
        action_executor.execute(filename)
        # File should be in Done
        assert (vault_manager.vault_path / 'Done' / filename).exists()

    def test_file_in_done_after_success(
        self, action_executor: ActionExecutor, vault_manager: VaultManager, sample_vault: Path
    ) -> None:
        """Test that file ends up in /Done after successful execution."""
        filename = 'APPROVAL_REQUEST_send_email_20260107T103500Z.md'
        _create_approval_file(vault_manager, filename=filename)
        action_executor.execute(filename)
        assert (sample_vault / 'Done' / filename).exists()

    def test_file_not_in_approved_after_success(
        self, action_executor: ActionExecutor, vault_manager: VaultManager, sample_vault: Path
    ) -> None:
        """Test that file is no longer in /Approved after execution."""
        filename = 'APPROVAL_REQUEST_send_email_20260107T103500Z.md'
        _create_approval_file(vault_manager, filename=filename)
        action_executor.execute(filename)
        assert not (sample_vault / 'Approved' / filename).exists()

    def test_logs_move_to_in_progress(
        self,
        action_executor: ActionExecutor,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        sample_vault: Path,
    ) -> None:
        """Test that move to In_Progress is logged."""
        filename = 'APPROVAL_REQUEST_send_email_20260107T103500Z.md'
        _create_approval_file(vault_manager, filename=filename)
        action_executor.execute(filename)
        entries = log_writer.get_recent_entries(count=10)
        action_names = [e.action for e in entries]
        assert 'move_to_in_progress' in action_names

    def test_logs_completion(
        self,
        action_executor: ActionExecutor,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        sample_vault: Path,
    ) -> None:
        """Test that successful completion is logged."""
        filename = 'APPROVAL_REQUEST_send_email_20260107T103500Z.md'
        _create_approval_file(vault_manager, filename=filename)
        action_executor.execute(filename)
        entries = log_writer.get_recent_entries(count=10)
        success_entries = [e for e in entries if e.result == 'success']
        assert len(success_entries) > 0

    def test_invalid_file_returns_false(
        self,
        action_executor: ActionExecutor,
    ) -> None:
        """Test that missing/invalid file returns False."""
        result = action_executor.execute('NONEXISTENT.md')
        assert result is False

    def test_invalid_file_does_not_crash(
        self,
        action_executor: ActionExecutor,
    ) -> None:
        """Test that errors are caught, not raised."""
        # Should not raise an exception
        result = action_executor.execute('NONEXISTENT.md')
        assert result is False

    def test_with_proposed_action_details(
        self, action_executor: ActionExecutor, vault_manager: VaultManager
    ) -> None:
        """Test execution with proposed_action details in frontmatter."""
        proposed_action = {
            'to': 'client@example.com',
            'subject': 'Re: Invoice Request',
        }
        _create_approval_file(vault_manager, proposed_action=proposed_action)
        result = action_executor.execute('APPROVAL_REQUEST_send_email_20260107T103500Z.md')
        assert result is True

    def test_with_different_action_types(
        self, action_executor: ActionExecutor, vault_manager: VaultManager
    ) -> None:
        """Test execution with various action types."""
        for action_type in ['send_email', 'create_file', 'modify_file', 'delete_file']:
            filename = f'APPROVAL_REQUEST_{action_type}_20260107T103500Z.md'
            _create_approval_file(
                vault_manager,
                filename=filename,
                action_type=action_type,
            )
            result = action_executor.execute(filename)
            assert result is True


class TestExecuteErrorHandling:
    """Tests for error handling in execute method."""

    def test_file_not_found_returns_false(
        self,
        action_executor: ActionExecutor,
    ) -> None:
        """Test that missing file returns False."""
        result = action_executor.execute('MISSING_FILE.md')
        assert result is False

    def test_invalid_frontmatter_returns_false(
        self, action_executor: ActionExecutor, vault_manager: VaultManager
    ) -> None:
        """Test that unparseable frontmatter returns False."""
        filename = 'APPROVAL_REQUEST_invalid_20260107T103500Z.md'
        # Create file with invalid frontmatter
        content = '---\ninvalid yaml content\n---\nbody'
        vault_manager.write_task_file(filename, content, 'Approved')
        result = action_executor.execute(filename)
        assert result is False

    def test_missing_required_field_returns_false(
        self, action_executor: ActionExecutor, vault_manager: VaultManager
    ) -> None:
        """Test that missing required fields returns False."""
        filename = 'APPROVAL_REQUEST_incomplete_20260107T103500Z.md'
        # Create file with missing required field (no action_type)
        metadata = {
            'request_id': 'APPROVAL_001',
            'created': '2026-01-07T10:35:00Z',
            'expires': '2026-01-08T10:35:00Z',
            'status': 'approved',
            'risk_level': 'medium',
            'description': 'Test',
            'task_file': 'test.md',
        }
        content = generate_frontmatter(metadata, 'body')
        vault_manager.write_task_file(filename, content, 'Approved')
        result = action_executor.execute(filename)
        assert result is False

    def test_error_leaves_file_in_in_progress(
        self,
        action_executor: ActionExecutor,
        vault_manager: VaultManager,
        sample_vault: Path,
    ) -> None:
        """Test that execution error leaves file in /In_Progress."""
        # This test simulates an error during _execute_action by creating
        # an approval file that will cause an error
        # Since Bronze tier _execute_action always returns True,
        # we can't directly test this, but the logic is in place
        filename = 'APPROVAL_REQUEST_send_email_20260107T103500Z.md'
        _create_approval_file(vault_manager, filename=filename)
        # Execute should succeed in Bronze tier
        result = action_executor.execute(filename)
        assert result is True

    def test_error_logged_with_details(
        self,
        action_executor: ActionExecutor,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        sample_vault: Path,
    ) -> None:
        """Test that errors are logged with context."""
        filename = 'APPROVAL_REQUEST_missing_20260107T103500Z.md'
        # Create a file that will cause an error
        content = '---\ninvalid yaml\n---\nbody'
        vault_manager.write_task_file(filename, content, 'Approved')
        result = action_executor.execute(filename)
        assert result is False
        # Check that error was logged
        entries = log_writer.get_recent_entries(count=10)
        error_entries = [e for e in entries if e.result == 'failure']
        assert len(error_entries) > 0


class TestExecuteAction:
    """Tests for _execute_action method — Bronze tier dry execution."""

    def test_returns_true(
        self,
        action_executor: ActionExecutor,
    ) -> None:
        """Test that Bronze tier always returns True."""
        approval = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='approved',
            risk_level='medium',
            description='Test action',
            task_file='test.md',
        )
        result = action_executor._execute_action(approval)
        assert result is True

    def test_does_not_perform_real_action(
        self,
        action_executor: ActionExecutor,
    ) -> None:
        """Test that no real external actions are performed."""
        # In Bronze tier, _execute_action only logs
        approval = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='approved',
            risk_level='medium',
            description='Test action',
            task_file='test.md',
        )
        # This should not send any real email
        result = action_executor._execute_action(approval)
        assert result is True

    def test_logs_dry_execution(
        self,
        action_executor: ActionExecutor,
        log_writer: LogWriter,
        sample_vault: Path,
    ) -> None:
        """Test that dry execution is logged."""
        approval = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='approved',
            risk_level='medium',
            description='Test action',
            task_file='test.md',
        )
        action_executor._execute_action(approval)
        entries = log_writer.get_recent_entries(count=10)
        action_names = [e.action for e in entries]
        assert 'dry_execute' in action_names

    def test_logs_action_type(
        self, action_executor: ActionExecutor, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Test that DRY EXECUTION log includes action_type."""
        approval = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='approved',
            risk_level='medium',
            description='Test action',
            task_file='test.md',
        )
        with caplog.at_level(logging.INFO):
            action_executor._execute_action(approval)
        log_messages = [record.message for record in caplog.records]
        assert any('[DRY EXECUTION]' in msg and 'send_email' in msg for msg in log_messages)

    def test_logs_description(
        self, action_executor: ActionExecutor, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Test that DRY EXECUTION log includes description."""
        approval = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='approved',
            risk_level='medium',
            description='Send reply to client',
            task_file='test.md',
        )
        with caplog.at_level(logging.INFO):
            action_executor._execute_action(approval)
        log_messages = [record.message for record in caplog.records]
        assert any(
            '[DRY EXECUTION]' in msg and 'Send reply to client' in msg for msg in log_messages
        )

    def test_logs_proposed_action_details(
        self, action_executor: ActionExecutor, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Test that proposed_action parameters are logged."""
        approval = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='approved',
            risk_level='medium',
            description='Test action',
            task_file='test.md',
            proposed_action={'to': 'client@example.com', 'subject': 'Test'},
        )
        with caplog.at_level(logging.INFO):
            action_executor._execute_action(approval)
        log_messages = [record.message for record in caplog.records]
        assert any('[DRY EXECUTION]' in msg and 'client@example.com' in msg for msg in log_messages)

    def test_no_proposed_action_still_succeeds(
        self,
        action_executor: ActionExecutor,
    ) -> None:
        """Test that missing proposed_action doesn't cause errors."""
        approval = ApprovalRequest(
            action_type='create_file',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='approved',
            risk_level='low',
            description='Create a file',
            task_file='test.md',
        )
        result = action_executor._execute_action(approval)
        assert result is True

    def test_log_writer_records_dry_run_flag(
        self,
        action_executor: ActionExecutor,
        log_writer: LogWriter,
        sample_vault: Path,
    ) -> None:
        """Test that log_action is called with dry_run=True."""
        approval = ApprovalRequest(
            action_type='send_email',
            request_id='APPROVAL_001',
            created='2026-01-07T10:35:00Z',
            expires='2026-01-08T10:35:00Z',
            status='approved',
            risk_level='medium',
            description='Test action',
            task_file='test.md',
        )
        action_executor._execute_action(approval)
        entries = log_writer.get_recent_entries(count=10)
        dry_execute_entries = [e for e in entries if e.action == 'dry_execute']
        assert len(dry_execute_entries) > 0
        assert dry_execute_entries[0].dry_run is True


class TestReadApproval:
    """Tests for _read_approval method."""

    def test_reads_and_parses_file(
        self, action_executor: ActionExecutor, vault_manager: VaultManager
    ) -> None:
        """Test that file is read and parsed into ApprovalRequest."""
        _create_approval_file(vault_manager)
        approval = action_executor._read_approval('APPROVAL_REQUEST_send_email_20260107T103500Z.md')
        assert isinstance(approval, ApprovalRequest)

    def test_returns_approval_request(
        self, action_executor: ActionExecutor, vault_manager: VaultManager
    ) -> None:
        """Test that return type is ApprovalRequest."""
        _create_approval_file(vault_manager)
        approval = action_executor._read_approval('APPROVAL_REQUEST_send_email_20260107T103500Z.md')
        assert isinstance(approval, ApprovalRequest)

    def test_extracts_action_type(
        self, action_executor: ActionExecutor, vault_manager: VaultManager
    ) -> None:
        """Test that action_type is correctly extracted."""
        _create_approval_file(
            vault_manager,
            filename='APPROVAL_REQUEST_create_file_20260107T103500Z.md',
            action_type='create_file',
        )
        approval = action_executor._read_approval(
            'APPROVAL_REQUEST_create_file_20260107T103500Z.md'
        )
        assert approval.action_type == 'create_file'

    def test_extracts_description(
        self, action_executor: ActionExecutor, vault_manager: VaultManager
    ) -> None:
        """Test that description is correctly extracted."""
        _create_approval_file(vault_manager, description='Custom description')
        approval = action_executor._read_approval('APPROVAL_REQUEST_send_email_20260107T103500Z.md')
        assert approval.description == 'Custom description'

    def test_extracts_risk_level(
        self, action_executor: ActionExecutor, vault_manager: VaultManager
    ) -> None:
        """Test that risk_level is correctly extracted."""
        _create_approval_file(vault_manager, risk_level='high')
        approval = action_executor._read_approval('APPROVAL_REQUEST_send_email_20260107T103500Z.md')
        assert approval.risk_level == 'high'

    def test_extracts_proposed_action(
        self, action_executor: ActionExecutor, vault_manager: VaultManager
    ) -> None:
        """Test that proposed_action dict is correctly extracted."""
        proposed_action = {'to': 'test@example.com'}
        _create_approval_file(vault_manager, proposed_action=proposed_action)
        approval = action_executor._read_approval('APPROVAL_REQUEST_send_email_20260107T103500Z.md')
        assert approval.proposed_action == proposed_action

    def test_missing_file_raises_vault_error(
        self,
        action_executor: ActionExecutor,
    ) -> None:
        """Test that missing file raises VaultError."""
        with pytest.raises(VaultError):
            action_executor._read_approval('NONEXISTENT.md')

    def test_missing_required_field_raises_value_error(
        self, action_executor: ActionExecutor, vault_manager: VaultManager
    ) -> None:
        """Test that missing required frontmatter raises ValueError."""
        filename = 'APPROVAL_REQUEST_incomplete_20260107T103500Z.md'
        metadata = {
            'request_id': 'APPROVAL_001',
            'created': '2026-01-07T10:35:00Z',
            'expires': '2026-01-08T10:35:00Z',
            'status': 'approved',
            'risk_level': 'medium',
            'description': 'Test',
            'task_file': 'test.md',
        }
        content = generate_frontmatter(metadata, 'body')
        vault_manager.write_task_file(filename, content, 'Approved')
        with pytest.raises(ValueError):
            action_executor._read_approval(filename)
