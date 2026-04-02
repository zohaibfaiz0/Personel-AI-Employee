# Current Task: 5.1 — Watchdog Process Monitor

## Objective
Build the watchdog process that monitors system components, detects crashed processes via PID checking, restarts them (up to a configurable maximum within a time window), maintains SYSTEM_HEALTH.md with live component status, and creates critical system alerts in /Needs_Action when a component exceeds max restarts. This is the reliability backbone of the system.

## Files to Create

### 1. Implementation File
**Path:** `src/ai_employee/orchestrator/watchdog.py`
**Action:** Create new file

### 2. Test File
**Path:** `tests/unit/test_watchdog.py`
**Action:** Create new file

---

## Dependencies

```python
import logging
import os
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_employee.exceptions import AIEmployeeError, VaultError
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import VaultManager
```

---

## Architecture Overview

```
ProcessInfo (dataclass)
├── name              — Human-readable component name
├── pid               — Current PID (None if not running)
├── status            — Current status string
├── last_seen         — Last successful health check timestamp
├── restart_count     — Number of restarts in current window
├── restart_timestamps — List of restart datetimes for windowing
├── last_error        — Last error message (if any)
├── start_command     — Command list to restart the process
└── pid_file          — Path to PID file for this process

Watchdog
├── __init__()                — Accepts VaultManager, LogWriter, config
├── register_process()        — Add a process to monitoring
├── run()                     — Main monitoring loop
├── stop()                    — Graceful shutdown
├── check_all()               — Check all registered processes, return statuses
├── _check_process()          — Check single process health
├── _is_process_running()     — Cross-platform PID liveness check
├── _restart_process()        — Restart a crashed process
├── _prune_restart_history()  — Remove old restarts outside window
├── _create_system_alert()    — Write critical alert to /Needs_Action
├── _update_system_health()   — Write/update SYSTEM_HEALTH.md
└── get_process_statuses()    — Return current status of all processes

Status Values:
    🟢 Running     — PID alive, responding
    🟡 Degraded    — Running but restarted recently
    🔴 Stopped     — PID not found, not running
    ⚪ Not Started  — Never been started
    🔴 Failed      — Exceeded max restarts
```

---

## ProcessInfo Dataclass

```python
@dataclass
class ProcessInfo:
    """Information about a monitored process.

    Tracks the state, PID, restart history, and start command
    for a single system component managed by the Watchdog.

    Attributes:
        name: Human-readable name (e.g., 'Gmail Watcher').
        pid: Current process ID, or None if not running.
        status: Current status string (e.g., '🟢 Running').
        last_seen: ISO timestamp of last successful health check.
        restart_count: Number of restarts in the current window.
        restart_timestamps: Datetime list for restart windowing.
        last_error: Most recent error message, or None.
        start_command: Command list to start/restart the process.
        pid_file: Path to the PID file for this component.

    Example:
        >>> info = ProcessInfo(
        ...     name='Gmail Watcher',
        ...     start_command=['python', '-m', 'ai_employee.watchers.gmail_watcher'],
        ...     pid_file=Path('vault/.internal/gmail_watcher.pid'),
        ... )
    """

    name: str
    start_command: list[str]
    pid_file: Path
    pid: int | None = None
    status: str = '⚪ Not Started'
    last_seen: str = 'never'
    restart_count: int = 0
    restart_timestamps: list[datetime] = field(default_factory=list)
    last_error: str | None = None
```

---

## Watchdog Class

