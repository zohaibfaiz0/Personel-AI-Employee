# Current Task: 2.1 — Base Watcher Abstract Class

## Objective
Create the abstract base class that all watchers (Gmail, Filesystem) inherit from. The BaseWatcher provides the common run loop with error handling, a stop mechanism for graceful shutdown, and a system alert creation helper. Concrete subclasses only need to implement two abstract methods: `check_for_updates()` and `create_action_file()`.

This is the first task in Phase 2: Perception.

## Files to Create

### 1. Implementation File
**Path:** `src/ai_employee/watchers/base_watcher.py`
**Action:** Create new file

### 2. Test File
**Path:** `tests/unit/test_base_watcher.py`
**Action:** Create new file

---

## Dependencies

```python
import logging
import time
import threading
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_employee.exceptions import (
    AIEmployeeError,
    AuthenticationError,
    TransientError,
)
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import VaultManager
```

---

## Architecture Overview

```
BaseWatcher (ABC)
├── run()                    — Main loop: check → process → sleep → repeat
├── stop()                   — Sets _running = False to exit loop
├── is_running (property)    — Returns _running flag
├── check_for_updates()      — ABSTRACT: returns list of new items
├── create_action_file()     — ABSTRACT: creates task file from item
├── _sleep_interruptible()   — Sleeps in small increments, checking _running
└── _create_system_alert()   — Writes alert file to Needs_Action

GmailWatcher(BaseWatcher)       ← Task 2.2
FilesystemWatcher(BaseWatcher)  ← Task 2.3
```

---

## BaseWatcher Class

```python
class BaseWatcher(ABC):
    """Abstract base class for all event watchers.

    Watchers are long-running components that detect external events
    (new emails, dropped files, etc.) and create task files in the
    vault for the orchestrator to process.

    The base class provides:
    - A run loop with configurable check interval
    - Error handling for transient, authentication, and unexpected errors
    - Graceful shutdown via stop()
    - System alert creation for critical errors
    - Interruptible sleep to allow fast shutdown

    Subclasses must implement:
    - check_for_updates(): Detect new items to process
    - create_action_file(): Create a vault task file from a detected item

    Error Handling Strategy:
    - TransientError: Log warning, continue to next cycle (will retry)
    - AuthenticationError: Create system alert, continue (needs human fix)
    - Any other Exception: Log error, create system alert, continue

    The watcher never crashes — it logs errors and keeps running.
    Only stop() or a KeyboardInterrupt will terminate the loop.

    Attributes:
        _vault_manager: VaultManager for file operations.
        _log_writer: LogWriter for audit logging.
        _check_interval: Seconds between checks.
        _running: Whether the run loop is active.
        _component_name: Name of this watcher for logging.

    Example:
        >>> class MyWatcher(BaseWatcher):
        ...     def check_for_updates(self) -> list[dict]:
        ...         return [{'id': '1', 'data': 'test'}]
        ...     def create_action_file(self, item: dict) -> Path:
        ...         return self._vault_manager.write_task_file(...)
        ...
        >>> watcher = MyWatcher(vault_manager, log_writer, check_interval=60)
        >>> watcher.run()  # Blocks until stop() is called
    """
```

### Constructor

```python
def __init__(
    self,
    vault_manager: VaultManager,
    log_writer: LogWriter,
    check_interval: int = 120,
    component_name: str = 'watcher',
) -> None:
    """Initialize the BaseWatcher.

    Args:
        vault_manager: VaultManager instance for file operations.
        log_writer: LogWriter instance for audit logging.
        check_interval: Seconds between update checks. Defaults to 120.
        component_name: Name used in log entries. Defaults to 'watcher'.
    """
```

**Behavior:**
- Store all parameters as private attributes (`_vault_manager`, `_log_writer`, `_check_interval`, `_component_name`)
- Initialize `_running: bool = False`
- Create logger: `self._logger = logging.getLogger(component_name)`

---

### Abstract Methods

```python
@abstractmethod
def check_for_updates(self) -> list[Any]:
    """Check for new items to process.

    Subclasses implement this to poll their data source
    (Gmail API, filesystem, etc.) for new items.

    Returns:
        List of new items found. Each item will be passed
        to create_action_file(). Empty list if no new items.
    """

@abstractmethod
def create_action_file(self, item: Any) -> Path:
    """Create a task file in the vault for a detected item.

    Subclasses implement this to generate a properly formatted
    Markdown file with frontmatter and write it to the vault.

    Args:
        item: A single item from check_for_updates().

    Returns:
        Path to the created task file.
    """
```

