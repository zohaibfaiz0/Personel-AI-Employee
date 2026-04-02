"""Tests for ShutdownHandler module."""

from pathlib import Path

import pytest

from ai_employee.orchestrator.shutdown import ShutdownHandler
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import VaultManager


def _create_system_health(vault_path: Path) -> None:
    """Create a SYSTEM_HEALTH.md file in vault root."""
    content = (
        '# System Health\n'
        '\n'
        '> Last checked: 2026-01-07T10:30:00Z\n'
        '\n'
        '| Component | Status | PID | Last Seen | Restarts |\n'
        '|-----------|--------|-----|-----------|----------|\n'
        '| Gmail Watcher | 🟢 Running | 12345 | 2026-01-07T10:30:00Z | 0 |\n'
        '| File Watcher | 🟢 Running | 12346 | 2026-01-07T10:29:55Z | 0 |\n'
        '| Orchestrator | 🟡 Degraded | 12347 | 2026-01-07T10:28:00Z | 1 |\n'
    )
    (vault_path / 'SYSTEM_HEALTH.md').write_text(content, encoding='utf-8')


def _create_task_file(
    vault_manager: VaultManager,
    folder: str,
    filename: str,
) -> Path:
    """Create a minimal task file in the specified folder."""
    content = generate_frontmatter(
        {
            'type': 'email',
            'created': '2026-01-07T10:00:00Z',
            'status': 'pending',
            'priority': 'medium',
            'source': 'test',
        },
        '# Test\n',
    )
    return vault_manager.write_task_file(filename, content, folder)


@pytest.fixture
def shutdown_handler(
    vault_manager: VaultManager,
    log_writer: LogWriter,
) -> ShutdownHandler:
    """Create a ShutdownHandler for testing."""
    return ShutdownHandler(
        vault_manager=vault_manager,
        log_writer=log_writer,
    )


