"""Centralized logging configuration with dual-output support.

This module provides:
- setup_logging(): Configures Python's logging system with console
  and optional JSONL file handlers.
- JSONLFileHandler: Custom logging.Handler writing structured JSON
  lines to daily log files in the vault.
- LogWriter: High-level API for explicit audit log entries using
  the LogEntry data model.

Log File Structure:
    vault/Logs/YYYY/MM/DD.jsonl

    Each line is a complete JSON object that can be parsed independently.

Console Format:
    2026-01-07 10:30:00 | INFO     | gmail_watcher             | Polling for new emails

JSONL Format (from JSONLFileHandler — Python log records):
    {"timestamp":"2026-01-07T10:30:00Z","level":"INFO","logger":"gmail_watcher","message":"Polling for new emails"}

JSONL Format (from LogWriter — structured audit entries):
    {"timestamp":"2026-01-07T10:30:00Z","component":"gmail_watcher","action":"poll_gmail","result":"success","input":null,"output":null,"error":null,"duration_ms":1245,"dry_run":false}

Usage:
    >>> from pathlib import Path
    >>> from ai_employee.utils.logging_config import setup_logging, LogWriter
    >>>
    >>> # Configure logging
    >>> setup_logging(vault_path=Path('/vault'), level=logging.DEBUG)
    >>>
    >>> # Use standard Python logging (goes to console + JSONL)
    >>> import logging
    >>> logger = logging.getLogger(__name__)
    >>> logger.info('System started')
    >>>
    >>> # Use LogWriter for structured audit entries
    >>> writer = LogWriter(vault_path=Path('/vault'))
    >>> writer.log_action(
    ...     component='gmail_watcher',
    ...     action='poll_gmail',
    ...     result='success',
    ...     duration_ms=1245,
    ... )
"""

import json
import logging
import os
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ai_employee.models.log_entry import LogEntry

logger = logging.getLogger(__name__)

# Console format constants
_CONSOLE_FORMAT = '%(asctime)s | %(levelname)-8s | %(name)-25s | %(message)s'
_CONSOLE_DATE_FORMAT = '%Y-%m-%d %H:%M:%S'


def setup_logging(
    vault_path: Path | None = None,
    level: int | None = None,
) -> None:
    """Configure the root logger with console and optional JSONL handlers.

    Sets up dual-output logging:
    - Console handler (stderr): human-readable format for development
    - JSONL file handler (optional): structured JSON lines in vault /Logs dir

    The log level can be set via:
    1. The `level` parameter (highest priority)
    2. The `LOG_LEVEL` environment variable (e.g., 'DEBUG', 'INFO')
    3. Default: logging.INFO

    Args:
        vault_path: Path to the vault root. If provided, a JSONLFileHandler
            is added writing to vault/Logs/YYYY/MM/DD.jsonl. If None,
            only console logging is configured.
        level: Logging level override. If None, reads from LOG_LEVEL
            env var or defaults to INFO.

    Example:
        >>> from pathlib import Path
        >>> setup_logging(vault_path=Path('/vault'), level=logging.DEBUG)
    """
    root = logging.getLogger()

    # Remove existing handlers to make setup idempotent
    root.handlers.clear()

    # Determine log level
    if level is not None:
        log_level = level
    else:
        level_str = os.getenv('LOG_LEVEL', 'INFO')
        log_level = getattr(logging, level_str.upper(), logging.INFO)

    # Create console handler writing to stderr
    console_handler = logging.StreamHandler()
    console_formatter = logging.Formatter(fmt=_CONSOLE_FORMAT, datefmt=_CONSOLE_DATE_FORMAT)
    console_handler.setFormatter(console_formatter)
    root.addHandler(console_handler)

    # Add JSONL file handler if vault_path is provided
    if vault_path is not None:
        jsonl_handler = JSONLFileHandler(vault_path)
        root.addHandler(jsonl_handler)

    # Set root logger level
    root.setLevel(log_level)


