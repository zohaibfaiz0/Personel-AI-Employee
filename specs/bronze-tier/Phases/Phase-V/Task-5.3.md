# Current Task: 5.3 — Shutdown State Preservation

## Objective
Build a ShutdownHandler class that captures the complete system state on shutdown. When the system receives a stop signal (SIGINT/SIGTERM or manual stop()), the handler generates a SHUTDOWN_STATE.md file recording the reason, queue counts, component statuses, and any in-flight operations. It also updates SYSTEM_HEALTH.md to mark all components as stopped. This enables clean restarts and post-mortem debugging.

The ShutdownHandler is a standalone class — it does NOT register signal handlers itself. Signal handler registration happens in __main__.py (Task 6.1). The handler only provides the `handle_shutdown()` method that can be called from any context.

## Files to Create

### 1. Implementation File
**Path:** `src/ai_employee/orchestrator/shutdown.py`
**Action:** Create new file

### 2. Test File
**Path:** `tests/unit/test_shutdown.py`
**Action:** Create new file

---

## Dependencies

```python
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import FOLDER_NAMES, VaultManager
```

---

## Architecture Overview

```
ShutdownHandler
├── __init__()                    — Accepts VaultManager, LogWriter
├── handle_shutdown()             — Full shutdown pipeline
├── _generate_shutdown_state()    — Build SHUTDOWN_STATE.md content
├── _get_folder_counts()          — Count files in each vault folder
├── _get_component_statuses()     — Read SYSTEM_HEALTH.md for component info
├── _update_system_health_stopped() — Mark all components as ⚪ Not Started
├── _log_shutdown()               — Write shutdown event to audit log

Shutdown Flow:
    1. handle_shutdown(reason) called
    2. _get_folder_counts() → dict of folder → count
    3. _get_component_statuses() → list of component info dicts
    4. _generate_shutdown_state() → SHUTDOWN_STATE.md content string
    5. Write SHUTDOWN_STATE.md to vault root
    6. _update_system_health_stopped() → rewrite SYSTEM_HEALTH.md
    7. _log_shutdown() → write audit log entry
    8. Return True on success

SHUTDOWN_STATE.md Location: vault root (next to Dashboard.md)
SYSTEM_HEALTH.md Location: vault root (overwritten)
```

---

## ShutdownHandler Class

```python
class ShutdownHandler:
    """Handles graceful shutdown with state preservation.

    When the system shuts down (via signal, manual stop, or error),
    this handler captures the current state and writes it to
    SHUTDOWN_STATE.md for post-mortem analysis and clean restart.

    The handler:
    1. Counts files in every vault folder
    2. Reads current component statuses from SYSTEM_HEALTH.md
    3. Generates SHUTDOWN_STATE.md with full state snapshot
    4. Updates SYSTEM_HEALTH.md to mark all components as stopped
    5. Logs the shutdown event to the audit log

    This class does NOT register signal handlers — that is done
    by the entry point (__main__.py). This class only provides
    the handle_shutdown() method.

    Attributes:
        _vault_manager: VaultManager for file operations.
        _log_writer: LogWriter for audit logging.

    Example:
        >>> handler = ShutdownHandler(vault_manager, log_writer)
        >>> handler.handle_shutdown(reason='SIGINT received')
        True
    """
```

### Constructor

```python
def __init__(
    self,
    vault_manager: VaultManager,
    log_writer: LogWriter,
) -> None:
    """Initialize the ShutdownHandler.

    Args:
        vault_manager: VaultManager instance for file operations.
        log_writer: LogWriter instance for audit logging.
    """
```

**Behavior:**
- Store both as private attributes
- Create logger: `self._logger = logging.getLogger('shutdown')`

---

### handle_shutdown()