```python
class Watchdog:
    """Monitors system components and restarts crashed processes.

    The watchdog runs a continuous loop checking registered processes
    via PID. When a process is found dead:
    1. Attempts to restart it via subprocess
    2. Tracks restart count within a configurable time window
    3. If max restarts exceeded, creates a critical system alert
       in /Needs_Action and marks the component as Failed

    SYSTEM_HEALTH.md is updated after every check cycle with
    current component statuses.

    Attributes:
        _vault_manager: VaultManager for file operations.
        _log_writer: LogWriter for audit logging.
        _processes: Dict mapping process name to ProcessInfo.
        _check_interval: Seconds between health checks.
        _max_restarts: Max restart attempts within the window.
        _restart_window: Seconds for the restart counting window.
        _running: Whether the watchdog loop is active.

    Example:
        >>> watchdog = Watchdog(vault_manager, log_writer)
        >>> watchdog.register_process(
        ...     name='Gmail Watcher',
        ...     start_command=['python', '-m', 'ai_employee.watchers.gmail'],
        ...     pid_file=Path('.internal/gmail.pid'),
        ... )
        >>> watchdog.run()  # Blocks until stop() called
    """
```

### Constructor

```python
def __init__(
    self,
    vault_manager: VaultManager,
    log_writer: LogWriter,
    check_interval: int = 60,
    max_restarts: int = 3,
    restart_window: int = 600,
) -> None:
    """Initialize the Watchdog.

    Args:
        vault_manager: VaultManager instance for file operations.
        log_writer: LogWriter instance for audit logging.
        check_interval: Seconds between health check cycles.
            Defaults to 60.
        max_restarts: Maximum restart attempts within
            restart_window before giving up. Defaults to 3.
        restart_window: Seconds for the restart counting window.
            Defaults to 600 (10 minutes).
    """
```

**Behavior:**
- Store all parameters as private attributes
- `self._processes: dict[str, ProcessInfo] = {}`
- `self._running = False`
- Create logger: `self._logger = logging.getLogger('watchdog')`

---

### register_process()

```python
def register_process(
    self,
    name: str,
    start_command: list[str],
    pid_file: Path,
    pid: int | None = None,
) -> None:
    """Register a process for monitoring.

    If a PID is provided, the process is assumed to already
    be running. If not, status is set to 'Not Started'.

    Args:
        name: Human-readable process name.
        start_command: Command list to start/restart the process.
        pid_file: Path to the PID file (relative to vault).
        pid: Current PID if already running. Defaults to None.
    """
```

**Behavior:**
```python
# Resolve pid_file relative to vault if not absolute
if not pid_file.is_absolute():
    pid_file = self._vault_manager.vault_path / pid_file

info = ProcessInfo(
    name=name,
    start_command=start_command,
    pid_file=pid_file,
    pid=pid,
)

if pid is not None and self._is_process_running(pid):
    info.status = '🟢 Running'
    info.last_seen = datetime.now(timezone.utc).strftime(
        '%Y-%m-%dT%H:%M:%SZ',
    )

self._processes[name] = info
self._logger.info('Registered process: %s (PID: %s)', name, pid)
```

---

### run()

```python
def run(self) -> None:
    """Run the watchdog monitoring loop.

    Continuously checks all registered processes at
    check_interval. Updates SYSTEM_HEALTH.md after each
    check cycle. Exits when stop() is called.
    """
```

**Behavior:**
```python
self._running = True
self._logger.info(
    'Watchdog started (interval=%ds, max_restarts=%d, window=%ds)',
    self._check_interval,
    self._max_restarts,
    self._restart_window,
)

try:
    while self._running:
        self.check_all()
        self._update_system_health()

        # Interruptible sleep
        for _ in range(self._check_interval):
            if not self._running:
                break
            time.sleep(1)
finally:
    self._logger.info('Watchdog stopped')
```

---

### stop()

```python
def stop(self) -> None:
    """Stop the watchdog monitoring loop.

    Sets _running to False. The run() loop will exit
    after the current sleep interval completes.
    """
```

**Behavior:**
```python
self._logger.info('Watchdog stop requested')
self._running = False
```

---

### check_all()

```python
def check_all(self) -> dict[str, str]:
    """Check all registered processes and return their statuses.

    For each registered process:
    - Checks if the PID is still alive
    - If dead and under max restarts: attempts restart
    - If dead and over max restarts: creates system alert
    - Updates ProcessInfo with current status

    Returns:
        Dict mapping process names to status strings.
    """
```

