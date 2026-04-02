
````markdown
# Current Task: 1.9 — Logging Configuration

## Objective
Build the centralized logging system providing dual output: human-readable console logs and structured JSONL audit trail files in the vault. This module is the backbone of observability — every action, decision, and state transition is recorded through it.

The system has two layers:
1. **Python `logging` integration** — `setup_logging()` configures standard Python loggers with a console handler and a custom JSONL file handler. All `logger.info(...)` calls across the project flow through this.
2. **Explicit audit log API** — `LogWriter` provides a high-level `log_action()` method that creates structured `LogEntry` objects and appends them to the vault's `/Logs/YYYY/MM/DD.jsonl` files.

## Files to Create/Modify

### 1. Implementation File
**Path:** `src/ai_employee/utils/logging_config.py`
**Action:** Create with full implementation

### 2. Test File
**Path:** `tests/unit/test_logging_config.py`
**Action:** Create new file

---

## Dependencies

```python
import json
import logging
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_employee.models.log_entry import LogEntry
from ai_employee.utils.security import mask_sensitive_data
```

Reference file locations:
- `specs/bronze-tier/breakdown/refs/exceptions.py`
- `specs/bronze-tier/breakdown/refs/security.py`
- `specs/bronze-tier/breakdown/refs/log_entry.py`

---

## Architecture Overview

```
┌─────────────────────────────────────────────┐
│  Application Code                           │
│  logger.info('Processing email...')         │
│  log_writer.log_action(component=..., ...)  │
│                                              │
├──────────────┬──────────────────────────────┤
│  Console     │  JSONL File Handler          │
│  Handler     │  (JSONLFileHandler)          │
│              │                              │
│  ┌────────┐  │  ┌────────────────────────┐  │
│  │ stderr │  │  │ /Logs/2026/01/07.jsonl │  │
│  └────────┘  │  └────────────────────────┘  │
└──────────────┴──────────────────────────────┘

LogWriter (explicit audit entries):
  log_action() → LogEntry → mask_sensitive → to_json_line() → append to .jsonl
  get_recent_entries() → read .jsonl → parse → list[LogEntry]
```

---

## Component 1: setup_logging()

```python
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
```

**Behavior:**
- Get the root logger
- Remove any existing handlers (to make setup idempotent)
- Determine log level: parameter → `LOG_LEVEL` env var → `logging.INFO`
- For `LOG_LEVEL` env var: use `getattr(logging, value.upper(), logging.INFO)`
- Create console handler writing to stderr with format:
  `'%(asctime)s | %(levelname)-8s | %(name)-25s | %(message)s'`
- Date format for console: `'%Y-%m-%d %H:%M:%S'`
- If `vault_path` is provided, create a `JSONLFileHandler` and add it
- Set root logger level

---

## Component 2: JSONLFileHandler

```python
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

    def emit(self, record: logging.LogRecord) -> None:
        """Write a log record as a JSON line to the daily log file.

        Args:
            record: The log record to write.
        """

    def _get_log_file_path(self, dt: datetime) -> Path:
        """Get the log file path for a given datetime.

        Creates the directory structure if it doesn't exist.

        Args:
            dt: Datetime to derive the file path from.

        Returns:
            Path to the JSONL log file for the given date.
        """

    def _record_to_json(self, record: logging.LogRecord) -> str:
        """Convert a log record to a compact JSON string.

        Args:
            record: The log record to convert.

        Returns:
            Compact JSON string (no trailing newline).
        """
```

**emit() Behavior:**
- Get current UTC datetime
- Get the log file path for that date (creates directories)
- Convert the record to JSON
- Append to the file with a trailing newline
- Wrap file I/O in try/except to prevent logging errors from crashing the app
- On I/O error, call `self.handleError(record)` (standard Handler pattern)

**_get_log_file_path() Behavior:**
- Build path: `self.logs_dir / YYYY / MM / DD.jsonl`
- Use zero-padded month and day (e.g., `01`, `07`)
- Create parent directories with `mkdir(parents=True, exist_ok=True)`
- Return the Path