```python
def handle_shutdown(
    self,
    reason: str = 'Unknown',
    components: list[dict[str, str]] | None = None,
) -> bool:
    """Execute the full shutdown state preservation pipeline.

    Captures current vault state, writes SHUTDOWN_STATE.md,
    updates SYSTEM_HEALTH.md, and logs the event.

    Args:
        reason: Human-readable shutdown reason
            (e.g., 'SIGINT received', 'Manual stop', 'Fatal error').
        components: Optional list of component status dicts with
            keys: name, was_running, pid. If None, reads from
            SYSTEM_HEALTH.md.

    Returns:
        True if shutdown state was saved successfully,
        False if any error occurred (still attempts all steps).
    """
```

**Behavior:**
```python
self._logger.info('Shutdown initiated: %s', reason)
success = True
now = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')

# 1. Get folder counts
try:
    folder_counts = self._get_folder_counts()
except Exception as e:
    self._logger.error('Failed to get folder counts: %s', e)
    folder_counts = {}
    success = False

# 2. Get component statuses
if components is None:
    try:
        components = self._get_component_statuses()
    except Exception as e:
        self._logger.error('Failed to get component statuses: %s', e)
        components = []
        success = False

# 3. Generate and write SHUTDOWN_STATE.md
try:
    content = self._generate_shutdown_state(
        reason=reason,
        timestamp=now,
        folder_counts=folder_counts,
        components=components,
    )
    shutdown_path = self._vault_manager.vault_path / 'SHUTDOWN_STATE.md'
    shutdown_path.write_text(content, encoding='utf-8')
    self._logger.info('SHUTDOWN_STATE.md written')
except Exception as e:
    self._logger.error('Failed to write SHUTDOWN_STATE.md: %s', e)
    success = False

# 4. Update SYSTEM_HEALTH.md
try:
    self._update_system_health_stopped(now)
    self._logger.info('SYSTEM_HEALTH.md updated (all stopped)')
except Exception as e:
    self._logger.error('Failed to update SYSTEM_HEALTH.md: %s', e)
    success = False

# 5. Log shutdown event
try:
    self._log_shutdown(reason, now, folder_counts)
except Exception as e:
    self._logger.error('Failed to log shutdown event: %s', e)
    success = False

self._logger.info('Shutdown complete (success=%s)', success)
return success
```

---

### _generate_shutdown_state()

```python
def _generate_shutdown_state(
    self,
    reason: str,
    timestamp: str,
    folder_counts: dict[str, int],
    components: list[dict[str, str]],
) -> str:
    """Build the SHUTDOWN_STATE.md content string.

    Args:
        reason: Shutdown reason string.
        timestamp: ISO 8601 shutdown timestamp.
        folder_counts: Dict mapping folder names to file counts.
        components: List of component status dicts.

    Returns:
        Complete Markdown content for SHUTDOWN_STATE.md.
    """
```

**Behavior:**
```python
lines = [
    '# Shutdown State\n',
    f'> Shutdown at: {timestamp}',
    f'> Reason: {reason}\n',
    '## Queue Status\n',
    '| Folder | Items |',
    '|--------|-------|',
]

for folder, count in folder_counts.items():
    lines.append(f'| {folder} | {count} |')

lines.append('')
lines.append('## Components\n')
lines.append('| Component | Was Running | PID |')
lines.append('|-----------|-------------|-----|')

for comp in components:
    lines.append(
        f'| {comp.get("name", "Unknown")} '
        f'| {comp.get("was_running", "Unknown")} '
        f'| {comp.get("pid", "-")} |'
    )

lines.append('')
lines.append('## Notes\n')
lines.append(
    'This file is generated automatically on shutdown. '
    'It can be used to verify state before restart.\n'
)

return '\n'.join(lines) + '\n'
```

---

### _get_folder_counts()

```python
def _get_folder_counts(self) -> dict[str, int]:
    """Count files in each vault folder.

    Returns:
        Dict mapping folder names to file counts.
        Excludes Logs and Config folders.
    """
```

