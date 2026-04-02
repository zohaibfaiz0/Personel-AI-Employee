# Current Task: 4.1 — Orchestrator Core Loop

## Objective
Build the central orchestrator that coordinates all AI Employee components. The orchestrator implements the core run loop, singleton enforcement via PID-based lock file, and all individual processing step methods that move files through the vault state machine. Dashboard generation is excluded (Task 4.2).

The orchestrator is the brain of the system — it scans folders, triggers reasoning, creates approvals, executes approved actions, handles expired approvals, and recovers orphaned files from crashes.

## Files to Create

### 1. Implementation File
**Path:** `src/ai_employee/orchestrator/orchestrator.py`
**Action:** Create new file

### 2. Test File
**Path:** `tests/unit/test_orchestrator.py`
**Action:** Create new file

---

## Dependencies

```python
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.actions.approval_handler import ApprovalHandler
from ai_employee.exceptions import AIEmployeeError, ConfigurationError, VaultError
from ai_employee.models.approval import ApprovalRequest
from ai_employee.reasoning.claude_interface import ClaudeInterface
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import (
    generate_frontmatter,
    parse_frontmatter,
    update_frontmatter,
)
from ai_employee.utils.vault import VaultManager
```

---

## Architecture Overview

```
Orchestrator
├── __init__()                — Accepts all dependencies + config params
├── run()                     — Main loop: acquire lock → cycle → sleep → repeat
├── run_single_cycle()        — Calls all processing steps in order, returns results
├── stop()                    — Sets _running = False for graceful exit
├── is_running                — Property returning _running state
├── _process_inbox()          — Inbox → Needs_Action (up to max_items_per_cycle)
├── _process_needs_action()   — Claude reasoning → write plan → create approvals → move to Plans
├── _process_approved()       — Call ActionExecutor.execute() for each approved file
├── _check_expired_approvals()— Move expired Pending_Approval items to Rejected
├── _recover_in_progress()    — On first cycle, move orphaned In_Progress → Needs_Action
├── _acquire_lock()           — PID-based lock file, handles stale locks
├── _release_lock()           — Remove lock file
├── _is_pid_running()         — Static: cross-platform PID check via os.kill(pid, 0)
└── _sleep_interruptible()    — Sleep in 0.5s intervals, checking _running each interval

Processing Pipeline:
    /Inbox → /Needs_Action → /Plans + /Pending_Approval
                                      ↓ (human approval)
                               /Approved → /In_Progress → /Done

Cycle Step Order:
    1. _recover_in_progress()       [first cycle only]
    2. _process_inbox()
    3. _process_needs_action()
    4. _process_approved()
    5. _check_expired_approvals()

Error Isolation:
    - Each step is wrapped in try/except — failure in one step does NOT stop others
    - Each file within a step is wrapped in try/except — failure on one file does NOT stop others
    - All errors are logged with full context via LogWriter

Singleton Enforcement:
    Lock file: vault/.internal/orchestrator.lock
    Contains PID of running instance.
    On acquire: if lock exists, check if PID is alive.
        - Alive → raise ConfigurationError (another instance running)
        - Dead  → remove stale lock, acquire
    On release: delete lock file (in finally block of run())
```

---

## Orchestrator Class

```python
class Orchestrator:
    """Central coordinator for the AI Employee pipeline.

    The orchestrator is the core processing engine. It runs a continuous
    loop scanning vault folders and processing files through the state
    machine. Each cycle:
    1. Moves new items from /Inbox to /Needs_Action
    2. Invokes Claude reasoning on items in /Needs_Action
    3. Executes approved actions from /Approved
    4. Expires stale approval requests

    Singleton enforcement prevents multiple orchestrators from running
    against the same vault simultaneously via a PID-based lock file.

    Error isolation ensures that failures in one step or one file
    never stop the processing of other steps or files.

    Attributes:
        _vault_manager: VaultManager for file operations.
        _log_writer: LogWriter for audit logging.
        _claude_interface: ClaudeInterface for AI reasoning.
        _approval_handler: ApprovalHandler for creating approval requests.
        _action_executor: ActionExecutor for executing approved actions.
        _scan_interval: Seconds between processing cycles.
        _max_items_per_cycle: Max files to process per step per cycle.
        _running: Whether the orchestrator is actively running.
        _first_cycle: Whether the next cycle is the first (triggers recovery).

    Example:
        >>> orchestrator = Orchestrator(vm, lw, claude, handler, executor)
        >>> orchestrator.run()  # Blocks until stop() is called
    """
```