**Behavior:**
```python
statuses: dict[str, str] = {}

for name, info in self._processes.items():
    try:
        self._check_process(info)
    except Exception as e:
        self._logger.error(
            'Error checking process %s: %s', name, e,
        )
        info.status = '🔴 Stopped'
        info.last_error = str(e)

    statuses[name] = info.status

return statuses
```

---

### _check_process()

```python
def _check_process(self, info: ProcessInfo) -> None:
    """Check a single process and take action if needed.

    If process is running: update last_seen, set status.
    If process is dead: attempt restart or create alert.

    Args:
        info: ProcessInfo for the process to check.
    """
```

**Behavior:**
```python
if info.pid is None:
    # Never started or no PID — skip
    return

if self._is_process_running(info.pid):
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    info.last_seen = now
    if info.restart_count > 0:
        info.status = '🟡 Degraded'
    else:
        info.status = '🟢 Running'
    return

# Process is dead
self._logger.warning('Process %s (PID %d) is not running', info.name, info.pid)
info.status = '🔴 Stopped'

# Prune old restart timestamps
self._prune_restart_history(info)

# Check if we can restart
if info.restart_count >= self._max_restarts:
    self._logger.error(
        'Process %s exceeded max restarts (%d) within window',
        info.name, self._max_restarts,
    )
    info.status = '🔴 Failed'
    self._create_system_alert(info)
    self._log_writer.log_action(
        component='watchdog',
        action='max_restarts_exceeded',
        result='failure',
        input_data={
            'process': info.name,
            'restart_count': info.restart_count,
        },
        error=f'Exceeded max restarts ({self._max_restarts})',
    )
    return

# Attempt restart
success = self._restart_process(info)
if success:
    self._log_writer.log_action(
        component='watchdog',
        action='restart_process',
        result='success',
        input_data={
            'process': info.name,
            'restart_count': info.restart_count,
        },
    )
else:
    self._log_writer.log_action(
        component='watchdog',
        action='restart_process',
        result='failure',
        input_data={'process': info.name},
        error=info.last_error or 'Restart failed',
    )
```

---

### _is_process_running()

```python
@staticmethod
def _is_process_running(pid: int) -> bool:
    """Check if a process with the given PID is alive.

    Uses os.kill(pid, 0) which checks existence without
    sending a signal.

    Args:
        pid: Process ID to check.

    Returns:
        True if the process is alive, False otherwise.
    """
```

**Behavior:**
```python
try:
    os.kill(pid, 0)
    return True
except ProcessLookupError:
    return False
except PermissionError:
    # Process exists but we can't signal it
    return True
except OSError:
    return False
```

---

### _restart_process()

```python
def _restart_process(self, info: ProcessInfo) -> bool:
    """Attempt to restart a crashed process.

    Starts the process using its start_command via subprocess.Popen.
    Updates the ProcessInfo with the new PID and restart count.
    Writes the new PID to the pid_file.

    Args:
        info: ProcessInfo for the process to restart.

    Returns:
        True if restart succeeded, False otherwise.
    """
```

**Behavior:**
```python
self._logger.info(
    'Restarting process: %s (attempt %d/%d)',
    info.name, info.restart_count + 1, self._max_restarts,
)

try:
    process = subprocess.Popen(
        info.start_command,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    info.pid = process.pid
    info.status = '🟡 Degraded'
    info.restart_count += 1
    info.restart_timestamps.append(datetime.now(timezone.utc))
    info.last_seen = datetime.now(timezone.utc).strftime(
        '%Y-%m-%dT%H:%M:%SZ',
    )
    info.last_error = None

    # Write PID file
    info.pid_file.parent.mkdir(parents=True, exist_ok=True)
    info.pid_file.write_text(str(info.pid), encoding='utf-8')

    self._logger.info(
        'Process %s restarted with PID %d', info.name, info.pid,
    )
    return True

except (OSError, subprocess.SubprocessError) as e:
    self._logger.error(
        'Failed to restart %s: %s', info.name, e,
    )
    info.last_error = str(e)
    info.status = '🔴 Stopped'
    return False
```

