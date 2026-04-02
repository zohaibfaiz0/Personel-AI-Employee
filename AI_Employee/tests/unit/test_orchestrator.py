"""Tests for Orchestrator module."""

import os
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.exceptions import ConfigurationError
from ai_employee.orchestrator.orchestrator import Orchestrator
from ai_employee.reasoning.claude_interface import ReasoningResult
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter
from ai_employee.utils.vault import VaultManager


def _make_task_content(
    task_type: str = 'email',
    priority: str = 'medium',
    subject: str = 'Test Task',
    status: str = 'pending',
) -> str:
    """Create task file content with valid frontmatter."""
    metadata: dict[str, Any] = {
        'type': task_type,
        'created': '2026-01-07T10:30:00Z',
        'status': status,
        'priority': priority,
        'source': 'test',
        'subject': subject,
    }
    body = f'# {subject}\n\nTask content here.\n'
    return generate_frontmatter(metadata, body)


def _create_task_file(
    vault_manager: VaultManager,
    folder: str = 'Inbox',
    filename: str = 'EMAIL_test001.md',
    **kwargs: Any,
) -> Path:
    """Create a task file in the specified folder for testing."""
    content = _make_task_content(**kwargs)
    return vault_manager.write_task_file(filename, content, folder)


def _make_approval_content(
    action_type: str = 'send_email',
    status: str = 'pending',
    risk_level: str = 'medium',
    description: str = 'Send reply to client',
    task_file: str = 'EMAIL_test001.md',
    hours_until_expiry: float = 24.0,
) -> str:
    """Create approval request content. Negative hours_until_expiry = already expired."""
    now = datetime.now(UTC)
    created = now.strftime('%Y-%m-%dT%H:%M:%SZ')
    expires = (now + timedelta(hours=hours_until_expiry)).strftime('%Y-%m-%dT%H:%M:%SZ')
    metadata: dict[str, Any] = {
        'action_type': action_type,
        'request_id': f'APPROVAL_{action_type}_test',
        'created': created,
        'expires': expires,
        'status': status,
        'risk_level': risk_level,
        'description': description,
        'task_file': task_file,
    }
    body = f'# Approval Request: {action_type}\n\nPending human review.\n'
    return generate_frontmatter(metadata, body)


def _create_approval_file(
    vault_manager: VaultManager,
    folder: str = 'Pending_Approval',
    filename: str = 'APPROVAL_REQUEST_test.md',
    **kwargs: Any,
) -> Path:
    """Create an approval file in the specified folder for testing."""
    content = _make_approval_content(**kwargs)
    return vault_manager.write_task_file(filename, content, folder)


@pytest.fixture
def mock_claude() -> MagicMock:
    """Create a mock ClaudeInterface that returns a valid ReasoningResult."""
    mock = MagicMock()
    mock.reason_about_task.return_value = ReasoningResult(
        analysis='Email from client requesting invoice.',
        priority_assessment='High priority — client deadline.',
        recommended_actions='1. Send reply with invoice attached.',
        approval_requests=[
            {
                'action_type': 'send_email',
                'description': 'Send reply to client',
                'risk_level': 'medium',
            },
        ],
        raw_response='Raw Claude output here.',
        duration_ms=1500,
    )
    return mock


@pytest.fixture
def mock_approval_handler() -> MagicMock:
    """Create a mock ApprovalHandler."""
    mock = MagicMock()
    mock.create_approval_request.return_value = Path('/tmp/approval.md')
    return mock


@pytest.fixture
def mock_action_executor() -> MagicMock:
    """Create a mock ActionExecutor."""
    mock = MagicMock()
    mock.execute.return_value = True
    return mock


@pytest.fixture
def orchestrator(
    vault_manager: VaultManager,
    log_writer: LogWriter,
    mock_claude: MagicMock,
    mock_approval_handler: MagicMock,
    mock_action_executor: MagicMock,
) -> Orchestrator:
    """Create an Orchestrator instance with mocked dependencies."""
    return Orchestrator(
        vault_manager=vault_manager,
        log_writer=log_writer,
        claude_interface=mock_claude,
        approval_handler=mock_approval_handler,
        action_executor=mock_action_executor,
        scan_interval=1,
        max_items_per_cycle=5,
    )