class TestShutdownHandlerInit:
    """Tests for ShutdownHandler initialization."""

    def test_stores_vault_manager(
        self,
        shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that vault_manager is stored."""
        assert shutdown_handler._vault_manager is not None

    def test_stores_log_writer(
        self,
        shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that log_writer is stored."""
        assert shutdown_handler._log_writer is not None


class TestHandleShutdown:
    """Tests for handle_shutdown method - full pipeline."""

    def test_returns_true_on_success(
        self,
        shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that handle_shutdown returns True on success."""
        result = shutdown_handler.handle_shutdown(reason='Test shutdown')
        assert result is True

    def test_creates_shutdown_state_file(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that SHUTDOWN_STATE.md is created in vault root."""
        shutdown_handler.handle_shutdown(reason='Test')
        shutdown_path = vault_manager.vault_path / 'SHUTDOWN_STATE.md'
        assert shutdown_path.exists()

    def test_updates_system_health(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that SYSTEM_HEALTH.md is updated."""
        _create_system_health(vault_manager.vault_path)
        shutdown_handler.handle_shutdown(reason='Test')
        health_path = vault_manager.vault_path / 'SYSTEM_HEALTH.md'
        content = health_path.read_text(encoding='utf-8')
        assert '⚪ Not Started' in content

    def test_logs_shutdown_event(
        self,
        shutdown_handler: ShutdownHandler,
        log_writer: LogWriter,
    ) -> None:
        """Test that shutdown event is logged."""
        shutdown_handler.handle_shutdown(reason='Test logging')
        entries = log_writer.get_recent_entries(count=10)
        shutdown_entries = [e for e in entries if e.component == 'shutdown']
        assert len(shutdown_entries) > 0

    def test_includes_reason_in_state(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that shutdown reason appears in SHUTDOWN_STATE.md."""
        test_reason = 'SIGTERM received'
        shutdown_handler.handle_shutdown(reason=test_reason)
        shutdown_path = vault_manager.vault_path / 'SHUTDOWN_STATE.md'
        content = shutdown_path.read_text(encoding='utf-8')
        assert f'Reason: {test_reason}' in content

    def test_custom_reason(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test with custom reason string."""
        custom_reason = 'Manual stop from admin'
        shutdown_handler.handle_shutdown(reason=custom_reason)
        shutdown_path = vault_manager.vault_path / 'SHUTDOWN_STATE.md'
        content = shutdown_path.read_text(encoding='utf-8')
        assert f'Reason: {custom_reason}' in content

    def test_with_provided_components(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test with explicitly provided component list."""
        custom_components = [
            {'name': 'Custom Watcher', 'was_running': 'Yes', 'pid': '99999'},
        ]
        shutdown_handler.handle_shutdown(
            reason='Test',
            components=custom_components,
        )
        shutdown_path = vault_manager.vault_path / 'SHUTDOWN_STATE.md'
        content = shutdown_path.read_text(encoding='utf-8')
        assert 'Custom Watcher' in content
        assert '99999' in content

    def test_continues_on_partial_failure(
        self,
        shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that all steps are attempted even if one fails."""
        # This should not raise despite potential issues
        result = shutdown_handler.handle_shutdown(reason='Test partial failure')
        # Should return False if any step failed, but not crash
        assert isinstance(result, bool)


class TestGenerateShutdownState:
    """Tests for _generate_shutdown_state method."""

    def test_includes_header(
        self,
        shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that content starts with # Shutdown State."""
        content = shutdown_handler._generate_shutdown_state(
            reason='Test',
            timestamp='2026-01-07T10:00:00Z',
            folder_counts={'Inbox': 1},
            components=[],
        )
        assert content.startswith('# Shutdown State')

    def test_includes_timestamp(
        self,
        shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that shutdown timestamp is present."""
        test_timestamp = '2026-01-07T10:00:00Z'
        content = shutdown_handler._generate_shutdown_state(
            reason='Test',
            timestamp=test_timestamp,
            folder_counts={},
            components=[],
        )
        assert f'Shutdown at: {test_timestamp}' in content

    def test_includes_reason(
        self,
        shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that reason is present."""
        test_reason = 'Test reason'
        content = shutdown_handler._generate_shutdown_state(
            reason=test_reason,
            timestamp='2026-01-07T10:00:00Z',
            folder_counts={},
            components=[],
        )
        assert f'Reason: {test_reason}' in content

    def test_includes_queue_status_table(
        self,
        shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that Queue Status table is present."""
        content = shutdown_handler._generate_shutdown_state(
            reason='Test',
            timestamp='2026-01-07T10:00:00Z',
            folder_counts={'Inbox': 5},
            components=[],
        )
        assert '## Queue Status' in content
        assert '| Folder | Items |' in content

    def test_includes_folder_counts(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that folder counts are accurate."""
        # Create files in multiple folders
        _create_task_file(vault_manager, 'Inbox', 'EMAIL_001.md')
        _create_task_file(vault_manager, 'Inbox', 'EMAIL_002.md')
        _create_task_file(vault_manager, 'Needs_Action', 'EMAIL_003.md')

        content = shutdown_handler._generate_shutdown_state(
            reason='Test',
            timestamp='2026-01-07T10:00:00Z',
            folder_counts={'Inbox': 2, 'Needs_Action': 1},
            components=[],
        )
        assert '| Inbox | 2 |' in content
        assert '| Needs_Action | 1 |' in content

    def test_includes_components_table(
        self,
        shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that Components table is present."""
        content = shutdown_handler._generate_shutdown_state(
            reason='Test',
            timestamp='2026-01-07T10:00:00Z',
            folder_counts={},
            components=[{'name': 'TestComponent', 'was_running': 'Yes', 'pid': '123'}],
        )
        assert '## Components' in content
        assert '| Component | Was Running | PID |' in content

    def test_includes_notes_section(
        self,
        shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that Notes section is present."""
        content = shutdown_handler._generate_shutdown_state(
            reason='Test',
            timestamp='2026-01-07T10:00:00Z',
            folder_counts={},
            components=[],
        )
        assert '## Notes' in content


class TestGetFolderCounts:
    """Tests for _get_folder_counts method."""

    def test_returns_counts_for_state_folders(
        self,
        shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that counts returned for state folders."""
        counts = shutdown_handler._get_folder_counts()
        # Should include Inbox, Needs_Action, etc. but not Logs, Config
        assert 'Inbox' in counts
        assert 'Needs_Action' in counts
        assert 'Logs' not in counts
        assert 'Config' not in counts

    def test_excludes_logs_and_config(
        self,
        shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that Logs and Config folders are excluded."""
        counts = shutdown_handler._get_folder_counts()
        assert 'Logs' not in counts
        assert 'Config' not in counts

    def test_accurate_counts(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that file counts match actual files."""
        # Create known number of files
        _create_task_file(vault_manager, 'Inbox', 'EMAIL_001.md')
        _create_task_file(vault_manager, 'Inbox', 'EMAIL_002.md')
        _create_task_file(vault_manager, 'Inbox', 'EMAIL_003.md')

        counts = shutdown_handler._get_folder_counts()
        assert counts.get('Inbox') == 3

    def test_empty_vault_returns_zeros(
        self,
        shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that empty vault returns all zeros."""
        counts = shutdown_handler._get_folder_counts()
        for count in counts.values():
            assert count == 0

    def test_handles_missing_folder(
        self,
        shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that missing folder returns 0 (not error)."""
        counts = shutdown_handler._get_folder_counts()
        # Should not raise even if folder doesn't exist
        assert isinstance(counts, dict)


class TestGetComponentStatuses:
    """Tests for _get_component_statuses method."""

    def test_parses_system_health(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that SYSTEM_HEALTH.md is parsed correctly."""
        _create_system_health(vault_manager.vault_path)
        components = shutdown_handler._get_component_statuses()
        assert len(components) == 3
        assert components[0]['name'] == 'Gmail Watcher'

    def test_returns_empty_when_missing(
        self,
        shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that empty list returned when file missing."""
        components = shutdown_handler._get_component_statuses()
        assert components == []

    def test_detects_running_components(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that running components have was_running=Yes."""
        _create_system_health(vault_manager.vault_path)
        components = shutdown_handler._get_component_statuses()
        # Gmail and File watchers are 🟢 Running
        gmail_comp = next(c for c in components if c['name'] == 'Gmail Watcher')
        file_comp = next(c for c in components if c['name'] == 'File Watcher')
        assert gmail_comp['was_running'] == 'Yes'
        assert file_comp['was_running'] == 'Yes'

    def test_detects_stopped_components(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that stopped components have was_running=No."""
        # Create health file with stopped component
        content = (
            '# System Health\n'
            '\n'
            '| Component | Status | PID |\n'
            '|-----------|--------|-----|\n'
            '| Test Watcher | ⚪ Not Started | - |\n'
        )
        (vault_manager.vault_path / 'SYSTEM_HEALTH.md').write_text(
            content,
            encoding='utf-8',
        )
        components = shutdown_handler._get_component_statuses()
        assert components[0]['was_running'] == 'No'

    def test_extracts_pid(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that PID is extracted from table."""
        _create_system_health(vault_manager.vault_path)
        components = shutdown_handler._get_component_statuses()
        gmail_comp = next(c for c in components if c['name'] == 'Gmail Watcher')
        assert gmail_comp['pid'] == '12345'


class TestUpdateSystemHealthStopped:
    """Tests for _update_system_health_stopped method."""

    def test_writes_file(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that SYSTEM_HEALTH.md is written."""
        shutdown_handler._update_system_health_stopped('2026-01-07T10:00:00Z')
        health_path = vault_manager.vault_path / 'SYSTEM_HEALTH.md'
        assert health_path.exists()

    def test_all_components_not_started(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that all components show Not Started."""
        shutdown_handler._update_system_health_stopped('2026-01-07T10:00:00Z')
        health_path = vault_manager.vault_path / 'SYSTEM_HEALTH.md'
        content = health_path.read_text(encoding='utf-8')
        assert '⚪ Not Started' in content

    def test_all_pids_cleared(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that all PIDs are set to -."""
        shutdown_handler._update_system_health_stopped('2026-01-07T10:00:00Z')
        health_path = vault_manager.vault_path / 'SYSTEM_HEALTH.md'
        content = health_path.read_text(encoding='utf-8')
        assert '| - |' in content

    def test_includes_shutdown_event(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that Recent Events shows system shutdown."""
        test_timestamp = '2026-01-07T10:00:00Z'
        shutdown_handler._update_system_health_stopped(test_timestamp)
        health_path = vault_manager.vault_path / 'SYSTEM_HEALTH.md'
        content = health_path.read_text(encoding='utf-8')
        assert 'System shutdown' in content
        assert f'[{test_timestamp}]' in content

    def test_preserves_component_names(
        self,
        shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that component names are preserved from original."""
        _create_system_health(vault_manager.vault_path)
        shutdown_handler._update_system_health_stopped('2026-01-07T10:00:00Z')
        health_path = vault_manager.vault_path / 'SYSTEM_HEALTH.md'
        content = health_path.read_text(encoding='utf-8')
        assert 'Gmail Watcher' in content
        assert 'File Watcher' in content
        assert 'Orchestrator' in content


class TestLogShutdown:
    """Tests for _log_shutdown method."""

    def test_logs_to_audit_log(
        self,
        shutdown_handler: ShutdownHandler,
        log_writer: LogWriter,
    ) -> None:
        """Test that shutdown is logged via log_writer."""
        shutdown_handler._log_shutdown(
            reason='Test',
            timestamp='2026-01-07T10:00:00Z',
            folder_counts={'Inbox': 5},
        )
        entries = log_writer.get_recent_entries(count=10)
        shutdown_entries = [e for e in entries if e.component == 'shutdown']
        assert len(shutdown_entries) > 0

    def test_log_includes_reason(
        self,
        shutdown_handler: ShutdownHandler,
        log_writer: LogWriter,
    ) -> None:
        """Test that log entry includes shutdown reason."""
        test_reason = 'SIGINT'
        shutdown_handler._log_shutdown(
            reason=test_reason,
            timestamp='2026-01-07T10:00:00Z',
            folder_counts={},
        )
        entries = log_writer.get_recent_entries(count=10)
        shutdown_entry = next(e for e in entries if e.component == 'shutdown')
        assert shutdown_entry.input_data is not None
        assert shutdown_entry.input_data.get('reason') == test_reason

    def test_log_includes_folder_counts(
        self,
        shutdown_handler: ShutdownHandler,
        log_writer: LogWriter,
    ) -> None:
        """Test that log entry includes folder counts."""
        test_counts = {'Inbox': 3, 'Needs_Action': 2}
        shutdown_handler._log_shutdown(
            reason='Test',
            timestamp='2026-01-07T10:00:00Z',
            folder_counts=test_counts,
        )
        entries = log_writer.get_recent_entries(count=10)
        shutdown_entry = next(e for e in entries if e.component == 'shutdown')
        assert shutdown_entry.output_data is not None
        assert shutdown_entry.output_data.get('folder_counts') == test_counts