---

### _prune_restart_history()

```python
def _prune_restart_history(self, info: ProcessInfo) -> None:
    """Remove restart timestamps outside the restart window.

    Updates restart_count to reflect only restarts within
    the current window.

    Args:
        info: ProcessInfo to prune.
    """
```

**Behavior:**
```python
now = datetime.now(timezone.utc)
cutoff = now.timestamp() - self._restart_window
info.restart_timestamps = [
    ts for ts in info.restart_timestamps
    if ts.timestamp() > cutoff
]
info.restart_count = len(info.restart_timestamps)
```

---

### _create_system_alert()

```python
def _create_system_alert(self, info: ProcessInfo) -> None:
    """Create a critical system alert in /Needs_Action.

    Written when a process exceeds max restarts. The alert
    file has frontmatter describing the failure and suggests
    remediation steps.

    Args:
        info: ProcessInfo for the failed process.
    """
```

**Behavior:**
```python
now = datetime.now(timezone.utc)
timestamp_str = now.strftime('%Y-%m-%dT%H:%M:%SZ')
date_slug = now.strftime('%Y%m%dT%H%M%SZ')
filename = f'SYSTEM_ALERT_{info.name.replace(" ", "_")}_{date_slug}.md'

metadata: dict[str, Any] = {
    'type': 'system_alert',
    'created': timestamp_str,
    'status': 'needs_action',
    'priority': 'critical',
    'source': 'watchdog',
    'subject': f'Process Failed: {info.name}',
    'component': info.name,
    'restart_count': info.restart_count,
}

body = (
    f'# System Alert: {info.name} Failed\n'
    '\n'
    f'**Component:** {info.name}\n'
    f'**Last PID:** {info.pid}\n'
    f'**Restarts Attempted:** {info.restart_count}\n'
    f'**Last Error:** {info.last_error or "Unknown"}\n'
    f'**Time:** {timestamp_str}\n'
    '\n'
    '## Details\n'
    '\n'
    f'The {info.name} process has exceeded the maximum number of '
    f'restart attempts ({self._max_restarts}) within the restart '
    f'window ({self._restart_window}s). Manual intervention is required.\n'
    '\n'
    '## Suggested Actions\n'
    '\n'
    '- [ ] Check system logs for root cause\n'
    '- [ ] Verify configuration and credentials\n'
    '- [ ] Restart the component manually\n'
    '- [ ] Monitor for recurrence\n'
)

content = generate_frontmatter(metadata, body)

try:
    self._vault_manager.write_task_file(filename, content, 'Needs_Action')
    self._logger.info(
        'Created system alert for %s: %s', info.name, filename,
    )
except VaultError as e:
    self._logger.error(
        'Failed to create system alert for %s: %s', info.name, e,
    )
```

---

### _update_system_health()

```python
def _update_system_health(self) -> None:
    """Write/update SYSTEM_HEALTH.md with current component statuses.

    Generates the full SYSTEM_HEALTH.md content and writes it
    to the vault root. This file is read by the DashboardGenerator.
    """
```

**Behavior:**
```python
now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

lines = [
    '# System Health\n',
    f'> Last checked: {now}\n',
    '| Component | Status | PID | Last Seen | Restarts |',
    '|-----------|--------|-----|-----------|----------|',
]

for info in self._processes.values():
    pid_str = str(info.pid) if info.pid is not None else '-'
    lines.append(
        f'| {info.name} | {info.status} '
        f'| {pid_str} | {info.last_seen} '
        f'| {info.restart_count} |'
    )

# Recent events section
lines.append('')
lines.append('## Recent Events')

all_running = all(
    '🟢' in info.status or '⚪' in info.status
    for info in self._processes.values()
)
if all_running:
    lines.append(f'- [{now}] All components healthy')
else:
    for info in self._processes.values():
        if '🔴' in info.status or '🟡' in info.status:
            lines.append(
                f'- [{now}] {info.name}: {info.status}'
            )
            if info.last_error:
                lines.append(
                    f'  - Error: {info.last_error}'
                )

content = '\n'.join(lines) + '\n'

health_path = self._vault_manager.vault_path / 'SYSTEM_HEALTH.md'
health_path.write_text(content, encoding='utf-8')
self._logger.debug('SYSTEM_HEALTH.md updated')
```