class TestOrchestratorInit:
    """Tests for Orchestrator initialization."""

    def test_stores_vault_manager(self, orchestrator: Orchestrator) -> None:
        """Test that vault_manager is stored."""
        assert orchestrator._vault_manager is not None

    def test_stores_log_writer(self, orchestrator: Orchestrator) -> None:
        """Test that log_writer is stored."""
        assert orchestrator._log_writer is not None

    def test_stores_claude_interface(self, orchestrator: Orchestrator) -> None:
        """Test that claude_interface is stored."""
        assert orchestrator._claude_interface is not None

    def test_stores_approval_handler(self, orchestrator: Orchestrator) -> None:
        """Test that approval_handler is stored."""
        assert orchestrator._approval_handler is not None

    def test_stores_action_executor(self, orchestrator: Orchestrator) -> None:
        """Test that action_executor is stored."""
        assert orchestrator._action_executor is not None

    def test_default_scan_interval(
        self, vault_manager: VaultManager, log_writer: LogWriter
    ) -> None:
        """Test default scan_interval value."""
        mock_claude = MagicMock()
        mock_handler = MagicMock()
        mock_executor = MagicMock()
        orch = Orchestrator(vault_manager, log_writer, mock_claude, mock_handler, mock_executor)
        assert orch._scan_interval == 10

    def test_custom_scan_interval(self, vault_manager: VaultManager, log_writer: LogWriter) -> None:
        """Test custom scan_interval value."""
        mock_claude = MagicMock()
        mock_handler = MagicMock()
        mock_executor = MagicMock()
        orch = Orchestrator(
            vault_manager, log_writer, mock_claude, mock_handler, mock_executor, scan_interval=30
        )
        assert orch._scan_interval == 30

    def test_default_max_items_per_cycle(
        self, vault_manager: VaultManager, log_writer: LogWriter
    ) -> None:
        """Test default max_items_per_cycle value."""
        mock_claude = MagicMock()
        mock_handler = MagicMock()
        mock_executor = MagicMock()
        orch = Orchestrator(vault_manager, log_writer, mock_claude, mock_handler, mock_executor)
        assert orch._max_items_per_cycle == 5

    def test_custom_max_items_per_cycle(
        self, vault_manager: VaultManager, log_writer: LogWriter
    ) -> None:
        """Test custom max_items_per_cycle value."""
        mock_claude = MagicMock()
        mock_handler = MagicMock()
        mock_executor = MagicMock()
        orch = Orchestrator(
            vault_manager,
            log_writer,
            mock_claude,
            mock_handler,
            mock_executor,
            max_items_per_cycle=10,
        )
        assert orch._max_items_per_cycle == 10

    def test_initial_not_running(self, orchestrator: Orchestrator) -> None:
        """Test that orchestrator is not running initially."""
        assert not orchestrator.is_running

    def test_first_cycle_flag_set(self, orchestrator: Orchestrator) -> None:
        """Test that first_cycle flag is set initially."""
        assert orchestrator._first_cycle is True