class JSONLFileHandler(logging.Handler):
    """Custom logging handler that writes JSON lines to daily log files.

    Creates log files organized by date in the vault's /Logs directory:
        /Logs/YYYY/MM/DD.jsonl

    Each log record is converted to a compact JSON line and appended
    to the appropriate day's file. Directory structure is created
    automatically.

    Thread safety is provided by the parent Handler's lock.

    Attributes:
        logs_dir: Base directory for log files (vault_path / 'Logs').
    """

    def __init__(self, vault_path: Path) -> None:
        """Initialize the JSONL file handler.

        Args:
            vault_path: Path to the vault root directory.
        """
        super().__init__()
        self.logs_dir = vault_path / 'Logs'

    def emit(self, record: logging.LogRecord) -> None:
        """Write a log record as a JSON line to the daily log file.

        Args:
            record: The log record to write.
        """
        try:
            # Get current UTC datetime
            dt = datetime.fromtimestamp(record.created, tz=UTC)

            # Get the log file path for that date (creates directories)
            log_file_path = self._get_log_file_path(dt)

            # Convert the record to JSON
            json_line = self._record_to_json(record)

            # Append to the file with a trailing newline
            with open(log_file_path, 'a', encoding='utf-8') as f:
                f.write(json_line + '\n')
        except Exception:
            # On I/O error, call self.handleError(record) (standard Handler pattern)
            self.handleError(record)

    def _get_log_file_path(self, dt: datetime) -> Path:
        """Get the log file path for a given datetime.

        Creates the directory structure if it doesn't exist.

        Args:
            dt: Datetime to derive the file path from.

        Returns:
            Path to the JSONL log file for the given date.
        """
        # Build path: self.logs_dir / YYYY / MM / DD.jsonl
        # Use zero-padded month and day (e.g., `01`, `07`)
        year = dt.year
        month = dt.month
        day = dt.day

        log_file_path = self.logs_dir / str(year) / f'{month:02d}' / f'{day:02d}.jsonl'

        # Create parent directories with mkdir(parents=True, exist_ok=True)
        log_file_path.parent.mkdir(parents=True, exist_ok=True)

        return log_file_path

    def _record_to_json(self, record: logging.LogRecord) -> str:
        """Convert a log record to a compact JSON string.

        Args:
            record: The log record to convert.

        Returns:
            Compact JSON string (no trailing newline).
        """
        # Create a dict with:
        # - timestamp: ISO-8601 UTC from record's created time
        # - level: record.levelname
        # - logger: record.name
        # - message: record.getMessage()
        timestamp = datetime.fromtimestamp(record.created, tz=UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
        data = {
            'timestamp': timestamp,
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
        }

        # If the record has an exc_info and it's truthy, add exception key with formatted traceback
        if record.exc_info and record.exc_info[0] is not None:
            import traceback

            data['exception'] = ''.join(traceback.format_exception(*record.exc_info))

        # Use json.dumps() with separators=(',', ':') for compact output
        return json.dumps(data, separators=(',', ':'))


class LogWriter:
    """High-level API for writing structured audit log entries.

    Provides explicit methods for recording actions, decisions, and
    state transitions as LogEntry objects serialized to JSONL files
    in the vault's /Logs directory.

    Unlike the JSONLFileHandler (which captures Python logging output),
    LogWriter creates structured LogEntry objects with specific fields
    like component, action, result, duration, etc.

    Thread safety is ensured via a threading.Lock.

    Attributes:
        logs_dir: Base directory for log files (vault_path / 'Logs').

    Example:
        >>> from pathlib import Path
        >>> writer = LogWriter(vault_path=Path('/vault'))
        >>> writer.log_action(
        ...     component='gmail_watcher',
        ...     action='poll_gmail',
        ...     result='success',
        ...     duration_ms=1245,
        ... )
    """

    def __init__(self, vault_path: Path) -> None:
        """Initialize the LogWriter.

        Args:
            vault_path: Path to the vault root directory.
        """
        self.logs_dir = vault_path / 'Logs'
        self._lock = threading.Lock()

    def log_action(
        self,
        component: str,
        action: str,
        result: str,
        input_data: dict[str, Any] | None = None,
        output_data: dict[str, Any] | None = None,
        error: str | None = None,
        duration_ms: int | None = None,
        dry_run: bool = False,
    ) -> LogEntry:
        """Record a structured audit log entry.

        Creates a LogEntry with the current UTC timestamp, masks
        sensitive data, serializes to JSON, and appends to today's
        log file.

        Args:
            component: Name of the component performing the action.
            action: Descriptive name of the action.
            result: Outcome ('success', 'failure', etc.).
            input_data: Input parameters (optional).
            output_data: Output/results (optional).
            error: Error message if result is 'failure' (optional).
            duration_ms: Duration in milliseconds (optional).
            dry_run: Whether this was a dry run.

        Returns:
            The LogEntry that was written (after masking).

        Example:
            >>> entry = writer.log_action(
            ...     component='gmail_watcher',
            ...     action='poll_gmail',
            ...     result='success',
            ...     input_data={'query': 'is:unread'},
            ...     duration_ms=1245,
            ... )
            >>> entry.component
            'gmail_watcher'
        """
        # Create timestamp: datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        timestamp = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')

        # Create a LogEntry with all provided fields
        entry = LogEntry(
            timestamp=timestamp,
            component=component,
            action=action,
            result=result,
            input_data=input_data,
            output_data=output_data,
            error=error,
            duration_ms=duration_ms,
            dry_run=dry_run,
        )

        # Call entry.mask_sensitive() to get a masked copy
        masked_entry = entry.mask_sensitive()

        # Call masked_entry.to_json_line() to get the JSON string
        json_line = masked_entry.to_json_line()

        # Get today's log file path (create directories)
        today = datetime.now(UTC)
        log_file_path = self._get_log_file_path(today)

        # Acquire the lock, append the JSON line + newline to the file
        with self._lock, open(log_file_path, 'a', encoding='utf-8') as f:
            f.write(json_line + '\n')

        # Return the masked LogEntry
        return masked_entry

    def get_recent_entries(
        self,
        count: int = 20,
        date: datetime | None = None,
    ) -> list[LogEntry]:
        """Read the most recent log entries from a day's log file.

        Args:
            count: Maximum number of entries to return.
            date: Date to read from. Defaults to today (UTC).

        Returns:
            List of LogEntry objects, most recent last.
            Returns empty list if log file doesn't exist.
        """
        # If date is None, use datetime.now(timezone.utc)
        if date is None:
            date = datetime.now(UTC)

        # Get the log file path for that date
        log_file_path = self._get_log_file_path(date)

        # If the file doesn't exist, return empty list
        if not log_file_path.exists():
            return []

        # Read all lines from the file
        with open(log_file_path, encoding='utf-8') as f:
            lines = f.readlines()

        # Take the last count lines
        recent_lines = lines[-count:]

        entries: list[LogEntry] = []
        for line in recent_lines:
            line = line.strip()
            if not line:
                continue  # Skip empty lines
            try:
                # Parse each line with LogEntry.from_json_line()
                entry = LogEntry.from_json_line(line)
                entries.append(entry)
            except ValueError:
                # Skip lines that fail to parse (log a warning but don't crash)
                continue

        return entries

    def _get_log_file_path(self, dt: datetime) -> Path:
        """Get the log file path for a given datetime.

        Creates the directory structure if it doesn't exist.

        Args:
            dt: Datetime to derive the file path from.

        Returns:
            Path to the JSONL log file for the given date.
        """
        # Same as JSONLFileHandler: self.logs_dir / YYYY / MM / DD.jsonl
        year = dt.year
        month = dt.month
        day = dt.day

        log_file_path = self.logs_dir / str(year) / f'{month:02d}' / f'{day:02d}.jsonl'

        # Create directories with mkdir(parents=True, exist_ok=True)
        log_file_path.parent.mkdir(parents=True, exist_ok=True)

        return log_file_path