---

### get_process_statuses()

```python
def get_process_statuses(self) -> dict[str, ProcessInfo]:
    """Return current status of all registered processes.

    Returns:
        Dict mapping process names to ProcessInfo instances.
    """
```

**Behavior:**
```python
return dict(self._processes)
```

---

## Module Structure

```python
"""Watchdog process monitor for the AI Employee system.

This module provides the Watchdog class that monitors system
components, detects crashed processes via PID checking, and
manages automatic restarts with configurable limits.

Features:
    - PID-based process health checking (cross-platform)
    - Automatic restart with configurable max attempts
    - Restart windowing (max N restarts within M seconds)
    - SYSTEM_HEALTH.md generation for dashboard consumption
    - Critical system alerts when components fail permanently

SYSTEM_HEALTH.md Format:
    Written to vault root after every check cycle.
    Parsed by DashboardGenerator for the System Status section.

    | Component | Status | PID | Last Seen | Restarts |
    |-----------|--------|-----|-----------|----------|
    | Gmail Watcher | 🟢 Running | 12345 | <timestamp> | 0 |

Status Values:
    🟢 Running    — PID alive, no recent restarts
    🟡 Degraded   — PID alive but restarted recently
    🔴 Stopped    — PID not found
    🔴 Failed     — Exceeded max restarts
    ⚪ Not Started — Never been started

Usage:
    >>> from ai_employee.orchestrator.watchdog import Watchdog
    >>>
    >>> watchdog = Watchdog(vault_manager, log_writer)
    >>> watchdog.register_process(
    ...     name='Gmail Watcher',
    ...     start_command=['python', '-m', 'ai_employee.watchers.gmail'],
    ...     pid_file=Path('.internal/gmail.pid'),
    ...     pid=12345,
    ... )
    >>> watchdog.run()  # Blocks until stop()
"""
```

---

## Tests to Implement

### tests/unit/test_watchdog.py

```python
"""Tests for Watchdog process monitor module."""

import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.orchestrator.watchdog import ProcessInfo, Watchdog
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import parse_frontmatter
from ai_employee.utils.vault import VaultManager
```

### Test Fixtures

```python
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
    watchdog.register_process(
        name='Test Process',
        start_command=['python', '-c', 'import time; time.sleep(60)'],
        pid_file=Path('.internal/test_process.pid'),
        pid=os.getpid(),
    )
    return watchdog
```

### Test Classes and Methods