**Behavior:**
```python
counts: dict[str, int] = {}
state_folders = [
    f for f in FOLDER_NAMES
    if f not in ('Logs', 'Config')
]
for folder in state_folders:
    try:
        counts[folder] = self._vault_manager.count_files(folder)
    except Exception as e:
        self._logger.warning(
            'Failed to count files in %s: %s', folder, e,
        )
        counts[folder] = 0
return counts
```

---

### _get_component_statuses()

```python
def _get_component_statuses(self) -> list[dict[str, str]]:
    """Read component statuses from SYSTEM_HEALTH.md.

    Parses the existing SYSTEM_HEALTH.md table to extract
    component names, statuses, and PIDs.

    Returns:
        List of dicts with keys: name, was_running, pid.
    """
```

**Behavior:**
```python
health_path = self._vault_manager.vault_path / 'SYSTEM_HEALTH.md'
components: list[dict[str, str]] = []

if not health_path.exists():
    return components

try:
    content = health_path.read_text(encoding='utf-8')
    in_table = False
    for line in content.split('\n'):
        if '|' in line and 'Component' in line:
            in_table = True
            continue
        if in_table and '|---' in line:
            continue
        if in_table and '|' in line:
            parts = [p.strip() for p in line.split('|')]
            parts = [p for p in parts if p]
            if len(parts) >= 3:
                status = parts[1] if len(parts) > 1 else 'Unknown'
                was_running = 'Yes' if '🟢' in status or '🟡' in status else 'No'
                components.append({
                    'name': parts[0],
                    'was_running': was_running,
                    'pid': parts[2] if len(parts) > 2 else '-',
                })
        elif in_table and '|' not in line:
            break
except Exception as e:
    self._logger.warning(
        'Failed to parse SYSTEM_HEALTH.md: %s', e,
    )

return components
```

---

### _update_system_health_stopped()

```python
def _update_system_health_stopped(self, timestamp: str) -> None:
    """Update SYSTEM_HEALTH.md to mark all components as stopped.

    Rewrites the file with all components showing ⚪ Not Started
    status, PID as -, and the shutdown timestamp.

    Args:
        timestamp: ISO 8601 timestamp of the shutdown.
    """
```

**Behavior:**
```python
# Read existing components or use defaults
components = self._get_component_statuses()
if not components:
    components = [
        {'name': 'Gmail Watcher', 'was_running': 'No', 'pid': '-'},
        {'name': 'File Watcher', 'was_running': 'No', 'pid': '-'},
        {'name': 'Orchestrator', 'was_running': 'No', 'pid': '-'},
    ]

lines = [
    '# System Health\n',
    f'> Last checked: {timestamp}\n',
    '| Component | Status | PID | Last Seen | Restarts |',
    '|-----------|--------|-----|-----------|----------|',
]

for comp in components:
    lines.append(
        f'| {comp["name"]} | ⚪ Not Started '
        f'| - | {timestamp} | 0 |'
    )

lines.append('')
lines.append('## Recent Events')
lines.append(f'- [{timestamp}] System shutdown')
lines.append('')

content = '\n'.join(lines) + '\n'

health_path = self._vault_manager.vault_path / 'SYSTEM_HEALTH.md'
health_path.write_text(content, encoding='utf-8')
```

---

### _log_shutdown()

```python
def _log_shutdown(
    self,
    reason: str,
    timestamp: str,
    folder_counts: dict[str, int],
) -> None:
    """Write shutdown event to the audit log.

    Args:
        reason: Shutdown reason string.
        timestamp: ISO 8601 shutdown timestamp.
        folder_counts: Dict of folder names to file counts.
    """
```

**Behavior:**
```python
self._log_writer.log_action(
    component='shutdown',
    action='system_shutdown',
    result='success',
    input_data={'reason': reason, 'timestamp': timestamp},
    output_data={'folder_counts': folder_counts},
)
```

---

## Module Structure