---

### run()

```python
def run(self) -> None:
    """Start the watcher's main run loop.

    Runs continuously until stop() is called. Each cycle:
    1. Calls check_for_updates() to find new items
    2. Calls create_action_file() for each item
    3. Logs results
    4. Sleeps for check_interval seconds (interruptible)

    Error handling:
    - TransientError: Logs warning, continues to next cycle
    - AuthenticationError: Creates system alert, continues
    - Other exceptions: Logs error, creates system alert, continues

    The loop never crashes — only stop() or KeyboardInterrupt exits.
    """
```

**Behavior:**
```python
self._running = True
self._logger.info('Starting %s (interval: %ds)', self._component_name, self._check_interval)

while self._running:
    try:
        # 1. Check for updates
        items = self.check_for_updates()

        # 2. Process each item
        for item in items:
            try:
                filepath = self.create_action_file(item)
                self._logger.info('Created action file: %s', filepath.name)
                self._log_writer.log_action(
                    component=self._component_name,
                    action='create_action_file',
                    result='success',
                    output_data={'file': str(filepath.name)},
                )
            except Exception as e:
                self._logger.error('Failed to create action file: %s', e)
                self._log_writer.log_action(
                    component=self._component_name,
                    action='create_action_file',
                    result='failure',
                    error=str(e),
                )

        # 3. Log cycle result
        if items:
            self._logger.info(
                '%s found %d new item(s)',
                self._component_name, len(items),
            )

    except TransientError as e:
        self._logger.warning('Transient error (will retry): %s', e)
        self._log_writer.log_action(
            component=self._component_name,
            action='check_for_updates',
            result='retry',
            error=str(e),
        )

    except AuthenticationError as e:
        self._logger.error('Authentication error: %s', e)
        self._create_system_alert(
            title=f'Authentication Error: {self._component_name}',
            description=str(e),
            priority='critical',
        )
        self._log_writer.log_action(
            component=self._component_name,
            action='check_for_updates',
            result='failure',
            error=str(e),
        )

    except Exception as e:
        self._logger.error('Unexpected error: %s', e)
        self._create_system_alert(
            title=f'Error in {self._component_name}',
            description=str(e),
            priority='high',
        )
        self._log_writer.log_action(
            component=self._component_name,
            action='check_for_updates',
            result='failure',
            error=str(e),
        )

    # 4. Sleep (interruptible)
    if self._running:
        self._sleep_interruptible(self._check_interval)

self._logger.info('%s stopped', self._component_name)
```

---

### stop()

```python
def stop(self) -> None:
    """Stop the watcher's run loop.

    Sets _running to False, which causes the run loop to exit
    after the current cycle completes or the sleep is interrupted.
    This method is thread-safe and can be called from another thread.
    """
```

**Behavior:**
- `self._running = False`
- Log at INFO: `'Stopping {component_name}...'`

---

### is_running (property)

```python
@property
def is_running(self) -> bool:
    """Whether the watcher's run loop is currently active.

    Returns:
        True if the watcher is running, False otherwise.
    """
    return self._running
```

---

### _sleep_interruptible()

```python
def _sleep_interruptible(self, seconds: int) -> None:
    """Sleep for the given duration, checking _running periodically.

    Instead of sleeping for the full duration in one call, sleeps
    in small increments (1 second) and checks _running between each.
    This allows the watcher to respond to stop() within ~1 second
    instead of waiting for the full check_interval.

    Args:
        seconds: Total seconds to sleep.
    """
```

**Behavior:**
```python
for _ in range(seconds):
    if not self._running:
        break
    time.sleep(1)
```

---

### _create_system_alert()

```python
def _create_system_alert(
    self,
    title: str,
    description: str,
    priority: str = 'high',
) -> Path | None:
    """Create a system alert file in the Needs_Action folder.

    System alerts notify the human operator of critical issues
    that require intervention (auth failures, repeated errors, etc.).

    Args:
        title: Alert title for the filename and heading.
        description: Detailed description of the issue.
        priority: Alert priority level. Defaults to 'high'.

    Returns:
        Path to the created alert file, or None if creation failed.
    """
```