```python
class TestProcessInfo:
    """Tests for ProcessInfo dataclass."""

    def test_creation_with_required_fields(self) -> None:
        """Test creating ProcessInfo with required fields only."""

    def test_default_status_not_started(self) -> None:
        """Test that default status is '⚪ Not Started'."""

    def test_default_last_seen_never(self) -> None:
        """Test that default last_seen is 'never'."""

    def test_default_restart_count_zero(self) -> None:
        """Test that default restart_count is 0."""

    def test_default_pid_none(self) -> None:
        """Test that default pid is None."""

    def test_restart_timestamps_independent(self) -> None:
        """Test that restart_timestamps list is independent per instance."""


class TestWatchdogInit:
    """Tests for Watchdog initialization."""

    def test_stores_vault_manager(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that vault_manager is stored."""

    def test_stores_log_writer(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that log_writer is stored."""

    def test_default_check_interval(
        self, vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test default check_interval is 60."""

    def test_custom_check_interval(
        self, watchdog: Watchdog,
    ) -> None:
        """Test custom check_interval is stored."""

    def test_default_max_restarts(
        self, vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test default max_restarts is 3."""

    def test_not_running_initially(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that _running is False initially."""

    def test_empty_processes_initially(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that no processes registered initially."""


class TestRegisterProcess:
    """Tests for register_process method."""

    def test_adds_process_to_tracking(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that process is added to _processes dict."""

    def test_sets_running_status_when_pid_alive(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that status is Running when provided PID is alive."""

    def test_sets_not_started_when_no_pid(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that status is Not Started when no PID provided."""

    def test_resolves_relative_pid_file(
        self, watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that relative pid_file is resolved against vault path."""

    def test_stores_start_command(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that start_command is stored correctly."""

    def test_register_multiple_processes(
        self, watchdog: Watchdog,
    ) -> None:
        """Test registering multiple processes."""


class TestIsProcessRunning:
    """Tests for _is_process_running static method."""

    def test_current_pid_returns_true(self) -> None:
        """Test that current process PID returns True."""

    def test_dead_pid_returns_false(self) -> None:
        """Test that nonexistent PID returns False."""

    def test_handles_permission_error(self) -> None:
        """Test that PermissionError returns True (process exists)."""

    def test_handles_os_error(self) -> None:
        """Test that other OSError returns False."""


class TestCheckAll:
    """Tests for check_all method."""

    def test_returns_status_for_each_process(
        self, registered_watchdog: Watchdog,
    ) -> None:
        """Test that statuses returned for all registered processes."""

    def test_detects_running_process(
        self, registered_watchdog: Watchdog,
    ) -> None:
        """Test that running process is detected as Running."""

    def test_detects_dead_process(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that dead process is detected as Stopped."""

    def test_updates_last_seen_for_running(
        self, registered_watchdog: Watchdog,
    ) -> None:
        """Test that last_seen is updated for running processes."""

    def test_error_in_one_process_doesnt_stop_others(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that error checking one process doesn't affect others."""


class TestCheckProcess:
    """Tests for _check_process method."""

    def test_running_process_sets_running_status(
        self, registered_watchdog: Watchdog,
    ) -> None:
        """Test that alive PID sets status to Running."""

    def test_running_with_restarts_sets_degraded(
        self, registered_watchdog: Watchdog,
    ) -> None:
        """Test that alive PID with restart history sets Degraded."""

    def test_dead_process_triggers_restart(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that dead PID triggers restart attempt."""

    def test_no_pid_is_skipped(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that process with no PID is skipped."""


class TestRestartProcess:
    """Tests for _restart_process method."""

    def test_starts_subprocess(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that subprocess.Popen is called with start_command."""

    def test_updates_pid(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that PID is updated after restart."""

    def test_increments_restart_count(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that restart_count is incremented."""

    def test_sets_degraded_status(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that status is set to Degraded after restart."""

    def test_writes_pid_file(
        self, watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that PID file is written."""

    def test_returns_true_on_success(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that True is returned on successful restart."""

    def test_returns_false_on_failure(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that False is returned when Popen fails."""

    def test_stores_error_on_failure(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that last_error is set when restart fails."""


class TestMaxRestartsExceeded:
    """Tests for max restart behavior."""

    def test_does_not_restart_when_exceeded(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that restart is not attempted when max exceeded."""

    def test_creates_system_alert(
        self, watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that system alert is created when max exceeded."""

    def test_sets_failed_status(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that status is set to Failed when max exceeded."""

    def test_logs_failure(
        self, watchdog: Watchdog,
        log_writer: LogWriter,
    ) -> None:
        """Test that max restart exceeded is logged."""


class TestPruneRestartHistory:
    """Tests for _prune_restart_history method."""

    def test_removes_old_timestamps(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that timestamps outside window are removed."""

    def test_keeps_recent_timestamps(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that timestamps within window are kept."""

    def test_updates_restart_count(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that restart_count matches remaining timestamps."""

    def test_empty_history_stays_empty(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that empty restart history is handled correctly."""


class TestCreateSystemAlert:
    """Tests for _create_system_alert method."""

    def test_creates_file_in_needs_action(
        self, watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that alert file is created in /Needs_Action."""

    def test_alert_has_valid_frontmatter(
        self, watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that alert file has parseable frontmatter."""

    def test_alert_has_critical_priority(
        self, watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that alert priority is set to critical."""

    def test_alert_includes_process_name(
        self, watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that alert includes the failed process name."""

    def test_alert_includes_suggested_actions(
        self, watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that alert includes remediation suggestions."""


class TestUpdateSystemHealth:
    """Tests for _update_system_health method."""

    def test_writes_system_health_file(
        self, registered_watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that SYSTEM_HEALTH.md is written to vault root."""

    def test_includes_all_components(
        self, registered_watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that all registered components appear in file."""

    def test_includes_correct_status(
        self, registered_watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that component statuses are correct."""

    def test_includes_last_checked_timestamp(
        self, registered_watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that Last checked timestamp is present."""

    def test_includes_pid(
        self, registered_watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that PID is included in table."""

    def test_includes_restart_count(
        self, registered_watchdog: Watchdog,
        vault_manager: VaultManager,
    ) -> None:
        """Test that restart count is included in table."""


class TestStop:
    """Tests for stop method."""

    def test_sets_running_false(
        self, watchdog: Watchdog,
    ) -> None:
        """Test that stop sets _running to False."""
```