```python
"""Shutdown state preservation for the AI Employee system.

This module provides the ShutdownHandler class that captures
system state on shutdown, enabling clean restarts and
post-mortem debugging.

On shutdown, the handler:
1. Counts files in every vault folder
2. Reads current component statuses
3. Writes SHUTDOWN_STATE.md with full state snapshot
4. Updates SYSTEM_HEALTH.md to show all components stopped
5. Logs the shutdown event

SHUTDOWN_STATE.md Format:
    # Shutdown State
    > Shutdown at: <timestamp>
    > Reason: <reason>
    
    ## Queue Status
    | Folder | Items |
    
    ## Components
    | Component | Was Running | PID |

Signal Registration:
    This class does NOT register signal handlers. Signal
    registration is handled by __main__.py (Task 6.1).
    This class only provides handle_shutdown().

Usage:
    >>> from ai_employee.orchestrator.shutdown import ShutdownHandler
    >>>
    >>> handler = ShutdownHandler(vault_manager, log_writer)
    >>> handler.handle_shutdown(reason='SIGINT received')
    True
"""
```

---

## Tests to Implement

### tests/unit/test_shutdown.py

```python
"""Tests for ShutdownHandler module."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from ai_employee.orchestrator.shutdown import ShutdownHandler
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import FOLDER_NAMES, VaultManager
```

### Test Helpers

```python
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
        {'type': 'email', 'created': '2026-01-07T10:00:00Z',
         'status': 'pending', 'priority': 'medium', 'source': 'test'},
        '# Test\n',
    )
    return vault_manager.write_task_file(filename, content, folder)
```

### Test Fixtures

```python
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
```

### Test Classes and Methods

```python
class TestShutdownHandlerInit:
    """Tests for ShutdownHandler initialization."""

    def test_stores_vault_manager(
        self, shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that vault_manager is stored."""

    def test_stores_log_writer(
        self, shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that log_writer is stored."""


class TestHandleShutdown:
    """Tests for handle_shutdown method — full pipeline."""

    def test_returns_true_on_success(
        self, shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that handle_shutdown returns True on success."""

    def test_creates_shutdown_state_file(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that SHUTDOWN_STATE.md is created in vault root."""

    def test_updates_system_health(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that SYSTEM_HEALTH.md is updated."""

    def test_logs_shutdown_event(
        self, shutdown_handler: ShutdownHandler,
        log_writer: LogWriter,
    ) -> None:
        """Test that shutdown event is logged."""

    def test_includes_reason_in_state(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that shutdown reason appears in SHUTDOWN_STATE.md."""

    def test_custom_reason(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test with custom reason string."""

    def test_with_provided_components(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test with explicitly provided component list."""

    def test_continues_on_partial_failure(
        self, shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that all steps are attempted even if one fails."""


class TestGenerateShutdownState:
    """Tests for _generate_shutdown_state method."""

    def test_includes_header(
        self, shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that content starts with # Shutdown State."""

    def test_includes_timestamp(
        self, shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that shutdown timestamp is present."""

    def test_includes_reason(
        self, shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that reason is present."""

    def test_includes_queue_status_table(
        self, shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that Queue Status table is present."""

    def test_includes_folder_counts(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that folder counts are accurate."""

    def test_includes_components_table(
        self, shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that Components table is present."""

    def test_includes_notes_section(
        self, shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that Notes section is present."""


class TestGetFolderCounts:
    """Tests for _get_folder_counts method."""

    def test_returns_counts_for_state_folders(
        self, shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that counts returned for state folders."""

    def test_excludes_logs_and_config(
        self, shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that Logs and Config folders are excluded."""

    def test_accurate_counts(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that file counts match actual files."""

    def test_empty_vault_returns_zeros(
        self, shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that empty vault returns all zeros."""

    def test_handles_missing_folder(
        self, shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that missing folder returns 0 (not error)."""


class TestGetComponentStatuses:
    """Tests for _get_component_statuses method."""

    def test_parses_system_health(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that SYSTEM_HEALTH.md is parsed correctly."""

    def test_returns_empty_when_missing(
        self, shutdown_handler: ShutdownHandler,
    ) -> None:
        """Test that empty list returned when file missing."""

    def test_detects_running_components(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that running components have was_running=Yes."""

    def test_detects_stopped_components(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that stopped components have was_running=No."""

    def test_extracts_pid(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that PID is extracted from table."""


class TestUpdateSystemHealthStopped:
    """Tests for _update_system_health_stopped method."""

    def test_writes_file(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that SYSTEM_HEALTH.md is written."""

    def test_all_components_not_started(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that all components show Not Started."""

    def test_all_pids_cleared(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that all PIDs are set to -."""

    def test_includes_shutdown_event(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that Recent Events shows system shutdown."""

    def test_preserves_component_names(
        self, shutdown_handler: ShutdownHandler,
        vault_manager: VaultManager,
    ) -> None:
        """Test that component names are preserved from original."""


class TestLogShutdown:
    """Tests for _log_shutdown method."""

    def test_logs_to_audit_log(
        self, shutdown_handler: ShutdownHandler,
        log_writer: LogWriter,
    ) -> None:
        """Test that shutdown is logged via log_writer."""

    def test_log_includes_reason(
        self, shutdown_handler: ShutdownHandler,
        log_writer: LogWriter,
    ) -> None:
        """Test that log entry includes shutdown reason."""

    def test_log_includes_folder_counts(
        self, shutdown_handler: ShutdownHandler,
        log_writer: LogWriter,
    ) -> None:
        """Test that log entry includes folder counts."""
```

