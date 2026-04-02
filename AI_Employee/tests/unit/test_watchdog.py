"""Tests for Watchdog process monitor module."""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.orchestrator.watchdog import ProcessInfo, Watchdog
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import parse_frontmatter
from ai_employee.utils.vault import VaultManager


@pytest.fixture
def watchdog(
    vault_manager: VaultManager,
    log_writer: LogWriter,
) -> Watchdog:
    """Create a Watchdog for testing with short intervals."""
    return Watchdog(
        vault_manager=vault_manager,
        log_writer=log_writer,
        check_interval=1,
        max_restarts=3,
        restart_window=600,
    )


@pytest.fixture
def registered_watchdog(
    watchdog: Watchdog,
    vault_manager: VaultManager,
) -> Watchdog:
    """Create a Watchdog with a registered process using current PID."""
    with patch.object(Watchdog, '_is_process_running', return_value=True):
        watchdog.register_process(
            name='Test Process',
            start_command=['python', '-c', 'import time; time.sleep(60)'],
            pid_file=Path('.internal/test_process.pid'),
            pid=os.getpid(),
        )
    return watchdog


class TestProcessInfo:
    """Tests for ProcessInfo dataclass."""

    def test_creation_with_required_fields(self) -> None:
        """Test creating ProcessInfo with required fields only."""
        info = ProcessInfo(
            name='Test Process',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
        )
        assert info.name == 'Test Process'
        assert info.start_command == ['python', 'test.py']
        assert info.pid_file == Path('/tmp/test.pid')

    def test_default_status_not_started(self) -> None:
        """Test that default status is Not Started."""
        info = ProcessInfo(
            name='Test',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
        )
        assert info.status == '⚪ Not Started'

    def test_default_last_seen_never(self) -> None:
        """Test that default last_seen is never."""
        info = ProcessInfo(
            name='Test',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
        )
        assert info.last_seen == 'never'

    def test_default_restart_count_zero(self) -> None:
        """Test that default restart_count is 0."""
        info = ProcessInfo(
            name='Test',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
        )
        assert info.restart_count == 0

    def test_default_pid_none(self) -> None:
        """Test that default pid is None."""
        info = ProcessInfo(
            name='Test',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
        )
        assert info.pid is None

    def test_restart_timestamps_independent(self) -> None:
        """Test that restart_timestamps list is independent per instance."""
        info1 = ProcessInfo(
            name='P1',
            start_command=['python', 'test1.py'],
            pid_file=Path('/tmp/test1.pid'),
        )
        info2 = ProcessInfo(
            name='P2',
            start_command=['python', 'test2.py'],
            pid_file=Path('/tmp/test2.pid'),
        )
        info1.restart_timestamps.append(datetime.now(UTC))
        assert len(info1.restart_timestamps) == 1
        assert len(info2.restart_timestamps) == 0