### Constructor

```python
def __init__(
    self,
    vault_manager: VaultManager,
    log_writer: LogWriter,
    claude_interface: ClaudeInterface,
    approval_handler: ApprovalHandler,
    action_executor: ActionExecutor,
    scan_interval: int = 10,
    max_items_per_cycle: int = 5,
) -> None:
    """Initialize the Orchestrator.

    Args:
        vault_manager: VaultManager instance for file operations.
        log_writer: LogWriter instance for audit logging.
        claude_interface: ClaudeInterface for AI reasoning.
        approval_handler: ApprovalHandler for creating approval files.
        action_executor: ActionExecutor for executing approved actions.
        scan_interval: Seconds between processing cycles. Default 10.
        max_items_per_cycle: Max files to process per step per cycle. Default 5.
    """
```

**Behavior:**
- Store all parameters as private attributes (`_vault_manager`, etc.)
- Create logger: `self._logger = logging.getLogger('orchestrator')`
- Set `self._running = False`
- Set `self._first_cycle = True`
- Set `self._lock_file: Path | None = None`

---

### run()

```python
def run(self) -> None:
    """Run the orchestrator main loop.

    Acquires the singleton lock, then enters a loop calling
    run_single_cycle() followed by an interruptible sleep.
    Exits when stop() is called. Releases lock in finally block.

    Raises:
        ConfigurationError: If another orchestrator instance is running.
    """
```

**Behavior:**
```python
self._acquire_lock()
self._running = True
self._logger.info('Orchestrator started (interval=%ds)', self._scan_interval)

try:
    while self._running:
        self.run_single_cycle()
        self._sleep_interruptible(self._scan_interval)
finally:
    self._running = False
    self._release_lock()
    self._logger.info('Orchestrator stopped')
```

---

### run_single_cycle()

```python
def run_single_cycle(self) -> dict[str, int]:
    """Execute one complete processing cycle.

    Calls all processing steps in order. Each step is independently
    error-isolated — failure in one step does not prevent others.

    On the first cycle, also runs _recover_in_progress() to handle
    any files orphaned by a previous crash.

    Returns:
        Dict mapping step names to counts of items processed.
        Example: {'inbox': 2, 'needs_action': 1, 'approved': 0, 'expired': 0}
    """
```

**Behavior:**
```python
self._logger.debug('Starting processing cycle')
results: dict[str, int] = {}

# Recovery on first cycle only
if self._first_cycle:
    try:
        results['recovered'] = self._recover_in_progress()
    except Exception as e:
        self._logger.error('Recovery step failed: %s', e)
        self._log_writer.log_action(
            component='orchestrator',
            action='recover_in_progress',
            result='failure',
            error=str(e),
        )
        results['recovered'] = 0
    self._first_cycle = False

# Processing steps — each independently error-isolated
steps: list[tuple[str, Any]] = [
    ('inbox', self._process_inbox),
    ('needs_action', self._process_needs_action),
    ('approved', self._process_approved),
    ('expired', self._check_expired_approvals),
]

for step_name, step_func in steps:
    try:
        results[step_name] = step_func()
    except Exception as e:
        self._logger.error('Step %s failed: %s', step_name, e)
        self._log_writer.log_action(
            component='orchestrator',
            action=f'step_{step_name}',
            result='failure',
            error=str(e),
        )
        results[step_name] = 0

total = sum(results.values())
if total > 0:
    self._logger.info(
        'Cycle complete: %s',
        ', '.join(f'{k}={v}' for k, v in results.items() if v > 0),
    )
else:
    self._logger.debug('Cycle complete: no items processed')

return results
```

---

### stop()

```python
def stop(self) -> None:
    """Signal the orchestrator to stop after the current cycle.

    Sets _running to False. The run() loop will exit after the
    current sleep interval completes (checked every 0.5s).
    """
```

