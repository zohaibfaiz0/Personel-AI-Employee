# Current Task: 3.4 — Action Executor (Bronze)

## Objective
Build the Bronze tier action executor that processes approved actions. When a human moves an approval request from `/Approved`, the executor reads it, moves it through `/In_Progress`, logs what WOULD be executed (dry execution), and moves it to `/Done`. In the Bronze tier, NO real external actions are performed — the executor only logs the action details and simulates success. This design creates a clean extension point for the Silver tier where real MCP-based execution will be added.

## Files to Create

### 1. Implementation File
**Path:** `src/ai_employee/actions/action_executor.py`
**Action:** Create new file

### 2. Test File
**Path:** `tests/unit/test_action_executor.py`
**Action:** Create new file

---

## Dependencies

```python
import logging
from pathlib import Path
from typing import Any

from ai_employee.exceptions import ActionError, VaultError
from ai_employee.models.approval import ApprovalRequest
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import parse_frontmatter
from ai_employee.utils.vault import VaultManager
```

---

## Architecture Overview

```
ActionExecutor
├── __init__()           — Accepts VaultManager, LogWriter
├── execute()            — Full pipeline: read → move to In_Progress → execute → move to Done
├── _execute_action()    — Bronze: dry execution (log only). Silver: real MCP execution.
└── _read_approval()     — Read and parse approval file frontmatter into ApprovalRequest

Execution Flow:
    /Approved/APPROVAL_REQUEST_xxx.md
        ↓ read file, parse frontmatter
    /In_Progress/APPROVAL_REQUEST_xxx.md
        ↓ _execute_action() — Bronze: log "[DRY EXECUTION]"
    /Done/APPROVAL_REQUEST_xxx.md
        ↓ logged as complete

Error Flow:
    /Approved/APPROVAL_REQUEST_xxx.md
        ↓ read file, parse frontmatter
    /In_Progress/APPROVAL_REQUEST_xxx.md
        ↓ _execute_action() FAILS
    stays in /In_Progress with error logged
```

---

## ActionExecutor Class

```python
class ActionExecutor:
    """Processes approved actions by executing them.

    In the Bronze tier, this executor performs "dry execution" —
    it logs what would be done but does not perform any real
    external actions. This provides a complete pipeline for
    testing and a clean extension point for the Silver tier
    where real MCP-based execution will be added.

    Execution Pipeline:
    1. Read approval file from /Approved
    2. Parse frontmatter to get action details
    3. Move file to /In_Progress
    4. Call _execute_action() — Bronze: log only, always succeeds
    5. Move file to /Done
    6. Log completion

    Error Handling:
    - If the approval file can't be read or parsed → return False, log error
    - If _execute_action() fails → file stays in /In_Progress, log error
    - If file moves fail → log error, return False

    Attributes:
        _vault_manager: VaultManager for file operations.
        _log_writer: LogWriter for audit logging.

    Example:
        >>> executor = ActionExecutor(vault_manager, log_writer)
        >>> success = executor.execute('APPROVAL_REQUEST_send_email_20260107.md')
        >>> # Bronze tier: logs "[DRY EXECUTION] Would execute: send_email"
        >>> # Moves file: /Approved → /In_Progress → /Done
    """
```

### Constructor

```python
def __init__(
    self,
    vault_manager: VaultManager,
    log_writer: LogWriter,
) -> None:
    """Initialize the ActionExecutor.

    Args:
        vault_manager: VaultManager instance for file operations.
        log_writer: LogWriter instance for audit logging.
    """
```

**Behavior:**
- Store both parameters as private attributes
- Create logger: `self._logger = logging.getLogger('action_executor')`

---

### execute()

```python
def execute(self, filename: str) -> bool:
    """Execute an approved action.

    Reads the approval file from /Approved, moves it through the
    execution pipeline (/In_Progress → /Done), and logs all steps.

    Args:
        filename: Name of the approval file in /Approved
            (e.g., 'APPROVAL_REQUEST_send_email_20260107.md').

    Returns:
        True if execution succeeded, False on any error.
    """
```