class TestWatchdogInit:
    """Tests for Watchdog initialization."""

    def test_stores_vault_manager(self, watchdog: Watchdog) -> None:
        """Test that vault_manager is stored."""
        assert watchdog._vault_manager is not None

    def test_stores_log_writer(self, watchdog: Watchdog) -> None:
        """Test that log_writer is stored."""
        assert watchdog._log_writer is not None

    def test_default_check_interval(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test default check_interval is 60."""
        wd = Watchdog(vault_manager, log_writer)
        assert wd._check_interval == 60

    def test_custom_check_interval(self, watchdog: Watchdog) -> None:
        """Test custom check_interval is stored."""
        assert watchdog._check_interval == 1

    def test_default_max_restarts(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test default max_restarts is 3."""
        wd = Watchdog(vault_manager, log_writer)
        assert wd._max_restarts == 3

    def test_not_running_initially(self, watchdog: Watchdog) -> None:
        """Test that _running is False initially."""
        assert watchdog._running is False

    def test_empty_processes_initially(self, watchdog: Watchdog) -> None:
        """Test that no processes registered initially."""
        assert len(watchdog._processes) == 0


class TestRegisterProcess:
    """Tests for register_process method."""

    def test_adds_process_to_tracking(self, watchdog: Watchdog) -> None:
        """Test that process is added to _processes dict."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
        )
        assert 'Test Process' in watchdog._processes

    def test_sets_running_status_when_pid_alive(
        self,
        watchdog: Watchdog,
    ) -> None:
        """Test that status is Running when provided PID is alive."""
        with patch.object(Watchdog, '_is_process_running', return_value=True):
            watchdog.register_process(
                name='Test Process',
                start_command=['python', 'test.py'],
                pid_file=Path('/tmp/test.pid'),
                pid=os.getpid(),
            )
        info = watchdog._processes['Test Process']
        assert info.status == '🟢 Running'

    def test_sets_not_started_when_no_pid(
        self,
        watchdog: Watchdog,
    ) -> None:
        """Test that status is Not Started when no PID provided."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
        )
        info = watchdog._processes['Test Process']
        assert info.status == '⚪ Not Started'

    def test_resolves_relative_pid_file(
        self,
        watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that relative pid_file is resolved against vault path."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', 'test.py'],
            pid_file=Path('.internal/test.pid'),
        )
        info = watchdog._processes['Test Process']
        assert info.pid_file.is_absolute()
        assert info.pid_file.name == 'test.pid'
        assert info.pid_file.parent.name == '.internal'

    def test_stores_start_command(self, watchdog: Watchdog) -> None:
        """Test that start_command is stored correctly."""
        command = ['python', '-m', 'test_module']
        watchdog.register_process(
            name='Test Process',
            start_command=command,
            pid_file=Path('/tmp/test.pid'),
        )
        info = watchdog._processes['Test Process']
        assert info.start_command == command

    def test_register_multiple_processes(
        self,
        watchdog: Watchdog,
    ) -> None:
        """Test registering multiple processes."""
        watchdog.register_process(
            name='Process 1',
            start_command=['python', 'test1.py'],
            pid_file=Path('/tmp/test1.pid'),
        )
        watchdog.register_process(
            name='Process 2',
            start_command=['python', 'test2.py'],
            pid_file=Path('/tmp/test2.pid'),
        )
        assert len(watchdog._processes) == 2


class TestIsProcessRunning:
    """Tests for _is_process_running static method."""

    def test_current_pid_returns_true(self) -> None:
        """Test that live process returns True."""
        with patch('os.kill'):
            assert Watchdog._is_process_running(os.getpid()) is True

    def test_dead_pid_returns_false(self) -> None:
        """Test that dead PID returns False."""
        with patch('os.kill', side_effect=ProcessLookupError()):
            assert Watchdog._is_process_running(99999999) is False

    def test_handles_permission_error(self) -> None:
        """Test that PermissionError returns True (process exists)."""
        with patch('os.kill', side_effect=PermissionError()):
            assert Watchdog._is_process_running(123) is True

    def test_handles_os_error(self) -> None:
        """Test that other OSError returns False."""
        with patch('os.kill', side_effect=OSError()):
            assert Watchdog._is_process_running(123) is False


class TestCheckAll:
    """Tests for check_all method."""

    def test_returns_status_for_each_process(
        self,
        registered_watchdog: Watchdog,
    ) -> None:
        """Test that statuses returned for all registered processes."""
        with patch.object(Watchdog, '_is_process_running', return_value=True):
            statuses = registered_watchdog.check_all()
        assert 'Test Process' in statuses
        assert len(statuses) == 1

    def test_detects_running_process(
        self,
        registered_watchdog: Watchdog,
    ) -> None:
        """Test that running process is detected as Running."""
        with patch.object(Watchdog, '_is_process_running', return_value=True):
            statuses = registered_watchdog.check_all()
        assert '🟢' in statuses['Test Process']

    def test_detects_dead_process(self, watchdog: Watchdog) -> None:
        """Test that dead process is detected as Stopped."""
        with patch.object(Watchdog, '_is_process_running', return_value=False):
            watchdog.register_process(
                name='Dead Process',
                start_command=['python', 'test.py'],
                pid_file=Path('/tmp/dead.pid'),
                pid=99999999,
            )
        with (
            patch.object(Watchdog, '_is_process_running', return_value=False),
            patch.object(watchdog, '_restart_process', return_value=False),
        ):
            statuses = watchdog.check_all()
        assert statuses['Dead Process'] == '🔴 Stopped'

    def test_updates_last_seen_for_running(
        self,
        registered_watchdog: Watchdog,
    ) -> None:
        """Test that last_seen is updated for running processes."""
        info = registered_watchdog._processes['Test Process']
        info.last_seen = 'never'
        with patch.object(Watchdog, '_is_process_running', return_value=True):
            registered_watchdog.check_all()
        assert info.last_seen != 'never'
        assert 'T' in info.last_seen

    def test_error_in_one_process_doesnt_stop_others(
        self,
        watchdog: Watchdog,
    ) -> None:
        """Test that error checking one process doesn't affect others."""
        with patch.object(Watchdog, '_is_process_running', return_value=True):
            watchdog.register_process(
                name='Process 1',
                start_command=['python', 'test1.py'],
                pid_file=Path('/tmp/test1.pid'),
                pid=os.getpid(),
            )
        with patch.object(Watchdog, '_is_process_running', return_value=False):
            watchdog.register_process(
                name='Process 2',
                start_command=['python', 'test2.py'],
                pid_file=Path('/tmp/test2.pid'),
                pid=99999999,
            )

        def pid_check(pid: int) -> bool:
            """Return True for current PID, False for dead."""
            return pid == os.getpid()

        with (
            patch.object(Watchdog, '_is_process_running', return_value=False),
            patch.object(watchdog, '_restart_process', return_value=False),
        ):
            statuses = watchdog.check_all()
        assert len(statuses) == 2