**Behavior:**
```python
self._logger.info('Stop requested')
self._running = False
```

---

### is_running property

```python
@property
def is_running(self) -> bool:
    """Whether the orchestrator is currently running."""
    return self._running
```

---

### _process_inbox()

```python
def _process_inbox(self) -> int:
    """Move new items from /Inbox to /Needs_Action.

    Scans /Inbox for .md files, sorted by priority (highest first).
    Moves up to max_items_per_cycle files to /Needs_Action.
    Errors on individual files are logged and skipped.

    Returns:
        Number of files successfully moved.
    """
```

**Behavior:**
```python
files = self._vault_manager.scan_folder('Inbox', sort_by_priority=True)
count = 0

for file_path in files[:self._max_items_per_cycle]:
    filename = file_path.name
    try:
        self._vault_manager.move_task(filename, 'Inbox', 'Needs_Action')
        self._logger.info('Moved %s: Inbox → Needs_Action', filename)
        self._log_writer.log_action(
            component='orchestrator',
            action='process_inbox',
            result='success',
            input_data={'file': filename},
            output_data={'destination': 'Needs_Action'},
        )
        count += 1
    except VaultError as e:
        self._logger.error('Failed to move %s to Needs_Action: %s', filename, e)
        self._log_writer.log_action(
            component='orchestrator',
            action='process_inbox',
            result='failure',
            input_data={'file': filename},
            error=str(e),
        )

return count
```

---

### _process_needs_action()

```python
def _process_needs_action(self) -> int:
    """Process items in /Needs_Action via Claude reasoning.

    For each file in /Needs_Action (up to max_items_per_cycle):
    1. Read task content and parse frontmatter
    2. Invoke Claude reasoning via ClaudeInterface
    3. Write plan file to /Plans (with frontmatter)
    4. Create approval requests via ApprovalHandler
    5. Move original task file from /Needs_Action to /Plans

    If Claude fails on a file, that file is skipped (stays in
    /Needs_Action for retry on next cycle). Other files continue.

    Returns:
        Number of files successfully processed.
    """
```

**Behavior:**
```python
files = self._vault_manager.scan_folder(
    'Needs_Action', sort_by_priority=True,
)
count = 0

for file_path in files[:self._max_items_per_cycle]:
    filename = file_path.name
    try:
        # 1. Read task content
        content = self._vault_manager.read_task_file(filename, 'Needs_Action')
        metadata, body = parse_frontmatter(content)
        task_type = metadata.get('type', 'unknown')

        # 2. Invoke Claude reasoning
        result = self._claude_interface.reason_about_task(content, task_type)

        # 3. Write plan file to /Plans
        plan_filename = f'PLAN_{filename}'
        plan_metadata: dict[str, Any] = {
            'type': 'plan',
            'created': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'planned',
            'source': 'claude',
            'task_file': filename,
        }
        plan_content = generate_frontmatter(plan_metadata, result.plan_content)
        self._vault_manager.write_task_file(plan_filename, plan_content, 'Plans')

        # 4. Create approval requests
        for approval_data in result.approval_requests:
            self._approval_handler.create_approval_request(
                action_type=approval_data.get('action_type', 'unknown'),
                task_file=filename,
                plan_file=plan_filename,
                details=approval_data,
            )

        # 5. Move original task to Plans
        self._vault_manager.move_task(filename, 'Needs_Action', 'Plans')

        self._logger.info(
            'Processed %s: created plan + %d approval(s)',
            filename, len(result.approval_requests),
        )
        self._log_writer.log_action(
            component='orchestrator',
            action='process_needs_action',
            result='success',
            input_data={'file': filename, 'task_type': task_type},
            output_data={
                'plan_file': plan_filename,
                'approval_count': len(result.approval_requests),
                'duration_ms': result.duration_ms,
            },
        )
        count += 1

    except AIEmployeeError as e:
        self._logger.error('Failed to process %s: %s', filename, e)
        self._log_writer.log_action(
            component='orchestrator',
            action='process_needs_action',
            result='failure',
            input_data={'file': filename},
            error=str(e),
        )
    except Exception as e:
        self._logger.error('Unexpected error processing %s: %s', filename, e)
        self._log_writer.log_action(
            component='orchestrator',
            action='process_needs_action',
            result='failure',
            input_data={'file': filename},
            error=str(e),
        )

return count
```