**Behavior:**
```python
self._logger.info('Executing approved action: %s', filename)

# 1. Read and parse the approval file
try:
    approval = self._read_approval(filename)
except (VaultError, ValueError) as e:
    self._logger.error('Failed to read approval file %s: %s', filename, e)
    self._log_writer.log_action(
        component='action_executor',
        action='execute',
        result='failure',
        input_data={'file': filename},
        error=str(e),
    )
    return False

# 2. Move to In_Progress
try:
    self._vault_manager.move_task(filename, 'Approved', 'In_Progress')
except VaultError as e:
    self._logger.error('Failed to move %s to In_Progress: %s', filename, e)
    self._log_writer.log_action(
        component='action_executor',
        action='move_to_in_progress',
        result='failure',
        input_data={'file': filename},
        error=str(e),
    )
    return False

self._log_writer.log_action(
    component='action_executor',
    action='move_to_in_progress',
    result='success',
    input_data={'file': filename},
    output_data={'action_type': approval.action_type},
)

# 3. Execute the action
try:
    success = self._execute_action(approval)
except Exception as e:
    self._logger.error(
        'Action execution failed for %s: %s', filename, e,
    )
    self._log_writer.log_action(
        component='action_executor',
        action='execute_action',
        result='failure',
        input_data={
            'file': filename,
            'action_type': approval.action_type,
        },
        error=str(e),
    )
    # File stays in In_Progress on failure
    return False

if not success:
    self._logger.error('Action returned failure for %s', filename)
    self._log_writer.log_action(
        component='action_executor',
        action='execute_action',
        result='failure',
        input_data={
            'file': filename,
            'action_type': approval.action_type,
        },
        error='Action returned False',
    )
    return False

# 4. Move to Done
try:
    self._vault_manager.move_task(filename, 'In_Progress', 'Done')
except VaultError as e:
    self._logger.error('Failed to move %s to Done: %s', filename, e)
    self._log_writer.log_action(
        component='action_executor',
        action='move_to_done',
        result='failure',
        input_data={'file': filename},
        error=str(e),
    )
    return False

# 5. Log completion
self._logger.info('Action completed: %s (%s)', filename, approval.action_type)
self._log_writer.log_action(
    component='action_executor',
    action='execute',
    result='success',
    input_data={
        'file': filename,
        'action_type': approval.action_type,
    },
    output_data={
        'description': approval.description,
        'risk_level': approval.risk_level,
    },
)

return True
```

---

### _execute_action()

```python
def _execute_action(self, approval: ApprovalRequest) -> bool:
    """Execute the approved action.

    Bronze tier: Performs dry execution — logs what would be done
    but does not perform any real external action. Always returns True.

    This method is designed as an extension point. In Silver tier,
    it will be overridden or extended to perform real actions via
    MCP servers.

    Args:
        approval: The parsed ApprovalRequest with action details.

    Returns:
        True if execution succeeded, False if it failed.
    """
```

**Behavior:**
```python
self._logger.info(
    '[DRY EXECUTION] Would execute: %s — %s',
    approval.action_type,
    approval.description,
)

if approval.proposed_action:
    for key, value in approval.proposed_action.items():
        self._logger.info(
            '[DRY EXECUTION]   %s: %s',
            key, value,
        )

self._log_writer.log_action(
    component='action_executor',
    action='dry_execute',
    result='success',
    input_data={
        'action_type': approval.action_type,
        'description': approval.description,
        'risk_level': approval.risk_level,
    },
    output_data={
        'proposed_action': approval.proposed_action or {},
    },
    dry_run=True,
)

return True
```

---

### _read_approval()

```python
def _read_approval(self, filename: str) -> ApprovalRequest:
    """Read and parse an approval file from /Approved.

    Args:
        filename: Name of the file in /Approved.

    Returns:
        Parsed ApprovalRequest instance.

    Raises:
        VaultError: If the file cannot be read.
        ValueError: If the frontmatter is missing required fields.
    """
```

**Behavior:**
1. Read file: `content = self._vault_manager.read_task_file(filename, 'Approved')`
2. Parse frontmatter: `metadata, body = parse_frontmatter(content)`
3. Create model: `approval = ApprovalRequest.from_frontmatter(metadata)`
4. Return the approval

---

## Module Structure

```python
"""Action executor for processing approved actions.

This module provides the ActionExecutor class that processes
approved actions by moving them through the execution pipeline.

Bronze Tier Behavior:
    In the Bronze tier, the executor performs "dry execution" —
    it logs what would be done but does not perform any real
    external actions. This provides a complete pipeline for
    testing the full approval → execution flow.

Silver Tier Extension Point:
    The _execute_action() method is designed to be overridden
    or extended in the Silver tier to perform real actions via
    MCP (Model Context Protocol) servers.

Execution Pipeline:
    /Approved → read & parse → /In_Progress → execute → /Done
    
    On error: file stays in /In_Progress

Logging:
    Every step is logged via LogWriter for full audit trail:
    - move_to_in_progress
    - dry_execute (or execute in Silver)
    - move_to_done
    - Any errors

Usage:
    >>> from ai_employee.actions.action_executor import ActionExecutor
    >>>
    >>> executor = ActionExecutor(vault_manager, log_writer)
    >>> success = executor.execute('APPROVAL_REQUEST_send_email_20260107.md')
    >>> # Logs: [DRY EXECUTION] Would execute: send_email
    >>> # Moves: /Approved → /In_Progress → /Done
"""

import logging
from pathlib import Path
from typing import Any

from ai_employee.exceptions import ActionError, VaultError
from ai_employee.models.approval import ApprovalRequest
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import parse_frontmatter
from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


class ActionExecutor:
    """Processes approved actions by executing them."""

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None: ...

    def execute(self, filename: str) -> bool: ...

    def _execute_action(self, approval: ApprovalRequest) -> bool: ...

    def _read_approval(self, filename: str) -> ApprovalRequest: ...
```

