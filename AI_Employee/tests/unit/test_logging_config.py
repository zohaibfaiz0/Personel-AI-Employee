"""Tests for logging configuration module."""

import json
import logging
import threading
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest

from ai_employee.models.log_entry import LogEntry
from ai_employee.utils.logging_config import (
    JSONLFileHandler,
    LogWriter,
    setup_logging,
)


class TestSetupLogging:
    """Tests for setup_logging function."""

    def test_setup_logging_creates_console_handler(self, tmp_path: Path) -> None:
        """Test that setup_logging adds a console StreamHandler to root logger."""
        root = logging.getLogger()

        setup_logging(vault_path=tmp_path, level=logging.DEBUG)

        # Check that console handler was added
        console_handlers = [
            h
            for h in root.handlers
            if isinstance(h, logging.StreamHandler) and not isinstance(h, JSONLFileHandler)
        ]
        assert len(console_handlers) == 1

        # Clean up
        root.handlers.clear()

    def test_setup_logging_creates_jsonl_handler(self, tmp_path: Path) -> None:
        """Test that setup_logging adds a JSONLFileHandler when vault_path provided."""
        root = logging.getLogger()

        setup_logging(vault_path=tmp_path, level=logging.DEBUG)

        # Check that JSONLFileHandler was added
        jsonl_handlers = [h for h in root.handlers if isinstance(h, JSONLFileHandler)]
        assert len(jsonl_handlers) == 1

        # Clean up
        root.handlers.clear()

    def test_setup_logging_no_jsonl_handler_without_vault_path(self) -> None:
        """Test that no JSONLFileHandler is added when vault_path is None."""
        root = logging.getLogger()

        setup_logging(vault_path=None, level=logging.DEBUG)

        # Check that no JSONLFileHandler was added
        jsonl_handlers = [h for h in root.handlers if isinstance(h, JSONLFileHandler)]
        assert len(jsonl_handlers) == 0

        # Clean up
        root.handlers.clear()

    def test_setup_logging_respects_level_parameter(self, tmp_path: Path) -> None:
        """Test that the level parameter sets the root logger level."""
        root = logging.getLogger()

        setup_logging(vault_path=tmp_path, level=logging.WARNING)

        assert root.level == logging.WARNING

        # Clean up
        root.handlers.clear()

    def test_setup_logging_reads_log_level_env_var(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that LOG_LEVEL env var is used when level param is None."""
        root = logging.getLogger()

        monkeypatch.setenv('LOG_LEVEL', 'WARNING')
        setup_logging(vault_path=tmp_path, level=None)

        assert root.level == logging.WARNING

        # Clean up
        root.handlers.clear()

    def test_setup_logging_defaults_to_info(self, tmp_path: Path) -> None:
        """Test that default level is INFO when no param or env var."""
        root = logging.getLogger()

        setup_logging(vault_path=tmp_path, level=None)

        assert root.level == logging.INFO

        # Clean up
        root.handlers.clear()

    def test_setup_logging_idempotent(self, tmp_path: Path) -> None:
        """Test that calling setup_logging twice doesn't duplicate handlers."""
        root = logging.getLogger()

        setup_logging(vault_path=tmp_path, level=logging.DEBUG)
        first_handler_count = len(root.handlers)

        setup_logging(vault_path=tmp_path, level=logging.DEBUG)
        second_handler_count = len(root.handlers)

        assert first_handler_count == second_handler_count

        # Clean up
        root.handlers.clear()


class TestJSONLFileHandler:
    """Tests for JSONLFileHandler."""

    def test_handler_creates_log_directory_structure(self, tmp_path: Path) -> None:
        """Test that emit creates /Logs/YYYY/MM/ directories."""
        handler = JSONLFileHandler(vault_path=tmp_path)

        # Create a mock log record
        record = logging.LogRecord(
            name='test',
            level=logging.INFO,
            pathname='',
            lineno=0,
            msg='Test message',
            args=(),
            exc_info=None,
        )

        # Emit the record
        handler.emit(record)

        # Check that directory structure was created
        today = datetime.now(UTC)
        expected_path = tmp_path / 'Logs' / str(today.year) / f'{today.month:02d}'
        assert expected_path.exists()

    def test_handler_writes_valid_json_lines(self, tmp_path: Path) -> None:
        """Test that each emitted record is valid JSON."""
        handler = JSONLFileHandler(vault_path=tmp_path)

        record = logging.LogRecord(
            name='test.logger',
            level=logging.INFO,
            pathname='',
            lineno=0,
            msg='Test message',
            args=(),
            exc_info=None,
        )

        handler.emit(record)

        today = datetime.now(UTC)
        log_file = (
            tmp_path / 'Logs' / str(today.year) / f'{today.month:02d}' / f'{today.day:02d}.jsonl'
        )

        with open(log_file, encoding='utf-8') as f:
            line = f.readline().strip()

        # Should be valid JSON
        parsed = json.loads(line)
        assert 'timestamp' in parsed
        assert 'level' in parsed
        assert 'logger' in parsed
        assert 'message' in parsed

    def test_handler_one_file_per_day(self, tmp_path: Path) -> None:
        """Test that log file path uses date-based naming DD.jsonl."""
        handler = JSONLFileHandler(vault_path=tmp_path)

        record = logging.LogRecord(
            name='test',
            level=logging.INFO,
            pathname='',
            lineno=0,
            msg='Test message',
            args=(),
            exc_info=None,
        )

        handler.emit(record)

        today = datetime.now(UTC)
        expected_file = (
            tmp_path / 'Logs' / str(today.year) / f'{today.month:02d}' / f'{today.day:02d}.jsonl'
        )
        assert expected_file.exists()

    def test_handler_appends_to_existing_file(self, tmp_path: Path) -> None:
        """Test that multiple records are appended to the same file."""
        handler = JSONLFileHandler(vault_path=tmp_path)

        for i in range(3):
            record = logging.LogRecord(
                name='test',
                level=logging.INFO,
                pathname='',
                lineno=0,
                msg=f'Test message {i}',
                args=(),
                exc_info=None,
            )
            handler.emit(record)

        today = datetime.now(UTC)
        log_file = (
            tmp_path / 'Logs' / str(today.year) / f'{today.month:02d}' / f'{today.day:02d}.jsonl'
        )

        with open(log_file, encoding='utf-8') as f:
            lines = f.readlines()

        assert len(lines) == 3

    def test_handler_json_has_expected_fields(self, tmp_path: Path) -> None:
        """Test that JSON output includes timestamp, level, logger, message."""
        handler = JSONLFileHandler(vault_path=tmp_path)

        record = logging.LogRecord(
            name='test.logger',
            level=logging.INFO,
            pathname='',
            lineno=0,
            msg='Test message',
            args=(),
            exc_info=None,
        )

        handler.emit(record)

        today = datetime.now(UTC)
        log_file = (
            tmp_path / 'Logs' / str(today.year) / f'{today.month:02d}' / f'{today.day:02d}.jsonl'
        )

        with open(log_file, encoding='utf-8') as f:
            line = f.readline().strip()

        parsed = json.loads(line)
        assert 'timestamp' in parsed
        assert 'level' in parsed
        assert 'logger' in parsed
        assert 'message' in parsed

    def test_handler_handles_io_error_gracefully(self, tmp_path: Path) -> None:
        """Test that I/O errors don't crash the application."""
        handler = JSONLFileHandler(vault_path=tmp_path)

        # Mock open to raise an exception
        with patch(
            'ai_employee.utils.logging_config.open', side_effect=OSError('Permission denied')
        ):
            record = logging.LogRecord(
                name='test',
                level=logging.INFO,
                pathname='',
                lineno=0,
                msg='Test message',
                args=(),
                exc_info=None,
            )

            # Should not raise an exception
            handler.emit(record)

    def test_get_log_file_path_creates_directories(self, tmp_path: Path) -> None:
        """Test that _get_log_file_path creates parent dirs."""
        handler = JSONLFileHandler(vault_path=tmp_path)

        dt = datetime(2026, 1, 7, tzinfo=UTC)
        path = handler._get_log_file_path(dt)

        # Check that the path is correct
        expected = tmp_path / 'Logs' / '2026' / '01' / '07.jsonl'
        assert path == expected

        # Check that parent directories were created
        assert path.parent.exists()

    def test_get_log_file_path_format(self, tmp_path: Path) -> None:
        """Test that path follows /Logs/YYYY/MM/DD.jsonl format."""
        handler = JSONLFileHandler(vault_path=tmp_path)

        dt = datetime(2026, 1, 7, tzinfo=UTC)
        path = handler._get_log_file_path(dt)

        expected = tmp_path / 'Logs' / '2026' / '01' / '07.jsonl'
        assert path == expected

    def test_record_to_json_compact_format(self, tmp_path: Path) -> None:
        """Test that JSON output is compact (no extra whitespace)."""
        handler = JSONLFileHandler(vault_path=tmp_path)

        record = logging.LogRecord(
            name='test.logger',
            level=logging.INFO,
            pathname='',
            lineno=0,
            msg='Test message',
            args=(),
            exc_info=None,
        )

        json_str = handler._record_to_json(record)

        # Should not contain extra whitespace
        assert ': ' not in json_str
        assert ', ' not in json_str


class TestLogWriter:
    """Tests for LogWriter."""

    def test_log_action_appends_to_file(self, tmp_path: Path) -> None:
        """Test that log_action writes to the JSONL log file."""
        writer = LogWriter(vault_path=tmp_path)

        writer.log_action(
            component='test_component',
            action='test_action',
            result='success',
        )

        today = datetime.now(UTC)
        log_file = (
            tmp_path / 'Logs' / str(today.year) / f'{today.month:02d}' / f'{today.day:02d}.jsonl'
        )

        assert log_file.exists()
        with open(log_file, encoding='utf-8') as f:
            content = f.read().strip()
            assert content != ''

    def test_log_action_includes_all_fields(self, tmp_path: Path) -> None:
        """Test that written entry has all provided fields."""
        input_data = {'test': 'value'}
        output_data = {'result': 'ok'}

        writer = LogWriter(vault_path=tmp_path)
        entry = writer.log_action(
            component='test_component',
            action='test_action',
            result='success',
            input_data=input_data,
            output_data=output_data,
            duration_ms=1234,
            dry_run=True,
        )

        # Check that all fields are set correctly
        assert entry.component == 'test_component'
        assert entry.action == 'test_action'
        assert entry.result == 'success'
        assert entry.input_data == input_data  # After masking
        assert entry.output_data == output_data  # After masking
        assert entry.duration_ms == 1234
        assert entry.dry_run is True

    def test_log_action_returns_log_entry(self, tmp_path: Path) -> None:
        """Test that log_action returns a LogEntry instance."""
        writer = LogWriter(vault_path=tmp_path)
        result = writer.log_action(
            component='test_component',
            action='test_action',
            result='success',
        )

        assert isinstance(result, LogEntry)

    def test_log_action_masks_sensitive_data(self, tmp_path: Path) -> None:
        """Test that emails in input/output data are masked."""
        input_data = {'email': 'test@example.com', 'other': 'data'}

        writer = LogWriter(vault_path=tmp_path)
        entry = writer.log_action(
            component='test_component',
            action='test_action',
            result='success',
            input_data=input_data,
        )

        # The returned entry should have masked sensitive data
        assert 't***@example.com' in str(entry.input_data['email'])

    def test_log_action_creates_timestamp(self, tmp_path: Path) -> None:
        """Test that log_action auto-generates an ISO-8601 timestamp."""
        writer = LogWriter(vault_path=tmp_path)
        entry = writer.log_action(
            component='test_component',
            action='test_action',
            result='success',
        )

        # Should have a valid timestamp
        assert entry.timestamp is not None
        # Should be in ISO-8601 format
        datetime.fromisoformat(entry.timestamp.replace('Z', '+00:00'))

    def test_log_action_creates_directories(self, tmp_path: Path) -> None:
        """Test that log_action creates the log directory structure."""
        writer = LogWriter(vault_path=tmp_path)
        writer.log_action(
            component='test_component',
            action='test_action',
            result='success',
        )

        # Check that directory structure was created
        today = datetime.now(UTC)
        expected_dir = tmp_path / 'Logs' / str(today.year) / f'{today.month:02d}'
        assert expected_dir.exists()

    def test_log_action_with_minimal_args(self, tmp_path: Path) -> None:
        """Test log_action with only required arguments."""
        writer = LogWriter(vault_path=tmp_path)
        entry = writer.log_action(
            component='test_component',
            action='test_action',
            result='success',
        )

        assert entry.component == 'test_component'
        assert entry.action == 'test_action'
        assert entry.result == 'success'

    def test_log_action_with_error(self, tmp_path: Path) -> None:
        """Test log_action with error field populated."""
        writer = LogWriter(vault_path=tmp_path)
        entry = writer.log_action(
            component='test_component',
            action='test_action',
            result='failure',
            error='Something went wrong',
        )

        assert entry.error == 'Something went wrong'


class TestLogWriterGetRecentEntries:
    """Tests for LogWriter.get_recent_entries method."""

    def test_get_recent_entries_returns_correct_count(self, tmp_path: Path) -> None:
        """Test that get_recent_entries returns the requested number of entries."""
        writer = LogWriter(vault_path=tmp_path)

        # Write 5 entries
        for i in range(5):
            writer.log_action(
                component='test_component',
                action=f'test_action_{i}',
                result='success',
            )

        # Request 3 most recent
        entries = writer.get_recent_entries(count=3)

        assert len(entries) == 3

    def test_get_recent_entries_returns_all_when_fewer_exist(self, tmp_path: Path) -> None:
        """Test when fewer entries exist than requested count."""
        writer = LogWriter(vault_path=tmp_path)

        # Write 2 entries
        for i in range(2):
            writer.log_action(
                component='test_component',
                action=f'test_action_{i}',
                result='success',
            )

        # Request 5 (more than exist)
        entries = writer.get_recent_entries(count=5)

        assert len(entries) == 2

    def test_get_recent_entries_empty_log(self, tmp_path: Path) -> None:
        """Test that empty/nonexistent log file returns empty list."""
        writer = LogWriter(vault_path=tmp_path)

        # Request from a date when no logs exist
        entries = writer.get_recent_entries(count=5)

        assert len(entries) == 0

    def test_get_recent_entries_returns_log_entry_objects(self, tmp_path: Path) -> None:
        """Test that returned items are LogEntry instances."""
        writer = LogWriter(vault_path=tmp_path)

        writer.log_action(
            component='test_component',
            action='test_action',
            result='success',
        )

        entries = writer.get_recent_entries(count=1)

        assert len(entries) == 1
        assert isinstance(entries[0], LogEntry)

    def test_get_recent_entries_most_recent_last(self, tmp_path: Path) -> None:
        """Test that entries are ordered with most recent last."""
        writer = LogWriter(vault_path=tmp_path)

        # Write 3 entries with different actions
        for i in range(3):
            writer.log_action(
                component='test_component',
                action=f'test_action_{i}',
                result='success',
            )

        entries = writer.get_recent_entries(count=3)

        # Most recent should be last in the list
        assert entries[-1].action == 'test_action_2'

    def test_get_recent_entries_skips_malformed_lines(self, tmp_path: Path) -> None:
        """Test that malformed JSON lines are skipped without crashing."""
        writer = LogWriter(vault_path=tmp_path)

        # Write a valid entry
        writer.log_action(
            component='test_component',
            action='valid_action',
            result='success',
        )

        # Manually add a malformed line to the log file
        today = datetime.now(UTC)
        log_file = (
            tmp_path / 'Logs' / str(today.year) / f'{today.month:02d}' / f'{today.day:02d}.jsonl'
        )

        with open(log_file, 'a', encoding='utf-8') as f:
            f.write('{"invalid": json, line without quotes\n')

        # Should not crash and should return the valid entry
        entries = writer.get_recent_entries(count=5)

        # Only the valid entry should be returned
        assert len(entries) == 1
        assert entries[0].action == 'valid_action'

    def test_get_recent_entries_specific_date(self, tmp_path: Path) -> None:
        """Test reading entries from a specific date."""
        writer = LogWriter(vault_path=tmp_path)

        # Write an entry for a specific date
        specific_date = datetime(2026, 1, 7, tzinfo=UTC)

        # We'll write to the specific date by manipulating the file directly
        log_file = tmp_path / 'Logs' / '2026' / '01' / '07.jsonl'
        log_file.parent.mkdir(parents=True, exist_ok=True)

        entry = LogEntry(
            timestamp='2026-01-07T10:30:00Z',
            component='test_component',
            action='test_action',
            result='success',
        )

        with open(log_file, 'w', encoding='utf-8') as f:
            f.write(entry.to_json_line() + '\n')

        # Read from the specific date
        entries = writer.get_recent_entries(count=5, date=specific_date)

        assert len(entries) == 1
        assert entries[0].action == 'test_action'


class TestLogWriterThreadSafety:
    """Tests for LogWriter thread safety."""

    def test_thread_safe_concurrent_writes(self, tmp_path: Path) -> None:
        """Test that concurrent writes from multiple threads don't corrupt data."""
        writer = LogWriter(vault_path=tmp_path)

        def write_entries(thread_id: int) -> None:
            for i in range(10):
                writer.log_action(
                    component='test_component',
                    action=f'thread_{thread_id}_action_{i}',
                    result='success',
                )

        # Create multiple threads that write concurrently
        threads = []
        for thread_id in range(5):
            thread = threading.Thread(target=write_entries, args=(thread_id,))
            threads.append(thread)

        # Start all threads
        for thread in threads:
            thread.start()

        # Wait for all threads to complete
        for thread in threads:
            thread.join()

        # Check that all entries were written correctly
        entries = writer.get_recent_entries(
            count=100
        )  # Should have 50 entries (5 threads x 10 actions each)

        # Count unique actions to ensure no corruption
        actions = [entry.action for entry in entries]
        assert len(actions) == 50  # 50 total entries


class TestLogWriterGetLogFilePath:
    """Tests for LogWriter._get_log_file_path."""

    def test_path_format_matches_expected(self, tmp_path: Path) -> None:
        """Test that path format is Logs/YYYY/MM/DD.jsonl."""
        writer = LogWriter(vault_path=tmp_path)

        dt = datetime(2026, 1, 7, tzinfo=UTC)
        path = writer._get_log_file_path(dt)

        expected = tmp_path / 'Logs' / '2026' / '01' / '07.jsonl'
        assert path == expected

    def test_creates_parent_directories(self, tmp_path: Path) -> None:
        """Test that parent directories are created automatically."""
        writer = LogWriter(vault_path=tmp_path)

        dt = datetime(2026, 1, 7, tzinfo=UTC)
        path = writer._get_log_file_path(dt)

        assert path.parent.exists()

    def test_zero_padded_month_and_day(self, tmp_path: Path) -> None:
        """Test that month and day are zero-padded."""
        writer = LogWriter(vault_path=tmp_path)

        # Test with single digit month and day
        dt = datetime(2026, 1, 7, tzinfo=UTC)  # Jan 7
        path = writer._get_log_file_path(dt)

        expected = tmp_path / 'Logs' / '2026' / '01' / '07.jsonl'
        assert path == expected

        # Test with double digit month and day
        dt2 = datetime(2026, 12, 25, tzinfo=UTC)  # Dec 25
        path2 = writer._get_log_file_path(dt2)

        expected2 = tmp_path / 'Logs' / '2026' / '12' / '25.jsonl'
        assert path2 == expected2