---

### _process_approved()

```python
def _process_approved(self) -> int:
    """Execute approved actions from /Approved.

    For each file in /Approved, calls ActionExecutor.execute()
    which handles the full In_Progress → Done pipeline.

    Returns:
        Number of files successfully executed.
    """
```

**Behavior:**
```python
files = self._vault_manager.scan_folder('Approved')
count = 0

for file_path in files:
    filename = file_path.name
    try:
        success = self._action_executor.execute(filename)
        if success:
            count += 1
            self._logger.info('Executed approved action: %s', filename)
            self._log_writer.log_action(
                component='orchestrator',
                action='process_approved',
                result='success',
                input_data={'file': filename},
            )
        else:
            self._logger.warning(
                'Action executor returned failure for %s', filename,
            )
            self._log_writer.log_action(
                component='orchestrator',
                action='process_approved',
                result='failure',
                input_data={'file': filename},
                error='Action executor returned False',
            )
    except Exception as e:
        self._logger.error(
            'Failed to execute approved action %s: %s', filename, e,
        )
        self._log_writer.log_action(
            component='orchestrator',
            action='process_approved',
            result='failure',
            input_data={'file': filename},
            error=str(e),
        )

return count
```

---

### _check_expired_approvals()

```python
def _check_expired_approvals(self) -> int:
    """Move expired approval requests to /Rejected.

    Scans /Pending_Approval, parses each file's frontmatter,
    checks if the 'expires' timestamp is past. If expired,
    sets rejected_reason='expired' and moves to /Rejected.

    Returns:
        Number of expired approvals moved to Rejected.
    """
```

**Behavior:**
```python
files = self._vault_manager.scan_folder('Pending_Approval')
count = 0

for file_path in files:
    filename = file_path.name
    try:
        content = self._vault_manager.read_task_file(
            filename, 'Pending_Approval',
        )
        metadata, body = parse_frontmatter(content)
        approval = ApprovalRequest.from_frontmatter(metadata)

        if approval.is_expired():
            # Set rejection reason before moving
            updated_content = update_frontmatter(
                content, {'rejected_reason': 'expired'},
            )
            self._vault_manager.write_task_file(
                filename, updated_content, 'Pending_Approval',
            )

            # Move to Rejected (move_task updates status to 'rejected')
            self._vault_manager.move_task(
                filename, 'Pending_Approval', 'Rejected',
            )

            self._logger.info('Expired approval moved to Rejected: %s', filename)
            self._log_writer.log_action(
                component='orchestrator',
                action='expire_approval',
                result='success',
                input_data={'file': filename},
                output_data={'reason': 'expired'},
            )
            count += 1

    except (VaultError, ValueError) as e:
        self._logger.error(
            'Failed to check expiry for %s: %s', filename, e,
        )
        self._log_writer.log_action(
            component='orchestrator',
            action='expire_approval',
            result='failure',
            input_data={'file': filename},
            error=str(e),
        )

return count
```

---

### _recover_in_progress()

```python
def _recover_in_progress(self) -> int:
    """Recover orphaned files in /In_Progress from a previous crash.

    Called only on the first cycle after startup. Moves any files
    found in /In_Progress back to /Needs_Action for re-processing.

    Returns:
        Number of files recovered.
    """
```

**Behavior:**
```python
files = self._vault_manager.scan_folder('In_Progress')
if not files:
    return 0

self._logger.warning(
    'Found %d orphaned file(s) in In_Progress, recovering...', len(files),
)
count = 0

for file_path in files:
    filename = file_path.name
    try:
        self._vault_manager.move_task(filename, 'In_Progress', 'Needs_Action')
        self._logger.info('Recovered orphaned file: %s → Needs_Action', filename)
        self._log_writer.log_action(
            component='orchestrator',
            action='recover_in_progress',
            result='success',
            input_data={'file': filename},
            output_data={'destination': 'Needs_Action'},
        )
        count += 1
    except VaultError as e:
        self._logger.error('Failed to recover %s: %s', filename, e)
        self._log_writer.log_action(
            component='orchestrator',
            action='recover_in_progress',
            result='failure',
            input_data={'file': filename},
            error=str(e),
        )

return count
```