class TestCheckProcess:
    """Tests for _check_process method."""

    def test_running_process_sets_running_status(
        self,
        registered_watchdog: Watchdog,
    ) -> None:
        """Test that alive PID sets status to Running."""
        info = registered_watchdog._processes['Test Process']
        with patch.object(Watchdog, '_is_process_running', return_value=True):
            registered_watchdog._check_process(info)
        assert info.status == '🟢 Running'

    def test_running_with_restarts_sets_degraded(
        self,
        registered_watchdog: Watchdog,
    ) -> None:
        """Test that alive PID with restart history sets Degraded."""
        info = registered_watchdog._processes['Test Process']
        info.restart_count = 1
        info.restart_timestamps.append(datetime.now(UTC))
        with patch.object(Watchdog, '_is_process_running', return_value=True):
            registered_watchdog._check_process(info)
        assert info.status == '🟡 Degraded'

    def test_dead_process_triggers_restart(
        self,
        watchdog: Watchdog,
    ) -> None:
        """Test that dead PID triggers restart attempt."""
        with patch.object(Watchdog, '_is_process_running', return_value=False):
            watchdog.register_process(
                name='Dead Process',
                start_command=['python', 'test.py'],
                pid_file=Path('/tmp/dead.pid'),
                pid=99999999,
            )
        info = watchdog._processes['Dead Process']
        with (
            patch.object(Watchdog, '_is_process_running', return_value=False),
            patch.object(watchdog, '_restart_process', return_value=True) as mock_restart,
        ):
            watchdog._check_process(info)
            mock_restart.assert_called_once_with(info)

    def test_no_pid_is_skipped(self, watchdog: Watchdog) -> None:
        """Test that process with no PID is skipped."""
        watchdog.register_process(
            name='No PID Process',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/nopid.pid'),
        )
        info = watchdog._processes['No PID Process']
        watchdog._check_process(info)
        assert info.status == '⚪ Not Started'