---

## Tests to Implement

### tests/unit/test_action_executor.py

```python
"""Tests for ActionExecutor module."""

from pathlib import Path
from typing import Any

import pytest

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.models.approval import ApprovalRequest
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter
from ai_employee.utils.vault import VaultManager
```

### Test Helpers

```python
def _make_approval_content(
    action_type: str = 'send_email',
    status: str = 'approved',
    risk_level: str = 'medium',
    description: str = 'Send reply to client',
    task_file: str = 'EMAIL_abc123.md',
    proposed_action: dict[str, Any] | None = None,
) -> str:
    """Create approval request file content with valid frontmatter."""
    metadata: dict[str, Any] = {
        'action_type': action_type,
        'request_id': f'APPROVAL_{action_type}_test_20260107T103500Z',
        'created': '2026-01-07T10:35:00Z',
        'expires': '2026-01-08T10:35:00Z',
        'status': status,
        'risk_level': risk_level,
        'description': description,
        'task_file': task_file,
    }
    if proposed_action is not None:
        metadata['proposed_action'] = proposed_action
    body = (
        f'# Approval Request: {action_type}\n'
        '\n'
        '## Proposed Action\n'
        '\n'
        f'{description}\n'
        '\n'
        '## Instructions\n'
        '\n'
        '- ✅ Approved\n'
    )
    return generate_frontmatter(metadata, body)


def _create_approval_file(
    vault_manager: VaultManager,
    filename: str = 'APPROVAL_REQUEST_send_email_20260107T103500Z.md',
    **kwargs: Any,
) -> Path:
    """Create an approval file in /Approved for testing."""
    content = _make_approval_content(**kwargs)
    return vault_manager.write_task_file(filename, content, 'Approved')
```

### Test Fixtures

```python
@pytest.fixture
def action_executor(
    vault_manager: VaultManager,
    log_writer: LogWriter,
) -> ActionExecutor:
    """Create an ActionExecutor for testing."""
    return ActionExecutor(
        vault_manager=vault_manager,
        log_writer=log_writer,
    )
```

### Test Classes and Methods