---

### _acquire_lock()

```python
def _acquire_lock(self) -> None:
    """Acquire the singleton lock for this vault.

    Creates a lock file at vault/.internal/orchestrator.lock
    containing the current PID. If a lock file already exists:
    - If the PID is alive → raise ConfigurationError
    - If the PID is dead → remove stale lock and acquire

    Raises:
        ConfigurationError: If another orchestrator instance is running.
    """
```

**Behavior:**
```python
lock_path = self._vault_manager.vault_path / '.internal' / 'orchestrator.lock'
lock_path.parent.mkdir(parents=True, exist_ok=True)

if lock_path.exists():
    try:
        existing_pid = int(lock_path.read_text(encoding='utf-8').strip())
        if self._is_pid_running(existing_pid):
            raise ConfigurationError(
                f'Another orchestrator instance is running (PID: {existing_pid})'
            )
        self._logger.warning(
            'Removing stale lock file (PID %d no longer running)', existing_pid,
        )
    except ValueError:
        self._logger.warning('Removing invalid lock file (non-integer content)')

lock_path.write_text(str(os.getpid()), encoding='utf-8')
self._lock_file = lock_path
self._logger.debug('Lock acquired (PID: %d)', os.getpid())
```

---

### _release_lock()

```python
def _release_lock(self) -> None:
    """Release the singleton lock by removing the lock file."""
```

**Behavior:**
```python
if self._lock_file is not None and self._lock_file.exists():
    self._lock_file.unlink(missing_ok=True)
    self._logger.debug('Lock released')
```

---

### _is_pid_running()

```python
@staticmethod
def _is_pid_running(pid: int) -> bool:
    """Check if a process with the given PID is currently running.

    Uses os.kill(pid, 0) which checks existence without sending
    a signal. Works cross-platform on Unix/macOS.

    Args:
        pid: Process ID to check.

    Returns:
        True if the process is running, False otherwise.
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
    # Process exists but we don't have permission to signal it
    return True
except OSError:
    return False
```

---

### _sleep_interruptible()

```python
def _sleep_interruptible(self, seconds: float) -> None:
    """Sleep for the given duration, checking _running every 0.5s.

    Allows stop() to interrupt the sleep within 0.5 seconds
    instead of waiting for the full duration.

    Args:
        seconds: Total seconds to sleep.
    """
```

**Behavior:**
```python
interval = 0.5
elapsed = 0.0
while elapsed < seconds and self._running:
    time.sleep(min(interval, seconds - elapsed))
    elapsed += interval
```

---

## Module Structure

```python
"""Central orchestrator coordinating the AI Employee pipeline.

This module provides the Orchestrator class that coordinates all
components of the AI Employee system. It implements the core
processing loop that moves files through the vault state machine.

Processing Pipeline:
    /Inbox → /Needs_Action → /Plans + /Pending_Approval
                                      ↓ (human approval)
                               /Approved → /In_Progress → /Done

Cycle Steps (in order):
    1. _recover_in_progress() — first cycle only, handles crash recovery
    2. _process_inbox() — move new items to Needs_Action
    3. _process_needs_action() — invoke Claude, create plans + approvals
    4. _process_approved() — execute approved actions
    5. _check_expired_approvals() — expire stale approval requests

Error Isolation:
    Each step and each file within a step is independently
    error-isolated. Failures are logged but never stop processing.

Singleton Enforcement:
    PID-based lock file at vault/.internal/orchestrator.lock
    prevents multiple orchestrator instances per vault.

Usage:
    >>> from ai_employee.orchestrator.orchestrator import Orchestrator
    >>>
    >>> orchestrator = Orchestrator(vm, lw, claude, handler, executor)
    >>> orchestrator.run()  # Blocks until stop() is called
"""

import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.actions.approval_handler import ApprovalHandler
from ai_employee.exceptions import AIEmployeeError, ConfigurationError, VaultError
from ai_employee.models.approval import ApprovalRequest
from ai_employee.reasoning.claude_interface import ClaudeInterface
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import (
    generate_frontmatter,
    parse_frontmatter,
    update_frontmatter,
)
from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


class Orchestrator:
    """Central coordinator for the AI Employee pipeline."""

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        claude_interface: ClaudeInterface,
        approval_handler: ApprovalHandler,
        action_executor: ActionExecutor,
        scan_interval: int = 10,
        max_items_per_cycle: int = 5,
    ) -> None: ...

    def run(self) -> None: ...
    def run_single_cycle(self) -> dict[str, int]: ...
    def stop(self) -> None: ...

    @property
    def is_running(self) -> bool: ...

    def _process_inbox(self) -> int: ...
    def _process_needs_action(self) -> int: ...
    def _process_approved(self) -> int: ...
    def _check_expired_approvals(self) -> int: ...
    def _recover_in_progress(self) -> int: ...
    def _acquire_lock(self) -> None: ...
    def _release_lock(self) -> None: ...

    @staticmethod
    def _is_pid_running(pid: int) -> bool: ...

    def _sleep_interruptible(self, seconds: float) -> None: ...
```