class TestProcessInbox:
    """Tests for _process_inbox method."""

    def test_moves_single_file_to_needs_action(self, orchestrator: Orchestrator) -> None:
        """Test that a single file is moved from Inbox to Needs_Action."""
        _create_task_file(orchestrator._vault_manager, 'Inbox', 'EMAIL_test001.md')

        count = orchestrator._process_inbox()

        assert count == 1
        assert (
            orchestrator._vault_manager.vault_path / 'Needs_Action' / 'EMAIL_test001.md'
        ).exists()
        assert not (orchestrator._vault_manager.vault_path / 'Inbox' / 'EMAIL_test001.md').exists()

    def test_moves_multiple_files_to_needs_action(self, orchestrator: Orchestrator) -> None:
        """Test that multiple files are moved from Inbox to Needs_Action."""
        _create_task_file(orchestrator._vault_manager, 'Inbox', 'EMAIL_test001.md')
        _create_task_file(orchestrator._vault_manager, 'Inbox', 'EMAIL_test002.md')
        _create_task_file(orchestrator._vault_manager, 'Inbox', 'EMAIL_test003.md')

        count = orchestrator._process_inbox()

        assert count == 3
        assert (
            orchestrator._vault_manager.vault_path / 'Needs_Action' / 'EMAIL_test001.md'
        ).exists()
        assert (
            orchestrator._vault_manager.vault_path / 'Needs_Action' / 'EMAIL_test002.md'
        ).exists()
        assert (
            orchestrator._vault_manager.vault_path / 'Needs_Action' / 'EMAIL_test003.md'
        ).exists()

    def test_respects_max_items_per_cycle(self, orchestrator: Orchestrator) -> None:
        """Test that only max_items_per_cycle files are processed."""
        orchestrator._max_items_per_cycle = 2
        _create_task_file(orchestrator._vault_manager, 'Inbox', 'EMAIL_test001.md')
        _create_task_file(orchestrator._vault_manager, 'Inbox', 'EMAIL_test002.md')
        _create_task_file(orchestrator._vault_manager, 'Inbox', 'EMAIL_test003.md')

        count = orchestrator._process_inbox()

        assert count == 2
        assert (orchestrator._vault_manager.vault_path / 'Inbox' / 'EMAIL_test003.md').exists()

    def test_returns_zero_when_inbox_empty(self, orchestrator: Orchestrator) -> None:
        """Test that zero is returned when Inbox is empty."""
        count = orchestrator._process_inbox()
        assert count == 0

    def test_handles_move_error_continues_processing(self, orchestrator: Orchestrator) -> None:
        """Test that errors on individual files are logged and skipped."""
        _create_task_file(orchestrator._vault_manager, 'Inbox', 'EMAIL_test001.md')
        _create_task_file(orchestrator._vault_manager, 'Inbox', 'EMAIL_test002.md')

        # Mock move_task to fail on first file
        original_move = orchestrator._vault_manager.move_task
        call_count = [0]

        def failing_move(filename: str, from_folder: str, to_folder: str) -> Path:
            call_count[0] += 1
            if call_count[0] == 1:
                from ai_employee.exceptions import VaultError

                raise VaultError('Test error')
            return original_move(filename, from_folder, to_folder)

        with patch.object(orchestrator._vault_manager, 'move_task', side_effect=failing_move):
            count = orchestrator._process_inbox()

        assert count == 1
        assert (
            orchestrator._vault_manager.vault_path / 'Needs_Action' / 'EMAIL_test002.md'
        ).exists()


class TestProcessNeedsAction:
    """Tests for _process_needs_action method."""

    def test_creates_plan_and_approval(self, orchestrator: Orchestrator) -> None:
        """Test that plan file and approval requests are created."""
        _create_task_file(orchestrator._vault_manager, 'Needs_Action', 'EMAIL_test001.md')

        count = orchestrator._process_needs_action()

        assert count == 1
        assert (orchestrator._vault_manager.vault_path / 'Plans' / 'EMAIL_test001.md').exists()
        assert (orchestrator._vault_manager.vault_path / 'Plans' / 'PLAN_EMAIL_test001.md').exists()
        orchestrator._claude_interface.reason_about_task.assert_called_once()
        orchestrator._approval_handler.create_approval_request.assert_called_once()

    def test_moves_task_to_plans(self, orchestrator: Orchestrator) -> None:
        """Test that original task file is moved to Plans folder."""
        _create_task_file(orchestrator._vault_manager, 'Needs_Action', 'EMAIL_test001.md')

        orchestrator._process_needs_action()

        assert (orchestrator._vault_manager.vault_path / 'Plans' / 'EMAIL_test001.md').exists()
        assert not (
            orchestrator._vault_manager.vault_path / 'Needs_Action' / 'EMAIL_test001.md'
        ).exists()

    def test_creates_multiple_approvals(self, orchestrator: Orchestrator) -> None:
        """Test that multiple approval requests are created."""
        orchestrator._claude_interface.reason_about_task.return_value = ReasoningResult(
            analysis='Analysis of email.',
            priority_assessment='High priority.',
            recommended_actions='Send reply and create document.',
            approval_requests=[
                {'action_type': 'send_email', 'description': 'Reply', 'risk_level': 'medium'},
                {'action_type': 'create_file', 'description': 'Document', 'risk_level': 'low'},
            ],
            raw_response='raw',
            duration_ms=100,
        )
        _create_task_file(orchestrator._vault_manager, 'Needs_Action', 'EMAIL_test001.md')

        orchestrator._process_needs_action()

        assert orchestrator._approval_handler.create_approval_request.call_count == 2

    def test_respects_max_items_per_cycle(self, orchestrator: Orchestrator) -> None:
        """Test that only max_items_per_cycle files are processed."""
        orchestrator._max_items_per_cycle = 1
        _create_task_file(orchestrator._vault_manager, 'Needs_Action', 'EMAIL_test001.md')
        _create_task_file(orchestrator._vault_manager, 'Needs_Action', 'EMAIL_test002.md')

        count = orchestrator._process_needs_action()

        assert count == 1
        assert (
            orchestrator._vault_manager.vault_path / 'Needs_Action' / 'EMAIL_test002.md'
        ).exists()

    def test_handles_claude_failure_skips_file(self, orchestrator: Orchestrator) -> None:
        """Test that Claude failure leaves file in Needs_Action."""
        from ai_employee.exceptions import ReasoningError

        orchestrator._claude_interface.reason_about_task.side_effect = ReasoningError(
            'Claude failed'
        )
        _create_task_file(orchestrator._vault_manager, 'Needs_Action', 'EMAIL_test001.md')

        count = orchestrator._process_needs_action()

        assert count == 0
        assert (
            orchestrator._vault_manager.vault_path / 'Needs_Action' / 'EMAIL_test001.md'
        ).exists()

    def test_returns_zero_when_needs_action_empty(self, orchestrator: Orchestrator) -> None:
        """Test that zero is returned when Needs_Action is empty."""
        count = orchestrator._process_needs_action()
        assert count == 0


