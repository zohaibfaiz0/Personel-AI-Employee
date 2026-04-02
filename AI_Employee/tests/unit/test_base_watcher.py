"""Tests for BaseWatcher abstract class."""

import threading
import time
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.exceptions import (
    AuthenticationError,
    TransientError,
)
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import VaultManager
from ai_employee.watchers.base_watcher import BaseWatcher


class StubWatcher(BaseWatcher):
    """Concrete test subclass of BaseWatcher.

    Allows controlling what check_for_updates and create_action_file
    return/raise for testing purposes.
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        check_interval: int = 2,
        component_name: str = 'stub_watcher',
    ) -> None:
        """Initialize StubWatcher."""
        super().__init__(vault_manager, log_writer, check_interval, component_name)
        self.items_to_return: list[Any] = []
        self.error_to_raise: Exception | None = None
        self.create_file_error: Exception | None = None
        self.check_call_count: int = 0
        self.created_files: list[Path] = []

    def check_for_updates(self) -> list[Any]:
        """Return pre-configured items or raise pre-configured error."""
        self.check_call_count += 1
        if self.error_to_raise is not None:
            raise self.error_to_raise
        return self.items_to_return

    def create_action_file(self, item: Any) -> Path:
        """Return a fake path or raise pre-configured error."""
        if self.create_file_error is not None:
            raise self.create_file_error
        fake_path = self._vault_manager.vault_path / 'Inbox' / f'STUB_{item}.md'
        self.created_files.append(fake_path)
        return fake_path


class TestBaseWatcherInstantiation:
    """Tests for BaseWatcher instantiation rules."""

    def test_cannot_instantiate_directly(
        self,
        sample_vault: Path,
    ) -> None:
        """Test that BaseWatcher cannot be instantiated directly."""
        from ai_employee.utils.logging_config import LogWriter
        from ai_employee.utils.vault import VaultManager

        vault_manager = VaultManager(sample_vault)
        log_writer = LogWriter(sample_vault)

        with pytest.raises(TypeError, match="Can't instantiate abstract class"):
            BaseWatcher(vault_manager, log_writer)

    def test_concrete_subclass_can_be_instantiated(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that a concrete subclass can be created."""
        watcher = StubWatcher(vault_manager, log_writer)
        assert watcher is not None
        assert isinstance(watcher, BaseWatcher)

    def test_initial_state_not_running(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that watcher starts in not-running state."""
        watcher = StubWatcher(vault_manager, log_writer)
        assert not watcher.is_running

    def test_check_interval_stored(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that check_interval is stored correctly."""
        watcher = StubWatcher(vault_manager, log_writer, check_interval=60)
        assert watcher._check_interval == 60

    def test_component_name_stored(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that component_name is stored correctly."""
        watcher = StubWatcher(vault_manager, log_writer, component_name='test_watcher')
        assert watcher._component_name == 'test_watcher'


class TestBaseWatcherAbstractMethods:
    """Tests for abstract method enforcement."""

    def test_missing_check_for_updates_raises(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that subclass without check_for_updates can't be instantiated."""

        class IncompleteWatcher(BaseWatcher):
            def __init__(
                self,
                vault_manager: VaultManager,
                log_writer: LogWriter,
            ) -> None:
                super().__init__(vault_manager, log_writer)

            def create_action_file(self, item: Any) -> Path:
                return Path('test.md')

        with pytest.raises(TypeError, match="Can't instantiate abstract class"):
            IncompleteWatcher(vault_manager, log_writer)

    def test_missing_create_action_file_raises(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that subclass without create_action_file can't be instantiated."""

        class IncompleteWatcher(BaseWatcher):
            def __init__(
                self,
                vault_manager: VaultManager,
                log_writer: LogWriter,
            ) -> None:
                super().__init__(vault_manager, log_writer)

            def check_for_updates(self) -> list[Any]:
                return []

        with pytest.raises(TypeError, match="Can't instantiate abstract class"):
            IncompleteWatcher(vault_manager, log_writer)


class TestBaseWatcherRunLoop:
    """Tests for the run() method loop behavior."""

    @patch('ai_employee.watchers.base_watcher.time.sleep')
    def test_run_calls_check_for_updates(
        self,
        mock_sleep: MagicMock,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that run loop calls check_for_updates each cycle."""
        watcher = StubWatcher(vault_manager, log_writer, check_interval=1)

        # Stop after first check
        def stop_after_check(*args: Any, **kwargs: Any) -> None:
            if watcher.check_call_count >= 1:
                watcher.stop()

        mock_sleep.side_effect = stop_after_check

        watcher.run()
        assert watcher.check_call_count >= 1

    @patch('ai_employee.watchers.base_watcher.time.sleep')
    def test_run_calls_create_action_file_for_each_item(
        self,
        mock_sleep: MagicMock,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that create_action_file is called for each item."""
        watcher = StubWatcher(vault_manager, log_writer, check_interval=1)
        watcher.items_to_return = ['item1', 'item2', 'item3']

        def stop_after_check(*args: Any, **kwargs: Any) -> None:
            if watcher.check_call_count >= 1:
                watcher.stop()

        mock_sleep.side_effect = stop_after_check

        watcher.run()
        assert len(watcher.created_files) == 3

    @patch('ai_employee.watchers.base_watcher.time.sleep')
    def test_run_handles_empty_items(
        self,
        mock_sleep: MagicMock,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that empty items list is handled gracefully."""
        watcher = StubWatcher(vault_manager, log_writer, check_interval=1)
        watcher.items_to_return = []

        def stop_after_check(*args: Any, **kwargs: Any) -> None:
            if watcher.check_call_count >= 1:
                watcher.stop()

        mock_sleep.side_effect = stop_after_check

        watcher.run()
        assert watcher.check_call_count >= 1
        assert len(watcher.created_files) == 0


class TestBaseWatcherErrorHandling:
    """Tests for error handling in the run loop."""

    def test_transient_error_continues_running(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that TransientError is caught and loop continues."""
        watcher = StubWatcher(vault_manager, log_writer, check_interval=1)
        watcher.error_to_raise = TransientError('timeout')

        thread = threading.Thread(target=watcher.run, daemon=True)
        thread.start()
        time.sleep(0.5)  # Let it run one cycle

        # Should still be running (not crashed)
        assert watcher.is_running
        assert watcher.check_call_count >= 1

        watcher.stop()
        thread.join(timeout=3)

    def test_auth_error_creates_system_alert(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that AuthenticationError triggers a system alert."""
        watcher = StubWatcher(vault_manager, log_writer, check_interval=1)
        watcher.error_to_raise = AuthenticationError('invalid token')

        thread = threading.Thread(target=watcher.run, daemon=True)
        thread.start()
        time.sleep(0.5)  # Let it run one cycle

        # Check for alert file in Needs_Action
        needs_action_path = vault_manager.vault_path / 'Needs_Action'
        alert_files = list(needs_action_path.glob('ALERT_stub_watcher_*.md'))

        assert len(alert_files) >= 1

        watcher.stop()
        thread.join(timeout=3)

    def test_unexpected_error_creates_system_alert(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that unexpected exceptions trigger a system alert."""
        watcher = StubWatcher(vault_manager, log_writer, check_interval=1)
        watcher.error_to_raise = RuntimeError('unexpected error')

        thread = threading.Thread(target=watcher.run, daemon=True)
        thread.start()
        time.sleep(0.5)  # Let it run one cycle

        # Check for alert file in Needs_Action
        needs_action_path = vault_manager.vault_path / 'Needs_Action'
        alert_files = list(needs_action_path.glob('ALERT_stub_watcher_*.md'))

        assert len(alert_files) >= 1

        watcher.stop()
        thread.join(timeout=3)

    def test_create_action_file_error_doesnt_crash(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that error in create_action_file doesn't crash the loop."""
        watcher = StubWatcher(vault_manager, log_writer, check_interval=1)
        watcher.items_to_return = ['item1', 'item2']
        watcher.create_file_error = RuntimeError('file creation failed')

        thread = threading.Thread(target=watcher.run, daemon=True)
        thread.start()
        time.sleep(0.5)  # Let it run one cycle

        # Should still be running (not crashed)
        assert watcher.is_running

        watcher.stop()
        thread.join(timeout=3)


class TestBaseWatcherStop:
    """Tests for stop() and shutdown behavior."""

    def test_stop_sets_running_false(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that stop() sets _running to False."""
        watcher = StubWatcher(vault_manager, log_writer)
        watcher._running = True
        watcher.stop()
        assert not watcher.is_running

    def test_stop_causes_run_to_exit(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that calling stop() causes run() to exit within ~2 seconds."""
        watcher = StubWatcher(vault_manager, log_writer, check_interval=60)

        # Run in a thread
        thread = threading.Thread(target=watcher.run, daemon=True)
        thread.start()

        # Give it a moment to start
        time.sleep(0.1)
        assert watcher.is_running

        # Stop it
        watcher.stop()

        # Should exit quickly (within 2 seconds, not 60)
        thread.join(timeout=3)
        assert not thread.is_alive(), 'Watcher should have stopped'
        assert not watcher.is_running

    def test_is_running_property(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that is_running reflects the _running state."""
        watcher = StubWatcher(vault_manager, log_writer)
        assert not watcher.is_running

        watcher._running = True
        assert watcher.is_running

        watcher._running = False
        assert not watcher.is_running


class TestSleepInterruptible:
    """Tests for _sleep_interruptible method."""

    def test_sleeps_for_duration(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that _sleep_interruptible completes without error."""
        watcher = StubWatcher(vault_manager, log_writer)
        # This should complete without error (using a small duration)
        watcher._sleep_interruptible(1)
        # If we get here, the method completed successfully
        assert True

    def test_interrupted_by_stop(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that sleep is interrupted when stop() is called."""
        watcher = StubWatcher(vault_manager, log_writer)

        # Start sleep in thread
        thread = threading.Thread(
            target=lambda: watcher._sleep_interruptible(60),
            daemon=True,
        )
        thread.start()

        # Stop after a short delay
        time.sleep(0.5)
        watcher.stop()

        # Should exit quickly
        thread.join(timeout=3)
        assert not thread.is_alive(), 'Sleep should have been interrupted'


class TestCreateSystemAlert:
    """Tests for _create_system_alert method."""

    def test_creates_file_in_needs_action(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that alert file is created in Needs_Action folder."""
        watcher = StubWatcher(vault_manager, log_writer)
        alert_path = watcher._create_system_alert(
            title='Test Alert',
            description='Testing alert creation',
            priority='high',
        )

        assert alert_path is not None
        needs_action_path = vault_manager.vault_path / 'Needs_Action'
        assert alert_path.parent == needs_action_path

    def test_alert_has_valid_frontmatter(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that alert file has parseable frontmatter."""
        watcher = StubWatcher(vault_manager, log_writer)
        alert_path = watcher._create_system_alert(
            title='Test Alert',
            description='Testing alert creation',
            priority='high',
        )

        assert alert_path is not None
        content = alert_path.read_text(encoding='utf-8')

        # Check for frontmatter delimiters
        assert content.startswith('---\n')
        assert '---\n' in content[4:]  # Second delimiter

    def test_alert_frontmatter_type_is_system_alert(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that frontmatter type is 'system_alert'."""
        from ai_employee.utils.markdown import parse_frontmatter

        watcher = StubWatcher(vault_manager, log_writer)
        alert_path = watcher._create_system_alert(
            title='Test Alert',
            description='Testing alert creation',
            priority='high',
        )

        assert alert_path is not None
        content = alert_path.read_text(encoding='utf-8')
        metadata, _ = parse_frontmatter(content)

        assert metadata['type'] == 'system_alert'

    def test_alert_includes_description(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that alert body includes the description text."""
        watcher = StubWatcher(vault_manager, log_writer)
        alert_path = watcher._create_system_alert(
            title='Test Alert',
            description='Testing alert creation',
            priority='high',
        )

        assert alert_path is not None
        content = alert_path.read_text(encoding='utf-8')

        assert 'Testing alert creation' in content

    def test_alert_filename_pattern(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that filename follows ALERT_{component}_{timestamp}.md pattern."""
        watcher = StubWatcher(vault_manager, log_writer)
        alert_path = watcher._create_system_alert(
            title='Test Alert',
            description='Testing alert creation',
            priority='high',
        )

        assert alert_path is not None
        assert alert_path.name.startswith('ALERT_stub_watcher_')
        assert alert_path.name.endswith('.md')

    def test_alert_returns_path(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that method returns the path to the created file."""
        watcher = StubWatcher(vault_manager, log_writer)
        alert_path = watcher._create_system_alert(
            title='Test Alert',
            description='Testing alert creation',
            priority='high',
        )

        assert alert_path is not None
        assert isinstance(alert_path, Path)

    def test_alert_returns_none_on_write_failure(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test that None is returned if file creation fails."""
        watcher = StubWatcher(vault_manager, log_writer)

        # Mock write_task_file to raise an exception
        with patch.object(
            vault_manager,
            'write_task_file',
            side_effect=RuntimeError('write failed'),
        ):
            alert_path = watcher._create_system_alert(
                title='Test Alert',
                description='Testing alert creation',
                priority='high',
            )

        assert alert_path is None