---

## Completion Checklist

- [ ] `src/ai_employee/orchestrator/shutdown.py` has module-level docstring
- [ ] `ShutdownHandler.__init__()` accepts vault_manager and log_writer
- [ ] `handle_shutdown()` executes full pipeline: counts → components → write → update → log
- [ ] `handle_shutdown()` returns True on success, False on partial failure
- [ ] `handle_shutdown()` continues all steps even if one fails
- [ ] `handle_shutdown()` accepts optional reason string
- [ ] `handle_shutdown()` accepts optional components list
- [ ] `_generate_shutdown_state()` produces valid Markdown with all sections
- [ ] SHUTDOWN_STATE.md has: header, timestamp, reason, Queue Status table, Components table, Notes
- [ ] `_get_folder_counts()` counts all state folders (excludes Logs, Config)
- [ ] `_get_folder_counts()` handles missing folders gracefully
- [ ] `_get_component_statuses()` parses SYSTEM_HEALTH.md table
- [ ] `_get_component_statuses()` returns empty list when file missing
- [ ] `_get_component_statuses()` detects Running vs Stopped (was_running flag)
- [ ] `_update_system_health_stopped()` rewrites SYSTEM_HEALTH.md with all ⚪ Not Started
- [ ] `_update_system_health_stopped()` clears all PIDs to -
- [ ] `_update_system_health_stopped()` adds "System shutdown" to Recent Events
- [ ] `_log_shutdown()` writes audit log entry with reason and folder counts
- [ ] All methods have type hints and Google-style docstrings
- [ ] Uses `logging.getLogger('shutdown')`
- [ ] No print() statements
- [ ] No bare except: (uses `except Exception as e:`)
- [ ] Single quotes throughout
- [ ] Tests: 8 classes with 30+ test methods, all with docstrings and -> None
- [ ] Tests use conftest fixtures: vault_manager, log_writer
- [ ] All tests pass: `python -m pytest tests/unit/test_shutdown.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/orchestrator/shutdown.py tests/unit/test_shutdown.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/orchestrator/shutdown.py`
- [ ] Git commit: `feat(shutdown): graceful shutdown with state preservation`