class TestRestartProcess:
    """Tests for _restart_process method."""

    def test_starts_subprocess(self, watchdog: Watchdog) -> None:
        """Test that subprocess.Popen is called with start_command."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', '-c', 'pass'],
            pid_file=Path('/tmp/test.pid'),
        )
        info = watchdog._processes['Test Process']
        with patch('subprocess.Popen') as mock_popen:
            mock_proc = MagicMock()
            mock_proc.pid = 12345
            mock_popen.return_value = mock_proc
            watchdog._restart_process(info)
            mock_popen.assert_called_once()

    def test_updates_pid(self, watchdog: Watchdog) -> None:
        """Test that PID is updated after restart."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', '-c', 'pass'],
            pid_file=Path('/tmp/test.pid'),
        )
        info = watchdog._processes['Test Process']
        with patch('subprocess.Popen') as mock_popen:
            mock_proc = MagicMock()
            mock_proc.pid = 12345
            mock_popen.return_value = mock_proc
            watchdog._restart_process(info)
            assert info.pid == 12345

    def test_increments_restart_count(self, watchdog: Watchdog) -> None:
        """Test that restart_count is incremented."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', '-c', 'pass'],
            pid_file=Path('/tmp/test.pid'),
        )
        info = watchdog._processes['Test Process']
        initial = info.restart_count
        with patch('subprocess.Popen') as mock_popen:
            mock_proc = MagicMock()
            mock_proc.pid = 12345
            mock_popen.return_value = mock_proc
            watchdog._restart_process(info)
            assert info.restart_count == initial + 1

    def test_sets_degraded_status(self, watchdog: Watchdog) -> None:
        """Test that status is set to Degraded after restart."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', '-c', 'pass'],
            pid_file=Path('/tmp/test.pid'),
        )
        info = watchdog._processes['Test Process']
        with patch('subprocess.Popen') as mock_popen:
            mock_proc = MagicMock()
            mock_proc.pid = 12345
            mock_popen.return_value = mock_proc
            watchdog._restart_process(info)
            assert info.status == '🟡 Degraded'

    def test_writes_pid_file(
        self,
        watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that PID file is written."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', '-c', 'pass'],
            pid_file=Path('.internal/test.pid'),
        )
        info = watchdog._processes['Test Process']
        with patch('subprocess.Popen') as mock_popen:
            mock_proc = MagicMock()
            mock_proc.pid = 12345
            mock_popen.return_value = mock_proc
            watchdog._restart_process(info)
            assert info.pid_file.exists()
            assert info.pid_file.read_text(encoding='utf-8') == '12345'

    def test_returns_true_on_success(self, watchdog: Watchdog) -> None:
        """Test that True is returned on successful restart."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', '-c', 'pass'],
            pid_file=Path('/tmp/test.pid'),
        )
        info = watchdog._processes['Test Process']
        with patch('subprocess.Popen') as mock_popen:
            mock_proc = MagicMock()
            mock_proc.pid = 12345
            mock_popen.return_value = mock_proc
            assert watchdog._restart_process(info) is True

    def test_returns_false_on_failure(self, watchdog: Watchdog) -> None:
        """Test that False is returned when Popen fails."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', '-c', 'pass'],
            pid_file=Path('/tmp/test.pid'),
        )
        info = watchdog._processes['Test Process']
        with patch('subprocess.Popen', side_effect=OSError('Failed')):
            assert watchdog._restart_process(info) is False

    def test_stores_error_on_failure(self, watchdog: Watchdog) -> None:
        """Test that last_error is set when restart fails."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', '-c', 'pass'],
            pid_file=Path('/tmp/test.pid'),
        )
        info = watchdog._processes['Test Process']
        with patch('subprocess.Popen', side_effect=OSError('Failed')):
            watchdog._restart_process(info)
            assert info.last_error == 'Failed'


class TestMaxRestartsExceeded:
    """Tests for max restart behavior."""

    def test_does_not_restart_when_exceeded(
        self,
        watchdog: Watchdog,
    ) -> None:
        """Test that restart is not attempted when max exceeded."""
        with patch.object(Watchdog, '_is_process_running', return_value=False):
            watchdog.register_process(
                name='Test Process',
                start_command=['python', 'test.py'],
                pid_file=Path('/tmp/test.pid'),
                pid=99999999,
            )
        info = watchdog._processes['Test Process']
        info.restart_count = 3
        info.restart_timestamps = [
            datetime.now(UTC) - timedelta(minutes=1),
            datetime.now(UTC) - timedelta(minutes=2),
            datetime.now(UTC) - timedelta(minutes=3),
        ]
        with (
            patch.object(Watchdog, '_is_process_running', return_value=False),
            patch.object(watchdog, '_restart_process') as mock_restart,
        ):
            watchdog._check_process(info)
            mock_restart.assert_not_called()

    def test_creates_system_alert(
        self,
        watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that system alert is created when max exceeded."""
        with patch.object(Watchdog, '_is_process_running', return_value=False):
            watchdog.register_process(
                name='Test Process',
                start_command=['python', 'test.py'],
                pid_file=Path('/tmp/test.pid'),
                pid=99999999,
            )
        info = watchdog._processes['Test Process']
        info.restart_count = 3
        info.restart_timestamps = [
            datetime.now(UTC) - timedelta(minutes=1),
        ] * 3
        with patch.object(Watchdog, '_is_process_running', return_value=False):
            watchdog._check_process(info)
        alerts = list(
            (vault_manager.vault_path / 'Needs_Action').glob('SYSTEM_ALERT_*.md'),
        )
        assert len(alerts) > 0

    def test_sets_failed_status(self, watchdog: Watchdog) -> None:
        """Test that status is set to Failed when max exceeded."""
        with patch.object(Watchdog, '_is_process_running', return_value=False):
            watchdog.register_process(
                name='Test Process',
                start_command=['python', 'test.py'],
                pid_file=Path('/tmp/test.pid'),
                pid=99999999,
            )
        info = watchdog._processes['Test Process']
        info.restart_count = 3
        info.restart_timestamps = [
            datetime.now(UTC) - timedelta(minutes=1),
        ] * 3
        with patch.object(Watchdog, '_is_process_running', return_value=False):
            watchdog._check_process(info)
        assert info.status == '🔴 Failed'

    def test_logs_failure(
        self,
        watchdog: Watchdog,
        log_writer: LogWriter,
    ) -> None:
        """Test that max restart exceeded is logged."""
        with patch.object(Watchdog, '_is_process_running', return_value=False):
            watchdog.register_process(
                name='Test Process',
                start_command=['python', 'test.py'],
                pid_file=Path('/tmp/test.pid'),
                pid=99999999,
            )
        info = watchdog._processes['Test Process']
        info.restart_count = 3
        info.restart_timestamps = [
            datetime.now(UTC) - timedelta(minutes=1),
        ] * 3
        with patch.object(Watchdog, '_is_process_running', return_value=False):
            watchdog._check_process(info)
        entries = log_writer.get_recent_entries(count=10)
        assert any(
            entry.component == 'watchdog' and entry.action == 'max_restarts_exceeded'
            for entry in entries
        )