**Behavior:**
1. Generate timestamp: `datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')`
2. Generate filename: `f'ALERT_{self._component_name}_{timestamp}.md'`
3. Build frontmatter metadata:
   ```python
   metadata = {
       'type': 'system_alert',
       'created': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
       'status': 'needs_action',
       'priority': priority,
       'source': self._component_name,
       'subject': title,
   }
   ```
4. Build body:
   ```python
   body = (
       f'# System Alert: {title}\n'
       '\n'
       f'**Component:** {self._component_name}\n'
       f'**Time:** {metadata["created"]}\n'
       f'**Priority:** {priority}\n'
       '\n'
       '## Description\n'
       '\n'
       f'{description}\n'
       '\n'
       '## Suggested Actions\n'
       '\n'
       '- [ ] Investigate the issue\n'
       '- [ ] Check system logs for details\n'
       '- [ ] Resolve and move this file to Done\n'
   )
   ```
5. Generate full content with `generate_frontmatter(metadata, body)`
6. Write with `self._vault_manager.write_task_file(filename, content, 'Needs_Action')`
7. Log the alert creation
8. If writing fails, log error and return `None`
9. Return the file path

---

## Module Structure

```python
"""Abstract base class for event watchers.

This module defines BaseWatcher — the abstract base class that all
watchers in the AI Employee system inherit from. It provides a
common run loop with error handling, graceful shutdown, and system
alert creation.

Watchers are long-running components that detect external events
and create task files in the vault for the orchestrator to process.

Watcher Hierarchy:
    BaseWatcher (ABC)
    ├── GmailWatcher       — Polls Gmail for new emails
    └── FilesystemWatcher  — Watches drop folder for new files

Error Handling:
    - TransientError: Log and retry next cycle
    - AuthenticationError: Create system alert, continue
    - Other exceptions: Create system alert, continue

Usage:
    >>> class MyWatcher(BaseWatcher):
    ...     def check_for_updates(self) -> list[Any]:
    ...         return []
    ...     def create_action_file(self, item: Any) -> Path:
    ...         return Path('task.md')
    ...
    >>> watcher = MyWatcher(vault_manager, log_writer, check_interval=60)
    >>> watcher.run()  # Blocks until stop() called
"""

import logging
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_employee.exceptions import AuthenticationError, TransientError
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import VaultManager


class BaseWatcher(ABC):
    """Abstract base class for all event watchers."""
    ...
```

---

## Tests to Implement

Since `BaseWatcher` is abstract, tests require a **concrete test subclass**. Define this at the top of the test file:

```python
"""Tests for BaseWatcher abstract class."""

import time
import threading
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch, call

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
```

### Test Classes and Methods

```python
class TestBaseWatcherInstantiation:
    """Tests for BaseWatcher instantiation rules."""

    def test_cannot_instantiate_directly(
        self, sample_vault: Path,
    ) -> None:
        """Test that BaseWatcher cannot be instantiated directly."""

    def test_concrete_subclass_can_be_instantiated(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that a concrete subclass can be created."""

    def test_initial_state_not_running(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that watcher starts in not-running state."""

    def test_check_interval_stored(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that check_interval is stored correctly."""

    def test_component_name_stored(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that component_name is stored correctly."""


class TestBaseWatcherAbstractMethods:
    """Tests for abstract method enforcement."""

    def test_missing_check_for_updates_raises(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that subclass without check_for_updates can't be instantiated."""

    def test_missing_create_action_file_raises(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that subclass without create_action_file can't be instantiated."""


class TestBaseWatcherRunLoop:
    """Tests for the run() method loop behavior."""

    def test_run_calls_check_for_updates(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that run loop calls check_for_updates each cycle."""

    def test_run_calls_create_action_file_for_each_item(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that create_action_file is called for each item."""

    def test_run_handles_empty_items(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that empty items list is handled gracefully."""

    def test_run_logs_items_found(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that finding items is logged."""


class TestBaseWatcherErrorHandling:
    """Tests for error handling in the run loop."""

    def test_transient_error_continues_running(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that TransientError is caught and loop continues."""

    def test_auth_error_creates_system_alert(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that AuthenticationError triggers a system alert."""

    def test_unexpected_error_creates_system_alert(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that unexpected exceptions trigger a system alert."""

    def test_create_action_file_error_doesnt_crash(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that error in create_action_file doesn't crash the loop."""

    def test_transient_error_logged_as_retry(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that transient errors are logged with result='retry'."""


class TestBaseWatcherStop:
    """Tests for stop() and shutdown behavior."""

    def test_stop_sets_running_false(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that stop() sets _running to False."""

    def test_stop_causes_run_to_exit(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that calling stop() causes run() to exit within ~2 seconds."""

    def test_is_running_property(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that is_running reflects the _running state."""


class TestSleepInterruptible:
    """Tests for _sleep_interruptible method."""

    def test_sleeps_for_duration(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that sleep lasts approximately the requested duration."""

    def test_interrupted_by_stop(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that sleep is interrupted when stop() is called."""


class TestCreateSystemAlert:
    """Tests for _create_system_alert method."""

    def test_creates_file_in_needs_action(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that alert file is created in Needs_Action folder."""

    def test_alert_has_valid_frontmatter(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that alert file has parseable frontmatter."""

    def test_alert_frontmatter_type_is_system_alert(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that frontmatter type is 'system_alert'."""

    def test_alert_includes_description(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that alert body includes the description text."""

    def test_alert_filename_pattern(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that filename follows ALERT_{component}_{timestamp}.md pattern."""

    def test_alert_returns_path(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that method returns the path to the created file."""

    def test_alert_returns_none_on_write_failure(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test that None is returned if file creation fails."""
```