```python
class TestActionExecutorInit:
    """Tests for ActionExecutor initialization."""

    def test_stores_vault_manager(
        self, action_executor: ActionExecutor,
    ) -> None:
        """Test that vault_manager is stored."""

    def test_stores_log_writer(
        self, action_executor: ActionExecutor,
    ) -> None:
        """Test that log_writer is stored."""


class TestExecute:
    """Tests for execute method — full pipeline."""

    def test_returns_true_on_success(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
    ) -> None:
        """Test that execute returns True on successful execution."""

    def test_moves_from_approved_to_in_progress(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
    ) -> None:
        """Test that file is moved from /Approved to /In_Progress."""

    def test_moves_from_in_progress_to_done(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
    ) -> None:
        """Test that file moves from /In_Progress to /Done on success."""

    def test_file_in_done_after_success(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that file ends up in /Done after successful execution."""

    def test_file_not_in_approved_after_success(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that file is no longer in /Approved after execution."""

    def test_logs_move_to_in_progress(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
        log_writer: LogWriter, sample_vault: Path,
    ) -> None:
        """Test that move to In_Progress is logged."""

    def test_logs_completion(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
        log_writer: LogWriter, sample_vault: Path,
    ) -> None:
        """Test that successful completion is logged."""

    def test_invalid_file_returns_false(
        self, action_executor: ActionExecutor,
    ) -> None:
        """Test that missing/invalid file returns False."""

    def test_invalid_file_does_not_crash(
        self, action_executor: ActionExecutor,
    ) -> None:
        """Test that errors are caught, not raised."""

    def test_with_proposed_action_details(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
    ) -> None:
        """Test execution with proposed_action details in frontmatter."""

    def test_with_different_action_types(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
    ) -> None:
        """Test execution with various action types."""


class TestExecuteErrorHandling:
    """Tests for error handling in execute method."""

    def test_file_not_found_returns_false(
        self, action_executor: ActionExecutor,
    ) -> None:
        """Test that missing file returns False."""

    def test_invalid_frontmatter_returns_false(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
    ) -> None:
        """Test that unparseable frontmatter returns False."""

    def test_missing_required_field_returns_false(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
    ) -> None:
        """Test that missing required fields returns False."""

    def test_error_leaves_file_in_in_progress(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager, sample_vault: Path,
    ) -> None:
        """Test that execution error leaves file in /In_Progress."""

    def test_error_logged_with_details(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
        log_writer: LogWriter, sample_vault: Path,
    ) -> None:
        """Test that errors are logged with context."""


class TestExecuteAction:
    """Tests for _execute_action method — Bronze tier dry execution."""

    def test_returns_true(
        self, action_executor: ActionExecutor,
    ) -> None:
        """Test that Bronze tier always returns True."""

    def test_does_not_perform_real_action(
        self, action_executor: ActionExecutor,
    ) -> None:
        """Test that no real external actions are performed."""

    def test_logs_dry_execution(
        self, action_executor: ActionExecutor,
        log_writer: LogWriter, sample_vault: Path,
    ) -> None:
        """Test that dry execution is logged."""

    def test_logs_action_type(
        self, action_executor: ActionExecutor,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Test that DRY EXECUTION log includes action_type."""

    def test_logs_description(
        self, action_executor: ActionExecutor,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Test that DRY EXECUTION log includes description."""

    def test_logs_proposed_action_details(
        self, action_executor: ActionExecutor,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Test that proposed_action parameters are logged."""

    def test_no_proposed_action_still_succeeds(
        self, action_executor: ActionExecutor,
    ) -> None:
        """Test that missing proposed_action doesn't cause errors."""

    def test_log_writer_records_dry_run_flag(
        self, action_executor: ActionExecutor,
        log_writer: LogWriter, sample_vault: Path,
    ) -> None:
        """Test that log_action is called with dry_run=True."""


class TestReadApproval:
    """Tests for _read_approval method."""

    def test_reads_and_parses_file(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
    ) -> None:
        """Test that file is read and parsed into ApprovalRequest."""

    def test_returns_approval_request(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
    ) -> None:
        """Test that return type is ApprovalRequest."""

    def test_extracts_action_type(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
    ) -> None:
        """Test that action_type is correctly extracted."""

    def test_extracts_description(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
    ) -> None:
        """Test that description is correctly extracted."""

    def test_extracts_risk_level(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
    ) -> None:
        """Test that risk_level is correctly extracted."""

    def test_extracts_proposed_action(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
    ) -> None:
        """Test that proposed_action dict is correctly extracted."""

    def test_missing_file_raises_vault_error(
        self, action_executor: ActionExecutor,
    ) -> None:
        """Test that missing file raises VaultError."""

    def test_missing_required_field_raises_value_error(
        self, action_executor: ActionExecutor,
        vault_manager: VaultManager,
    ) -> None:
        """Test that missing required frontmatter raises ValueError."""
```

---

## Completion Checklist

- [ ] `src/ai_employee/actions/action_executor.py` has module-level docstring
- [ ] `ActionExecutor.__init__()` accepts vault_manager and log_writer
- [ ] `execute()` reads approval → moves to In_Progress → executes → moves to Done
- [ ] `execute()` returns True on success, False on any error
- [ ] `execute()` catches errors without crashing
- [ ] `execute()` logs every step via LogWriter
- [ ] On execution error, file stays in /In_Progress (not lost)
- [ ] `_execute_action()` performs dry execution in Bronze tier
- [ ] `_execute_action()` logs `[DRY EXECUTION] Would execute: <action_type>`
- [ ] `_execute_action()` logs proposed_action details if present
- [ ] `_execute_action()` always returns True in Bronze tier
- [ ] `_execute_action()` calls log_action with `dry_run=True`
- [ ] `_execute_action()` is designed as extension point (documented for Silver)
- [ ] `_read_approval()` reads file from /Approved and parses frontmatter
- [ ] `_read_approval()` returns ApprovalRequest instance
- [ ] `_read_approval()` raises VaultError on missing file
- [ ] `_read_approval()` raises ValueError on missing required fields
- [ ] All methods have type hints and Google-style docstrings
- [ ] Uses `logging.getLogger('action_executor')`
- [ ] No print() statements
- [ ] No bare except: (Exception caught specifically in execute for _execute_action)
- [ ] Single quotes throughout
- [ ] `tests/unit/test_action_executor.py` has module docstring
- [ ] Helper functions create realistic approval file content
- [ ] All test methods have docstrings and `-> None` return type
- [ ] 5 test classes with 30+ test methods total
- [ ] Tests verify: full pipeline, error handling, dry execution, _read_approval
- [ ] Tests use conftest fixtures: sample_vault, vault_manager, log_writer
- [ ] All tests pass: `uv run pytest tests/unit/test_action_executor.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/actions/action_executor.py tests/unit/test_action_executor.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/actions/action_executor.py`
- [ ] Git commit: `feat(actions): Bronze tier action executor with dry execution`