class TestPruneRestartHistory:
    """Tests for _prune_restart_history method."""

    def test_removes_old_timestamps(self, watchdog: Watchdog) -> None:
        """Test that timestamps outside window are removed."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
        )
        info = watchdog._processes['Test Process']
        now = datetime.now(UTC)
        info.restart_timestamps = [
            now - timedelta(minutes=20),
            now - timedelta(minutes=1),
            now - timedelta(minutes=2),
        ]
        info.restart_count = 3
        watchdog._prune_restart_history(info)
        assert len(info.restart_timestamps) == 2
        assert info.restart_count == 2

    def test_keeps_recent_timestamps(self, watchdog: Watchdog) -> None:
        """Test that timestamps within window are kept."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
        )
        info = watchdog._processes['Test Process']
        now = datetime.now(UTC)
        info.restart_timestamps = [
            now - timedelta(minutes=1),
            now - timedelta(minutes=2),
            now - timedelta(minutes=3),
        ]
        info.restart_count = 3
        watchdog._prune_restart_history(info)
        assert len(info.restart_timestamps) == 3
        assert info.restart_count == 3

    def test_updates_restart_count(self, watchdog: Watchdog) -> None:
        """Test that restart_count matches remaining timestamps."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
        )
        info = watchdog._processes['Test Process']
        now = datetime.now(UTC)
        info.restart_timestamps = [
            now - timedelta(minutes=20),
            now - timedelta(minutes=1),
        ]
        info.restart_count = 2
        watchdog._prune_restart_history(info)
        assert info.restart_count == len(info.restart_timestamps)

    def test_empty_history_stays_empty(self, watchdog: Watchdog) -> None:
        """Test that empty restart history is handled correctly."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
        )
        info = watchdog._processes['Test Process']
        info.restart_timestamps = []
        info.restart_count = 0
        watchdog._prune_restart_history(info)
        assert info.restart_timestamps == []
        assert info.restart_count == 0