**_record_to_json() Behavior:**
- Create a dict with:
  - `timestamp`: ISO-8601 UTC from record's created time
  - `level`: record.levelname
  - `logger`: record.name
  - `message`: record.getMessage()
- Use `json.dumps()` with `separators=(',', ':')` for compact output
- If the record has an `exc_info` and it's truthy, add `exception` key with formatted traceback
- Return the JSON string (no trailing newline)

---

## Component 3: LogWriter

```python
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

    def _get_log_file_path(self, dt: datetime) -> Path:
        """Get the log file path for a given datetime.

        Creates the directory structure if it doesn't exist.

        Args:
            dt: Datetime to derive the file path from.

        Returns:
            Path to the JSONL log file for the given date.
        """
```

**log_action() Behavior:**
1. Create timestamp: `datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')`
2. Create a `LogEntry` with all provided fields
3. Call `entry.mask_sensitive()` to get a masked copy
4. Call `masked_entry.to_json_line()` to get the JSON string
5. Get today's log file path (create directories)
6. Acquire the lock, append the JSON line + newline to the file
7. Return the masked LogEntry

**get_recent_entries() Behavior:**
1. If `date` is None, use `datetime.now(timezone.utc)`
2. Get the log file path for that date
3. If the file doesn't exist, return empty list
4. Read all lines from the file
5. Take the last `count` lines
6. Parse each line with `LogEntry.from_json_line()`
7. Skip lines that fail to parse (log a warning but don't crash)
8. Return the list

**_get_log_file_path() Behavior:**
- Same as JSONLFileHandler: `self.logs_dir / YYYY / MM / DD.jsonl`
- Create directories with `mkdir(parents=True, exist_ok=True)`

---

## Module Structure

```python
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
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_employee.models.log_entry import LogEntry
from ai_employee.utils.security import mask_sensitive_data

logger = logging.getLogger(__name__)

# Console format constants
_CONSOLE_FORMAT = '%(asctime)s | %(levelname)-8s | %(name)-25s | %(message)s'
_CONSOLE_DATE_FORMAT = '%Y-%m-%d %H:%M:%S'


def setup_logging(
    vault_path: Path | None = None,
    level: int | None = None,
) -> None:
    ...


class JSONLFileHandler(logging.Handler):
    """Custom logging handler writing JSON lines to daily log files."""

    def __init__(self, vault_path: Path) -> None:
        ...

    def emit(self, record: logging.LogRecord) -> None:
        ...

    def _get_log_file_path(self, dt: datetime) -> Path:
        ...

    def _record_to_json(self, record: logging.LogRecord) -> str:
        ...


class LogWriter:
    """High-level API for writing structured audit log entries."""

    def __init__(self, vault_path: Path) -> None:
        ...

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
        ...

    def get_recent_entries(
        self,
        count: int = 20,
        date: datetime | None = None,
    ) -> list[LogEntry]:
        ...

    def _get_log_file_path(self, dt: datetime) -> Path:
        ...
```

---

## Tests to Implement

### tests/unit/test_logging_config.py

```python
"""Tests for logging configuration module."""

import json
import logging
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from ai_employee.models.log_entry import LogEntry
from ai_employee.utils.logging_config import (
    JSONLFileHandler,
    LogWriter,
    setup_logging,
)
```

### Test Classes and Methods

```python
class TestSetupLogging:
    """Tests for setup_logging function."""

    def test_setup_logging_creates_console_handler(self, tmp_path: Path) -> None:
        """Test that setup_logging adds a console StreamHandler to root logger."""

    def test_setup_logging_creates_jsonl_handler(self, tmp_path: Path) -> None:
        """Test that setup_logging adds a JSONLFileHandler when vault_path provided."""

    def test_setup_logging_no_jsonl_handler_without_vault_path(self) -> None:
        """Test that no JSONLFileHandler is added when vault_path is None."""

    def test_setup_logging_respects_level_parameter(self, tmp_path: Path) -> None:
        """Test that the level parameter sets the root logger level."""

    def test_setup_logging_reads_log_level_env_var(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that LOG_LEVEL env var is used when level param is None."""

    def test_setup_logging_defaults_to_info(self, tmp_path: Path) -> None:
        """Test that default level is INFO when no param or env var."""

    def test_setup_logging_idempotent(self, tmp_path: Path) -> None:
        """Test that calling setup_logging twice doesn't duplicate handlers."""


class TestJSONLFileHandler:
    """Tests for JSONLFileHandler."""

    def test_handler_creates_log_directory_structure(self, tmp_path: Path) -> None:
        """Test that emit creates /Logs/YYYY/MM/ directories."""

    def test_handler_writes_valid_json_lines(self, tmp_path: Path) -> None:
        """Test that each emitted record is valid JSON."""

    def test_handler_one_file_per_day(self, tmp_path: Path) -> None:
        """Test that log file path uses date-based naming DD.jsonl."""

    def test_handler_appends_to_existing_file(self, tmp_path: Path) -> None:
        """Test that multiple records are appended to the same file."""

    def test_handler_json_has_expected_fields(self, tmp_path: Path) -> None:
        """Test that JSON output includes timestamp, level, logger, message."""

    def test_handler_handles_io_error_gracefully(self, tmp_path: Path) -> None:
        """Test that I/O errors don't crash the application."""

    def test_get_log_file_path_creates_directories(self, tmp_path: Path) -> None:
        """Test that _get_log_file_path creates parent dirs."""

    def test_get_log_file_path_format(self, tmp_path: Path) -> None:
        """Test that path follows /Logs/YYYY/MM/DD.jsonl format."""

    def test_record_to_json_compact_format(self, tmp_path: Path) -> None:
        """Test that JSON output is compact (no extra whitespace)."""


class TestLogWriter:
    """Tests for LogWriter."""

    def test_log_action_appends_to_file(self, tmp_path: Path) -> None:
        """Test that log_action writes to the JSONL log file."""

    def test_log_action_includes_all_fields(self, tmp_path: Path) -> None:
        """Test that written entry has all provided fields."""

    def test_log_action_returns_log_entry(self, tmp_path: Path) -> None:
        """Test that log_action returns a LogEntry instance."""

    def test_log_action_masks_sensitive_data(self, tmp_path: Path) -> None:
        """Test that emails in input/output data are masked."""

    def test_log_action_creates_timestamp(self, tmp_path: Path) -> None:
        """Test that log_action auto-generates an ISO-8601 timestamp."""

    def test_log_action_creates_directories(self, tmp_path: Path) -> None:
        """Test that log_action creates the log directory structure."""

    def test_log_action_with_minimal_args(self, tmp_path: Path) -> None:
        """Test log_action with only required arguments."""

    def test_log_action_with_error(self, tmp_path: Path) -> None:
        """Test log_action with error field populated."""


class TestLogWriterGetRecentEntries:
    """Tests for LogWriter.get_recent_entries method."""

    def test_get_recent_entries_returns_correct_count(self, tmp_path: Path) -> None:
        """Test that get_recent_entries returns the requested number of entries."""

    def test_get_recent_entries_returns_all_when_fewer_exist(self, tmp_path: Path) -> None:
        """Test when fewer entries exist than requested count."""

    def test_get_recent_entries_empty_log(self, tmp_path: Path) -> None:
        """Test that empty/nonexistent log file returns empty list."""

    def test_get_recent_entries_returns_log_entry_objects(self, tmp_path: Path) -> None:
        """Test that returned items are LogEntry instances."""

    def test_get_recent_entries_most_recent_last(self, tmp_path: Path) -> None:
        """Test that entries are ordered with most recent last."""

    def test_get_recent_entries_skips_malformed_lines(self, tmp_path: Path) -> None:
        """Test that malformed JSON lines are skipped without crashing."""

    def test_get_recent_entries_specific_date(self, tmp_path: Path) -> None:
        """Test reading entries from a specific date."""


class TestLogWriterThreadSafety:
    """Tests for LogWriter thread safety."""

    def test_thread_safe_concurrent_writes(self, tmp_path: Path) -> None:
        """Test that concurrent writes from multiple threads don't corrupt data."""


class TestLogWriterGetLogFilePath:
    """Tests for LogWriter._get_log_file_path."""

    def test_path_format_matches_expected(self, tmp_path: Path) -> None:
        """Test that path format is Logs/YYYY/MM/DD.jsonl."""

    def test_creates_parent_directories(self, tmp_path: Path) -> None:
        """Test that parent directories are created automatically."""

    def test_zero_padded_month_and_day(self, tmp_path: Path) -> None:
        """Test that month and day are zero-padded."""
```

---

## Important Implementation Notes

### Thread Safety
- `LogWriter` must use `threading.Lock()` for all file write operations
- `JSONLFileHandler` inherits thread safety from `logging.Handler` (which has its own lock via `self.acquire()`/`self.release()`, but `emit()` is called inside the lock by the parent class)

### File Operations
- Always use `encoding='utf-8'` on all `open()` calls
- Use `'a'` mode for appending to log files
- Use `pathlib.Path` for all path operations

### Sensitive Data Masking
- `LogWriter.log_action()` MUST call `entry.mask_sensitive()` before writing
- The returned LogEntry should be the masked version
- `JSONLFileHandler` does NOT mask data (it captures raw Python log output)

### Error Resilience
- `JSONLFileHandler.emit()` must not crash the application on I/O errors
- `LogWriter.get_recent_entries()` must skip malformed lines
- Both should use proper exception handling (no bare except)

### Idempotency
- `setup_logging()` should be callable multiple times without duplicating handlers
- Clear existing handlers from the root logger before adding new ones

---

## Completion Checklist

- [ ] `src/ai_employee/utils/logging_config.py` has module-level docstring
- [ ] `setup_logging()` function configures console + optional JSONL handlers
- [ ] `setup_logging()` reads `LOG_LEVEL` env var as fallback
- [ ] `setup_logging()` is idempotent (no duplicate handlers on multiple calls)
- [ ] Console format: `'%(asctime)s | %(levelname)-8s | %(name)-25s | %(message)s'`
- [ ] `JSONLFileHandler` creates `/Logs/YYYY/MM/DD.jsonl` directory structure
- [ ] `JSONLFileHandler.emit()` writes valid compact JSON lines
- [ ] `JSONLFileHandler.emit()` handles I/O errors gracefully
- [ ] `LogWriter.__init__()` creates logs_dir and threading.Lock
- [ ] `LogWriter.log_action()` creates LogEntry, masks sensitive data, appends to file
- [ ] `LogWriter.log_action()` returns the masked LogEntry
- [ ] `LogWriter.get_recent_entries()` reads and parses last N entries
- [ ] `LogWriter.get_recent_entries()` skips malformed lines
- [ ] `LogWriter.get_recent_entries()` returns empty list for missing files
- [ ] Thread safety via `threading.Lock` in LogWriter
- [ ] All functions/methods have type hints (parameters + return)
- [ ] All functions/methods have Google-style docstrings
- [ ] Uses `logging.getLogger(__name__)` at module level
- [ ] No `print()` statements
- [ ] No bare `except:` clauses
- [ ] `encoding='utf-8'` on all `open()` calls
- [ ] Single quotes used throughout
- [ ] `tests/unit/test_logging_config.py` created with module docstring
- [ ] All test methods have docstrings and `-> None` return type
- [ ] All tests pass: `uv run pytest tests/unit/test_logging_config.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/utils/logging_config.py tests/unit/test_logging_config.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/utils/logging_config.py`
- [ ] Git commit: `feat(logging): dual-output logging with JSONL audit trail`
````