---

## Completion Checklist

- [ ] `src/ai_employee/orchestrator/watchdog.py` has module-level docstring
- [ ] `ProcessInfo` dataclass with all fields and defaults
- [ ] `ProcessInfo.restart_timestamps` uses `field(default_factory=list)`
- [ ] `Watchdog.__init__()` accepts vault_manager, log_writer, config params
- [ ] `register_process()` adds process with optional PID
- [ ] `register_process()` resolves relative pid_file paths
- [ ] `register_process()` detects alive PID and sets Running status
- [ ] `run()` loops calling check_all + _update_system_health
- [ ] `run()` sleeps interruptibly (checks _running each second)
- [ ] `stop()` sets _running = False
- [ ] `check_all()` returns status dict, isolates errors between processes
- [ ] `_check_process()` handles: running, running+restarts, dead, no PID
- [ ] `_is_process_running()` uses os.kill(pid, 0) with proper exception handling
- [ ] `_restart_process()` uses subprocess.Popen, updates PID/status/count
- [ ] `_restart_process()` writes PID file
- [ ] `_restart_process()` returns bool
- [ ] `_prune_restart_history()` removes timestamps outside window
- [ ] `_create_system_alert()` writes critical alert to /Needs_Action
- [ ] Alert has valid frontmatter with type=system_alert, priority=critical
- [ ] Alert body includes process name, error, suggested actions
- [ ] `_update_system_health()` writes SYSTEM_HEALTH.md to vault root
- [ ] SYSTEM_HEALTH.md has table with Component/Status/PID/Last Seen/Restarts
- [ ] SYSTEM_HEALTH.md has Recent Events section
- [ ] `get_process_statuses()` returns dict of ProcessInfo
- [ ] All methods have type hints and Google-style docstrings
- [ ] Uses `logging.getLogger('watchdog')`
- [ ] No print() statements
- [ ] No bare except: (uses specific exceptions)
- [ ] Single quotes throughout
- [ ] Tests: 13 classes with 45+ test methods, all with docstrings and -> None
- [ ] Tests use conftest fixtures: sample_vault, vault_manager, log_writer
- [ ] subprocess.Popen mocked in restart tests
- [ ] All tests pass: `python -m pytest tests/unit/test_watchdog.py -v`
- [ ] Linting passes: `python -m ruff check src/ai_employee/orchestrator/watchdog.py tests/unit/test_watchdog.py`
- [ ] Type checking passes: `python -m pyright src/ai_employee/orchestrator/watchdog.py`
- [ ] Git commit: `feat(watchdog): process health monitor with auto-restart`