---

## Tests to Implement

### tests/unit/test_orchestrator.py

```python
"""Tests for Orchestrator module."""

import os
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.exceptions import ConfigurationError
from ai_employee.orchestrator.orchestrator import Orchestrator
from ai_employee.reasoning.claude_interface import ClaudeInterface, ReasoningResult
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter
from ai_employee.utils.vault import VaultManager
```

### Test Helpers

```python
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
    now = datetime.now(timezone.utc)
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
```

### Test Fixtures

```python
@pytest.fixture
def mock_claude() -> MagicMock:
    """Create a mock ClaudeInterface that returns a valid ReasoningResult."""
    mock = MagicMock()
    mock.reason_about_task.return_value = ReasoningResult(
        plan_content='# Plan\n\nAnalysis and recommended actions.\n',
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
    """Create a mock ActionExecutor that always succeeds."""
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
    """Create an Orchestrator with mocked dependencies for testing."""
    return Orchestrator(
        vault_manager=vault_manager,
        log_writer=log_writer,
        claude_interface=mock_claude,
        approval_handler=mock_approval_handler,
        action_executor=mock_action_executor,
        scan_interval=1,
        max_items_per_cycle=5,
    )
```

### Test Classes and Methods

```python
class TestOrchestratorInit:
    """Tests for Orchestrator initialization."""

    def test_stores_vault_manager(
        self, orchestrator: Orchestrator,
    ) -> None:
        """Test that vault_manager is stored."""

    def test_stores_scan_interval(
        self, orchestrator: Orchestrator,
    ) -> None:
        """Test that scan_interval is stored."""

    def test_not_running_initially(
        self, orchestrator: Orchestrator,
    ) -> None:
        """Test that orchestrator is not running after init."""

    def test_first_cycle_flag_set(
        self, orchestrator: Orchestrator,
    ) -> None:
        """Test that _first_cycle is True after init."""


class TestProcessInbox:
    """Tests for _process_inbox — Inbox → Needs_Action."""

    def test_moves_files_to_needs_action(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that files are moved from Inbox to Needs_Action."""
        # Create file in Inbox, call _process_inbox, verify in Needs_Action

    def test_respects_max_items_per_cycle(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that only max_items_per_cycle files are moved."""
        # Create more files than max, verify only max moved

    def test_processes_by_priority_order(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that highest priority files are processed first."""
        # Create files with different priorities, verify order

    def test_empty_inbox_returns_zero(
        self, orchestrator: Orchestrator,
    ) -> None:
        """Test that empty Inbox returns 0."""

    def test_logs_each_move(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager, log_writer: LogWriter,
        sample_vault: Path,
    ) -> None:
        """Test that each move is logged via LogWriter."""


class TestProcessNeedsAction:
    """Tests for _process_needs_action — Claude reasoning pipeline."""

    def test_triggers_claude_reasoning(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager, mock_claude: MagicMock,
        sample_vault: Path,
    ) -> None:
        """Test that ClaudeInterface.reason_about_task is called."""

    def test_creates_plan_file(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that a plan file is written to /Plans."""

    def test_creates_approval_requests(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager,
        mock_approval_handler: MagicMock, sample_vault: Path,
    ) -> None:
        """Test that ApprovalHandler.create_approval_request is called."""

    def test_moves_task_to_plans(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that original task file moves to /Plans."""

    def test_handles_claude_failure_gracefully(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager,
        mock_claude: MagicMock, sample_vault: Path,
    ) -> None:
        """Test that Claude failure logs error, file stays in Needs_Action."""
        # mock_claude.reason_about_task.side_effect = ReasoningError(...)

    def test_skips_file_on_error_continues_others(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager,
        mock_claude: MagicMock, sample_vault: Path,
    ) -> None:
        """Test that error on one file doesn't stop processing of others."""
        # First call raises, second succeeds. Verify second file processed.


class TestProcessApproved:
    """Tests for _process_approved — execute approved actions."""

    def test_calls_action_executor(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager,
        mock_action_executor: MagicMock, sample_vault: Path,
    ) -> None:
        """Test that ActionExecutor.execute is called for each file."""

    def test_logs_completion(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager,
        mock_action_executor: MagicMock,
        log_writer: LogWriter, sample_vault: Path,
    ) -> None:
        """Test that successful execution is logged."""

    def test_empty_returns_zero(
        self, orchestrator: Orchestrator,
    ) -> None:
        """Test that empty /Approved returns 0."""

    def test_executor_failure_logged(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager,
        mock_action_executor: MagicMock, sample_vault: Path,
    ) -> None:
        """Test that executor returning False is logged as failure."""
        # mock_action_executor.execute.return_value = False


class TestCheckExpiredApprovals:
    """Tests for _check_expired_approvals — expiry enforcement."""

    def test_moves_expired_to_rejected(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that expired approvals are moved to /Rejected."""
        # Create approval with hours_until_expiry=-1

    def test_sets_reason_expired(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that rejected_reason is set to 'expired' in frontmatter."""

    def test_ignores_fresh_items(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that non-expired approvals are NOT moved."""
        # Create approval with hours_until_expiry=24, verify stays in Pending_Approval


class TestRecoverInProgress:
    """Tests for _recover_in_progress — crash recovery."""

    def test_handles_orphaned_files(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that files in /In_Progress are moved to /Needs_Action."""

    def test_empty_returns_zero(
        self, orchestrator: Orchestrator,
    ) -> None:
        """Test that empty /In_Progress returns 0."""

    def test_logs_recovery(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager,
        log_writer: LogWriter, sample_vault: Path,
    ) -> None:
        """Test that recovery actions are logged."""


class TestRunSingleCycle:
    """Tests for run_single_cycle — full cycle coordination."""

    def test_calls_all_steps_in_order(
        self, orchestrator: Orchestrator,
        sample_vault: Path,
    ) -> None:
        """Test that all processing steps are called and results returned."""

    def test_returns_results_dict(
        self, orchestrator: Orchestrator,
        sample_vault: Path,
    ) -> None:
        """Test that return value is dict with step counts."""

    def test_first_cycle_runs_recovery(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that _recover_in_progress is called on first cycle only."""

    def test_second_cycle_skips_recovery(
        self, orchestrator: Orchestrator,
        sample_vault: Path,
    ) -> None:
        """Test that second cycle does NOT run recovery."""

    def test_step_failure_does_not_stop_others(
        self, orchestrator: Orchestrator,
        sample_vault: Path,
    ) -> None:
        """Test that exception in one step doesn't prevent others."""
        # Patch one step to raise, verify others still run


class TestSingletonLock:
    """Tests for PID-based singleton lock mechanism."""

    def test_acquire_succeeds_when_no_other_instance(
        self, orchestrator: Orchestrator,
        sample_vault: Path,
    ) -> None:
        """Test that lock acquisition succeeds with no existing lock."""

    def test_acquire_fails_when_another_instance_running(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that lock fails when lock file has a live PID."""
        # Write current PID to lock file, verify ConfigurationError

    def test_acquire_handles_stale_lock_file(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that stale lock (dead PID) is removed and lock acquired."""
        # Write a dead PID (99999999), verify lock acquired

    def test_release_removes_lock_file(
        self, orchestrator: Orchestrator,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that release removes the lock file."""


class TestStop:
    """Tests for stop mechanism."""

    def test_stop_sets_running_false(
        self, orchestrator: Orchestrator,
    ) -> None:
        """Test that stop() sets is_running to False."""

    def test_stop_causes_run_to_exit(
        self, orchestrator: Orchestrator,
        sample_vault: Path,
    ) -> None:
        """Test that calling stop() causes run() to exit."""
        # Start run() in a thread, call stop(), verify thread exits
```