class TestProcessApproved:
    """Tests for _process_approved method."""

    def test_executes_approved_action(self, orchestrator: Orchestrator) -> None:
        """Test that approved action is executed."""
        _create_approval_file(orchestrator._vault_manager, 'Approved', 'APPROVAL_REQUEST_test.md')

        count = orchestrator._process_approved()

        assert count == 1
        orchestrator._action_executor.execute.assert_called_once_with('APPROVAL_REQUEST_test.md')

    def test_handles_executor_failure(self, orchestrator: Orchestrator) -> None:
        """Test that executor failure is handled gracefully."""
        orchestrator._action_executor.execute.return_value = False
        _create_approval_file(orchestrator._vault_manager, 'Approved', 'APPROVAL_REQUEST_test.md')

        count = orchestrator._process_approved()

        assert count == 0

    def test_returns_zero_when_approved_empty(self, orchestrator: Orchestrator) -> None:
        """Test that zero is returned when Approved is empty."""
        count = orchestrator._process_approved()
        assert count == 0


class TestCheckExpiredApprovals:
    """Tests for _check_expired_approvals method."""

    def test_moves_expired_approval_to_rejected(self, orchestrator: Orchestrator) -> None:
        """Test that expired approval is moved to Rejected."""
        _create_approval_file(
            orchestrator._vault_manager,
            'Pending_Approval',
            'APPROVAL_REQUEST_expired.md',
            hours_until_expiry=-1,
        )

        count = orchestrator._check_expired_approvals()

        assert count == 1
        assert (
            orchestrator._vault_manager.vault_path / 'Rejected' / 'APPROVAL_REQUEST_expired.md'
        ).exists()

    def test_sets_rejected_reason(self, orchestrator: Orchestrator) -> None:
        """Test that rejected_reason is set to 'expired'."""
        _create_approval_file(
            orchestrator._vault_manager,
            'Pending_Approval',
            'APPROVAL_REQUEST_expired.md',
            hours_until_expiry=-1,
        )

        orchestrator._check_expired_approvals()

        rejected_file = (
            orchestrator._vault_manager.vault_path / 'Rejected' / 'APPROVAL_REQUEST_expired.md'
        )
        content = rejected_file.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)
        assert metadata.get('rejected_reason') == 'expired'

    def test_ignores_non_expired_approval(self, orchestrator: Orchestrator) -> None:
        """Test that non-expired approval is not moved."""
        _create_approval_file(
            orchestrator._vault_manager,
            'Pending_Approval',
            'APPROVAL_REQUEST_valid.md',
            hours_until_expiry=24,
        )

        count = orchestrator._check_expired_approvals()

        assert count == 0
        assert (
            orchestrator._vault_manager.vault_path
            / 'Pending_Approval'
            / 'APPROVAL_REQUEST_valid.md'
        ).exists()

    def test_returns_zero_when_pending_approval_empty(self, orchestrator: Orchestrator) -> None:
        """Test that zero is returned when Pending_Approval is empty."""
        count = orchestrator._check_expired_approvals()
        assert count == 0