---

## Important Test Patterns

### Running the loop in tests

Since `run()` blocks, tests must use threading to stop the watcher:

```python
def test_stop_causes_run_to_exit(
    self, vault_manager: VaultManager, log_writer: LogWriter,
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
```

### Testing error handling

Set the error on the stub, run one cycle, then stop:

```python
def test_transient_error_continues_running(
    self, vault_manager: VaultManager, log_writer: LogWriter,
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
```

### Patching time.sleep for fast tests

For tests that don't need real timing, patch `time.sleep`:

```python
@patch('ai_employee.watchers.base_watcher.time.sleep')
def test_run_calls_check_for_updates(
    self, mock_sleep: MagicMock,
    vault_manager: VaultManager, log_writer: LogWriter,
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
```

---

## Completion Checklist

- [ ] `src/ai_employee/watchers/base_watcher.py` has module-level docstring
- [ ] `BaseWatcher` is an ABC with two abstract methods
- [ ] `check_for_updates()` is abstract, returns `list[Any]`
- [ ] `create_action_file()` is abstract, returns `Path`
- [ ] `__init__()` accepts vault_manager, log_writer, check_interval, component_name
- [ ] `run()` implements the full loop: check → process → log → sleep
- [ ] `run()` handles TransientError (log warning, continue)
- [ ] `run()` handles AuthenticationError (create alert, continue)
- [ ] `run()` handles unexpected Exception (create alert, continue)
- [ ] `run()` handles errors in create_action_file per-item (doesn't crash loop)
- [ ] `stop()` sets _running = False
- [ ] `is_running` property returns _running
- [ ] `_sleep_interruptible()` sleeps in 1-second increments checking _running
- [ ] `_create_system_alert()` writes valid alert file to Needs_Action
- [ ] Alert files have proper frontmatter (type=system_alert, status=needs_action)
- [ ] Alert filename follows `ALERT_{component}_{timestamp}.md` pattern
- [ ] `_create_system_alert()` returns None on write failure
- [ ] All methods have type hints and Google-style docstrings
- [ ] Uses `logging.getLogger(component_name)` for instance logger
- [ ] No print() statements
- [ ] No bare except: clauses
- [ ] Single quotes throughout
- [ ] `tests/unit/test_base_watcher.py` has module docstring
- [ ] StubWatcher concrete subclass defined for testing
- [ ] Tests use threading for run loop tests
- [ ] Tests use time.sleep patching for fast execution
- [ ] Tests cover: instantiation, abstract enforcement, run loop, error handling, stop, sleep, alerts
- [ ] All tests pass: `uv run pytest tests/unit/test_base_watcher.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/watchers/base_watcher.py tests/unit/test_base_watcher.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/watchers/base_watcher.py`
- [ ] Git commit: `feat(watchers): abstract BaseWatcher with error-handling run loop`