---

## Completion Checklist

- [ ] `src/ai_employee/orchestrator/orchestrator.py` has module-level docstring
- [ ] `Orchestrator.__init__()` accepts all 7 parameters (5 dependencies + 2 config)
- [ ] `run()` acquires lock, loops, releases lock in finally
- [ ] `run_single_cycle()` calls all 4 processing steps in order
- [ ] `run_single_cycle()` runs `_recover_in_progress()` on first cycle only
- [ ] `run_single_cycle()` returns dict with step counts
- [ ] `run_single_cycle()` wraps each step in try/except (error isolation)
- [ ] `stop()` sets `_running = False`
- [ ] `is_running` property returns `_running`
- [ ] `_process_inbox()` moves files Inbox → Needs_Action
- [ ] `_process_inbox()` respects `max_items_per_cycle` limit
- [ ] `_process_inbox()` scans with `sort_by_priority=True`
- [ ] `_process_inbox()` logs each move via LogWriter
- [ ] `_process_inbox()` catches VaultError per file, continues
- [ ] `_process_needs_action()` reads task, invokes Claude, writes plan, creates approvals
- [ ] `_process_needs_action()` writes plan file with proper frontmatter
- [ ] `_process_needs_action()` calls approval_handler.create_approval_request for each approval
- [ ] `_process_needs_action()` moves original task Needs_Action → Plans
- [ ] `_process_needs_action()` catches AIEmployeeError + Exception per file
- [ ] `_process_needs_action()` file stays in Needs_Action on Claude failure
- [ ] `_process_approved()` calls action_executor.execute for each file
- [ ] `_process_approved()` logs success/failure
- [ ] `_check_expired_approvals()` parses frontmatter, checks is_expired()
- [ ] `_check_expired_approvals()` sets rejected_reason='expired' before moving
- [ ] `_check_expired_approvals()` moves Pending_Approval → Rejected
- [ ] `_check_expired_approvals()` ignores non-expired items
- [ ] `_recover_in_progress()` moves orphaned files In_Progress → Needs_Action
- [ ] `_recover_in_progress()` logs each recovery
- [ ] `_acquire_lock()` creates PID-based lock file at .internal/orchestrator.lock
- [ ] `_acquire_lock()` raises ConfigurationError if another instance running
- [ ] `_acquire_lock()` removes stale lock files (dead PID)
- [ ] `_release_lock()` removes lock file
- [ ] `_is_pid_running()` uses os.kill(pid, 0) for cross-platform check
- [ ] `_sleep_interruptible()` checks _running every 0.5s
- [ ] All methods have type hints and Google-style docstrings
- [ ] Uses `logging.getLogger('orchestrator')`
- [ ] No print() statements
- [ ] No bare except: (catches specific exceptions + Exception)
- [ ] Single quotes throughout
- [ ] `tests/unit/test_orchestrator.py` has module docstring
- [ ] Helper functions create realistic task and approval content
- [ ] All test methods have docstrings and `-> None` return type
- [ ] 9 test classes with 24+ test methods total
- [ ] Tests verify: init, inbox, needs_action, approved, expired, recovery, cycle, lock, stop
- [ ] ClaudeInterface fully mocked in all tests
- [ ] Tests use conftest fixtures: sample_vault, vault_manager, log_writer
- [ ] All tests pass: `uv run pytest tests/unit/test_orchestrator.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/orchestrator/orchestrator.py tests/unit/test_orchestrator.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/orchestrator/orchestrator.py`
- [ ] Git commit: `feat(orchestrator): core processing loop with state machine management`