class TestRecoverInProgress:
    """Tests for _recover_in_progress method."""

    def test_moves_orphaned_file_to_needs_action(self, orchestrator: Orchestrator) -> None:
        """Test that orphaned file is moved to Needs_Action."""
        _create_task_file(
            orchestrator._vault_manager, 'In_Progress', 'EMAIL_orphan.md', status='in_progress'
        )

        count = orchestrator._recover_in_progress()

        assert count == 1
        assert (
            orchestrator._vault_manager.vault_path / 'Needs_Action' / 'EMAIL_orphan.md'
        ).exists()
        assert not (
            orchestrator._vault_manager.vault_path / 'In_Progress' / 'EMAIL_orphan.md'
        ).exists()

    def test_returns_zero_when_in_progress_empty(self, orchestrator: Orchestrator) -> None:
        """Test that zero is returned when In_Progress is empty."""
        count = orchestrator._recover_in_progress()
        assert count == 0

    def test_recovers_multiple_files(self, orchestrator: Orchestrator) -> None:
        """Test that multiple orphaned files are recovered."""
        _create_task_file(
            orchestrator._vault_manager, 'In_Progress', 'EMAIL_orphan1.md', status='in_progress'
        )
        _create_task_file(
            orchestrator._vault_manager, 'In_Progress', 'EMAIL_orphan2.md', status='in_progress'
        )

        count = orchestrator._recover_in_progress()

        assert count == 2


class TestRunSingleCycle:
    """Tests for run_single_cycle method."""

    def test_runs_all_steps_in_order(self, orchestrator: Orchestrator) -> None:
        """Test that all steps are run in correct order."""
        _create_task_file(
            orchestrator._vault_manager, 'In_Progress', 'EMAIL_orphan.md', status='in_progress'
        )
        _create_task_file(orchestrator._vault_manager, 'Inbox', 'EMAIL_test001.md')

        results = orchestrator.run_single_cycle()

        assert 'recovered' in results
        assert 'inbox' in results
        assert 'needs_action' in results
        assert 'approved' in results
        assert 'expired' in results

    def test_first_cycle_runs_recovery(self, orchestrator: Orchestrator) -> None:
        """Test that first cycle runs recovery."""
        _create_task_file(
            orchestrator._vault_manager, 'In_Progress', 'EMAIL_orphan.md', status='in_progress'
        )

        results = orchestrator.run_single_cycle()

        assert results['recovered'] == 1
        assert orchestrator._first_cycle is False

    def test_second_cycle_skips_recovery(self, orchestrator: Orchestrator) -> None:
        """Test that second cycle skips recovery."""
        orchestrator._first_cycle = False
        _create_task_file(
            orchestrator._vault_manager, 'In_Progress', 'EMAIL_orphan.md', status='in_progress'
        )

        results = orchestrator.run_single_cycle()

        # Second cycle should not have 'recovered' key at all
        assert 'recovered' not in results
        # File should still be in In_Progress (not recovered)
        assert (orchestrator._vault_manager.vault_path / 'In_Progress' / 'EMAIL_orphan.md').exists()

    def test_returns_dict_with_counts(self, orchestrator: Orchestrator) -> None:
        """Test that results dict contains correct counts."""
        _create_task_file(orchestrator._vault_manager, 'Inbox', 'EMAIL_test001.md')

        results = orchestrator.run_single_cycle()

        assert isinstance(results, dict)
        assert results['inbox'] == 1