class TestCreateSystemAlert:
    """Tests for _create_system_alert method."""

    def test_creates_file_in_needs_action(
        self,
        watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that alert file is created in /Needs_Action."""
        info = ProcessInfo(
            name='Test Process',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
            pid=99999999,
            restart_count=3,
        )
        watchdog._create_system_alert(info)
        alerts = list(
            (vault_manager.vault_path / 'Needs_Action').glob(
                'SYSTEM_ALERT_*.md',
            ),
        )
        assert len(alerts) == 1

    def test_alert_has_valid_frontmatter(
        self,
        watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that alert file has valid YAML frontmatter."""
        info = ProcessInfo(
            name='Test Process',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
            pid=99999999,
            restart_count=3,
        )
        watchdog._create_system_alert(info)
        alerts = list(
            (vault_manager.vault_path / 'Needs_Action').glob(
                'SYSTEM_ALERT_*.md',
            ),
        )
        content = alerts[0].read_text(encoding='utf-8')
        metadata, _body = parse_frontmatter(content)
        assert metadata['type'] == 'system_alert'
        assert metadata['component'] == 'Test Process'

    def test_alert_has_component_details(
        self,
        watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that alert body includes component details."""
        info = ProcessInfo(
            name='Test Process',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
            pid=12345,
            restart_count=3,
            last_error='Test error',
        )
        watchdog._create_system_alert(info)
        alerts = list(
            (vault_manager.vault_path / 'Needs_Action').glob(
                'SYSTEM_ALERT_*.md',
            ),
        )
        content = alerts[0].read_text(encoding='utf-8')
        assert 'Test Process' in content
        assert '12345' in content
        assert 'Test error' in content

    def test_alert_priority_is_critical(
        self,
        watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that alert priority is set to critical."""
        info = ProcessInfo(
            name='Test Process',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
            pid=99999999,
            restart_count=3,
        )
        watchdog._create_system_alert(info)
        alerts = list(
            (vault_manager.vault_path / 'Needs_Action').glob(
                'SYSTEM_ALERT_*.md',
            ),
        )
        content = alerts[0].read_text(encoding='utf-8')
        metadata, _body = parse_frontmatter(content)
        assert metadata['priority'] == 'critical'


class TestUpdateSystemHealth:
    """Tests for _update_system_health method."""

    def test_creates_system_health_file(
        self,
        watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that SYSTEM_HEALTH.md is created in vault root."""
        watchdog._update_system_health()
        health_path = vault_manager.vault_path / 'SYSTEM_HEALTH.md'
        assert health_path.exists()

    def test_includes_all_registered_processes(
        self,
        registered_watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that all registered processes are included."""
        registered_watchdog._update_system_health()
        content = (vault_manager.vault_path / 'SYSTEM_HEALTH.md').read_text(
            encoding='utf-8',
        )
        assert 'Test Process' in content

    def test_includes_status_table(
        self,
        registered_watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that status table is included."""
        registered_watchdog._update_system_health()
        content = (vault_manager.vault_path / 'SYSTEM_HEALTH.md').read_text(
            encoding='utf-8',
        )
        assert '| Component | Status | PID | Last Seen | Restarts |' in content

    def test_includes_recent_events_section(
        self,
        registered_watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that Recent Events section is included."""
        registered_watchdog._update_system_health()
        content = (vault_manager.vault_path / 'SYSTEM_HEALTH.md').read_text(
            encoding='utf-8',
        )
        assert '## Recent Events' in content

    def test_shows_all_healthy_when_applicable(
        self,
        registered_watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that All components healthy shown when all running."""
        registered_watchdog._update_system_health()
        content = (vault_manager.vault_path / 'SYSTEM_HEALTH.md').read_text(
            encoding='utf-8',
        )
        assert 'All components healthy' in content

    def test_shows_individual_status_when_not_healthy(
        self,
        watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that individual status shown when unhealthy."""
        watchdog.register_process(
            name='Failed Process',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/failed.pid'),
        )
        info = watchdog._processes['Failed Process']
        info.status = '🔴 Failed'
        info.pid = 99999999
        watchdog._update_system_health()
        content = (vault_manager.vault_path / 'SYSTEM_HEALTH.md').read_text(
            encoding='utf-8',
        )
        assert 'Failed Process' in content
        assert '🔴 Failed' in content


class TestGetProcessStatuses:
    """Tests for get_process_statuses method."""

    def test_returns_dict_of_all_processes(
        self,
        watchdog: Watchdog,
    ) -> None:
        """Test that all registered processes are returned."""
        watchdog.register_process(
            name='Process 1',
            start_command=['python', 'test1.py'],
            pid_file=Path('/tmp/test1.pid'),
        )
        watchdog.register_process(
            name='Process 2',
            start_command=['python', 'test2.py'],
            pid_file=Path('/tmp/test2.pid'),
        )
        statuses = watchdog.get_process_statuses()
        assert len(statuses) == 2
        assert 'Process 1' in statuses
        assert 'Process 2' in statuses

    def test_returns_process_info_objects(
        self,
        watchdog: Watchdog,
    ) -> None:
        """Test that ProcessInfo objects are returned."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
        )
        statuses = watchdog.get_process_statuses()
        assert isinstance(statuses['Test Process'], ProcessInfo)

    def test_dict_is_independent_copy(
        self,
        watchdog: Watchdog,
    ) -> None:
        """Test that returned dict is independent copy."""
        watchdog.register_process(
            name='Test Process',
            start_command=['python', 'test.py'],
            pid_file=Path('/tmp/test.pid'),
        )
        statuses = watchdog.get_process_statuses()
        statuses['New Process'] = ProcessInfo(
            name='New Process',
            start_command=['python', 'new.py'],
            pid_file=Path('/tmp/new.pid'),
        )
        assert 'New Process' not in watchdog._processes


class TestStop:
    """Tests for stop method."""

    def test_sets_running_to_false(self, watchdog: Watchdog) -> None:
        """Test that _running is set to False."""
        watchdog._running = True
        watchdog.stop()
        assert watchdog._running is False