class TestLock:
    """Tests for lock acquisition and release."""

    def test_acquires_lock_on_run(self, orchestrator: Orchestrator) -> None:
        """Test that lock is acquired when _acquire_lock() is called."""
        lock_path = orchestrator._vault_manager.vault_path / '.internal' / 'orchestrator.lock'

        # Lock should not exist before
        assert not lock_path.exists()

        # Acquire lock
        orchestrator._acquire_lock()

        # Lock should now exist
        assert lock_path.exists()

        # Lock should contain current PID
        assert lock_path.read_text(encoding='utf-8').strip() == str(os.getpid())

        # Cleanup
        orchestrator._release_lock()

    def test_raises_on_duplicate_instance(
        self, vault_manager: VaultManager, log_writer: LogWriter
    ) -> None:
        """Test that ConfigurationError is raised when another instance is running."""
        mock_claude = MagicMock()
        mock_handler = MagicMock()
        mock_executor = MagicMock()

        # First instance
        orch1 = Orchestrator(vault_manager, log_writer, mock_claude, mock_handler, mock_executor)
        orch1._acquire_lock()

        # Second instance should fail
        orch2 = Orchestrator(vault_manager, log_writer, mock_claude, mock_handler, mock_executor)
        with pytest.raises(ConfigurationError, match='Another orchestrator instance is running'):
            orch2._acquire_lock()

        # Cleanup
        orch1._release_lock()

    def test_removes_stale_lock(self, vault_manager: VaultManager, log_writer: LogWriter) -> None:
        """Test that stale lock from dead PID is removed."""
        mock_claude = MagicMock()
        mock_handler = MagicMock()
        mock_executor = MagicMock()

        lock_path = vault_manager.vault_path / '.internal' / 'orchestrator.lock'
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        lock_path.write_text('99999999', encoding='utf-8')  # Non-existent PID

        orch = Orchestrator(vault_manager, log_writer, mock_claude, mock_handler, mock_executor)
        orch._acquire_lock()

        # Lock should now contain current PID
        current_pid = int(lock_path.read_text(encoding='utf-8').strip())
        assert current_pid == os.getpid()

        orch._release_lock()

    def test_releases_lock_on_stop(self, orchestrator: Orchestrator) -> None:
        """Test that lock is released when stop() is called."""
        lock_path = orchestrator._vault_manager.vault_path / '.internal' / 'orchestrator.lock'

        def run_and_stop() -> None:
            orchestrator._acquire_lock()
            orchestrator._running = True
            orchestrator.stop()

        thread = threading.Thread(target=run_and_stop, daemon=True)
        thread.start()
        thread.join(timeout=2)

        # On Windows, file deletion may not be immediate due to file handle caching
        # Retry a few times with small delays
        for _ in range(10):
            if not lock_path.exists():
                break
            time.sleep(0.1)

        assert not lock_path.exists()

    def test_is_pid_running_detects_alive(self) -> None:
        """Test that _is_pid_running returns True for current process."""
        result = Orchestrator._is_pid_running(os.getpid())
        assert result is True

    def test_is_pid_running_detects_dead(self) -> None:
        """Test that _is_pid_running returns False for non-existent PID."""
        result = Orchestrator._is_pid_running(99999999)
        assert result is False


class TestStop:
    """Tests for stop functionality."""

    def test_stop_sets_running_false(self, orchestrator: Orchestrator) -> None:
        """Test that stop() sets _running to False."""
        orchestrator._running = True
        orchestrator.stop()
        assert orchestrator._running is False

    def test_run_exits_when_stop_called(self, orchestrator: Orchestrator) -> None:
        """Test that run() exits when stop() is called."""
        orchestrator._scan_interval = 0.5

        def run_with_delayed_stop() -> None:
            time.sleep(0.3)
            orchestrator.stop()

        stop_thread = threading.Thread(target=run_with_delayed_stop, daemon=True)
        stop_thread.start()

        start_time = time.time()
        orchestrator.run()
        elapsed = time.time() - start_time

        # Should exit quickly (within 2 seconds)
        assert elapsed < 2.0

    def test_is_running_property(self, orchestrator: Orchestrator) -> None:
        """Test that is_running property reflects current state."""
        assert orchestrator.is_running is False
        orchestrator._running = True
        assert orchestrator.is_running is True
        orchestrator._running = False
        assert orchestrator.is_running is False

    def test_sleep_interruptible_can_be_stopped(self, orchestrator: Orchestrator) -> None:
        """Test that _sleep_interruptible can be interrupted by stop()."""
        orchestrator._running = True

        def stop_after_delay() -> None:
            time.sleep(0.2)
            orchestrator._running = False

        stop_thread = threading.Thread(target=stop_after_delay, daemon=True)
        stop_thread.start()

        start_time = time.time()
        orchestrator._sleep_interruptible(10.0)  # Try to sleep for 10 seconds
        elapsed = time.time() - start_time

        # Should exit in less than 1 second (0.5s intervals)
        assert elapsed < 1.0
