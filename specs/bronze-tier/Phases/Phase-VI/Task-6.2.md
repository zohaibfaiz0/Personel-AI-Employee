# Current Task: 6.2 — Integration Tests

## Objective
Write end-to-end integration tests that verify complete workflows through the system. Each test creates a temporary vault, initializes real components (with mocked external services — Gmail API and Claude subprocess), and verifies the complete file flow through the vault state machine. These tests prove the system works as an integrated whole, not just as isolated units.

External services are mocked:
- Claude CLI → mocked subprocess, returns structured response
- Gmail API → not tested here (unit tests cover it)
- Real file operations → use tmp_path, real VaultManager

## Files to Create

### 1. Package Init
**Path:** `tests/integration/__init__.py`
**Action:** Ensure exists (empty file)

### 2. Email Lifecycle Test
**Path:** `tests/integration/test_email_lifecycle.py`
**Action:** Create new file

### 3. File Lifecycle Test
**Path:** `tests/integration/test_file_lifecycle.py`
**Action:** Create new file

### 4. Approval Workflow Test
**Path:** `tests/integration/test_approval_workflow.py`
**Action:** Create new file

---

## Test Architecture

Each integration test follows this pattern:
1. Create a temporary vault via VaultManager
2. Initialize real components (VaultManager, LogWriter, ApprovalHandler, ActionExecutor)
3. Mock only external services (ClaudeInterface.reason_about_task)
4. Execute operations through real component methods
5. Verify files moved through correct folders
6. Verify frontmatter updated at each stage
7. Verify log entries created
8. Verify Dashboard reflects final state

---

## Test File 1: test_email_lifecycle.py

### Scenario: Email from Inbox to Done

```
GIVEN   a sample vault with all components initialized (Claude mocked)
WHEN    a task file is created in /Inbox (simulating gmail_watcher output)
THEN    orchestrator._process_inbox() moves it to /Needs_Action
AND     orchestrator._process_needs_action() creates Plan + Approval in /Plans and /Pending_Approval
AND     simulated human approval (manually move approval to /Approved)
AND     orchestrator._process_approved() executes it through /In_Progress → /Done
AND     all transitions logged in /Logs
AND     Dashboard reflects completion
```

```python
"""Integration test: Email full lifecycle from Inbox to Done."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.actions.approval_handler import ApprovalHandler
from ai_employee.orchestrator.dashboard import DashboardGenerator
from ai_employee.orchestrator.orchestrator import Orchestrator
from ai_employee.reasoning.claude_interface import ClaudeInterface, ReasoningResult
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter
from ai_employee.utils.vault import VaultManager


@pytest.fixture
def integration_vault(tmp_path: Path) -> VaultManager:
    """Create a fully initialized vault for integration testing."""
    vault_path = tmp_path / 'vault'
    vault_path.mkdir()
    vm = VaultManager(vault_path)
    vm.create_structure()
    (vault_path / '.internal').mkdir(exist_ok=True)
    return vm


@pytest.fixture
def integration_log_writer(integration_vault: VaultManager) -> LogWriter:
    """Create a LogWriter for integration testing."""
    return LogWriter(integration_vault.vault_path)


@pytest.fixture
def mock_claude(
    integration_vault: VaultManager,
    integration_log_writer: LogWriter,
) -> MagicMock:
    """Create a mocked ClaudeInterface returning valid ReasoningResult."""
    mock = MagicMock(spec=ClaudeInterface)
    mock.reason_about_task.return_value = ReasoningResult(
        analysis='Email from client requesting invoice for January.',
        priority_assessment='High priority — client deadline approaching.',
        recommended_actions='1. Draft reply with invoice attached.\n2. Send to client.',
        approval_requests=[
            {
                'action_type': 'send_email',
                'description': 'Send reply with January invoice',
                'risk_level': 'medium',
                'reasoning': 'Client explicitly requested invoice.',
            },
        ],
        raw_response='### Analysis\nEmail from client...',
        duration_ms=2500,
        used_fallback=False,
    )
    mock.is_available.return_value = True
    return mock


@pytest.fixture
def integration_components(
    integration_vault: VaultManager,
    integration_log_writer: LogWriter,
    mock_claude: MagicMock,
) -> dict[str, Any]:
    """Create all components for integration testing."""
    approval_handler = ApprovalHandler(
        integration_vault, integration_log_writer,
    )
    action_executor = ActionExecutor(
        integration_vault, integration_log_writer,
    )
    orchestrator = Orchestrator(
        vault_manager=integration_vault,
        log_writer=integration_log_writer,
        claude_interface=mock_claude,
        approval_handler=approval_handler,
        action_executor=action_executor,
        scan_interval=1,
        max_items_per_cycle=10,
    )
    dashboard = DashboardGenerator(
        integration_vault, integration_log_writer,
    )
    return {
        'vault_manager': integration_vault,
        'log_writer': integration_log_writer,
        'claude_interface': mock_claude,
        'approval_handler': approval_handler,
        'action_executor': action_executor,
        'orchestrator': orchestrator,
        'dashboard': dashboard,
    }


def _create_email_task(vault_manager: VaultManager) -> str:
    """Create a realistic email task file in /Inbox.

    Returns:
        Filename of the created task.
    """
    filename = 'EMAIL_abc123_20260107.md'
    metadata: dict[str, Any] = {
        'type': 'email',
        'created': '2026-01-07T10:30:00Z',
        'status': 'pending',
        'priority': 'high',
        'source': 'gmail_watcher',
        'from': 'client@example.com',
        'subject': 'Invoice Request for January',
        'message_id': 'abc123',
    }
    body = (
        '# New Email: Invoice Request for January\n'
        '\n'
        '**From:** client@example.com\n'
        '**Subject:** Invoice Request for January\n'
        '\n'
        '## Content\n'
        '\n'
        'Hi, could you please send the invoice for January?\n'
        '\n'
        '## Suggested Actions\n'
        '\n'
        '- [ ] Analyze email content\n'
        '- [ ] Draft response\n'
    )
    content = generate_frontmatter(metadata, body)
    vault_manager.write_task_file(filename, content, 'Inbox')
    return filename
```

### Test Class

```python
class TestEmailLifecycle:
    """Integration test: complete email lifecycle Inbox → Done."""

    def test_full_email_lifecycle_inbox_to_done(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test the complete email flow from Inbox to Done.

        Steps:
        1. Create email task in /Inbox
        2. Process inbox → file moves to /Needs_Action
        3. Process needs_action → plan + approval created
        4. Simulate human approval (move to /Approved)
        5. Process approved → file moves through /In_Progress → /Done
        6. Verify all transitions logged
        7. Verify dashboard reflects completion
        """

    def test_inbox_to_needs_action(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that inbox processing moves file to Needs_Action."""

    def test_needs_action_creates_plan(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that reasoning creates a plan file in /Plans."""

    def test_needs_action_creates_approval(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that reasoning creates approval request."""

    def test_approval_to_done(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that approved action executes to Done."""

    def test_frontmatter_status_updated_at_each_stage(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that frontmatter status is updated at each transition."""

    def test_logs_created_for_all_transitions(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that log entries exist for every state transition."""

    def test_dashboard_reflects_final_state(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that dashboard shows accurate counts after lifecycle."""
```

---

## Test File 2: test_file_lifecycle.py

### Scenario: File Drop from Inbox to Done

```python
"""Integration test: File drop lifecycle from Inbox to Done."""

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.actions.approval_handler import ApprovalHandler
from ai_employee.orchestrator.orchestrator import Orchestrator
from ai_employee.reasoning.claude_interface import ClaudeInterface, ReasoningResult
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter
from ai_employee.utils.vault import VaultManager
```

Use same fixtures as email lifecycle (copy or import via conftest).

```python
def _create_file_task(vault_manager: VaultManager) -> str:
    """Create a realistic file-drop task in /Inbox.

    Returns:
        Filename of the created task.
    """
    filename = 'FILE_quarterly_report_20260107.md'
    metadata: dict[str, Any] = {
        'type': 'file',
        'created': '2026-01-07T14:22:00Z',
        'status': 'pending',
        'priority': 'medium',
        'source': 'filesystem_watcher',
        'original_name': 'quarterly_report.pdf',
        'original_path': '/Users/me/Drop/quarterly_report.pdf',
        'file_size_bytes': 245760,
        'file_extension': '.pdf',
    }
    body = (
        '# New File: quarterly_report.pdf\n'
        '\n'
        '**File Name:** quarterly_report.pdf\n'
        '**Size:** 240.0 KB\n'
        '\n'
        '## Suggested Actions\n'
        '\n'
        '- [ ] Analyze file content\n'
    )
    content = generate_frontmatter(metadata, body)
    vault_manager.write_task_file(filename, content, 'Inbox')
    return filename


class TestFileLifecycle:
    """Integration test: file drop lifecycle Inbox → Done."""

    def test_full_file_lifecycle_inbox_to_done(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test complete file drop flow from Inbox to Done."""

    def test_file_task_moves_through_pipeline(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that file task traverses all expected folders."""

    def test_file_task_type_preserved(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that task type 'file' is preserved through pipeline."""
```

---

## Test File 3: test_approval_workflow.py

### Scenarios: Approval Expiry and Crash Recovery

```python
"""Integration test: Approval expiry and crash recovery workflows."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.actions.approval_handler import ApprovalHandler
from ai_employee.orchestrator.dashboard import DashboardGenerator
from ai_employee.orchestrator.orchestrator import Orchestrator
from ai_employee.reasoning.claude_interface import ClaudeInterface, ReasoningResult
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter
from ai_employee.utils.vault import VaultManager
```

```python
def _create_expired_approval(vault_manager: VaultManager) -> str:
    """Create an approval request with expired timestamp.

    Returns:
        Filename of the created approval.
    """
    filename = 'APPROVAL_REQUEST_send_email_expired.md'
    expired = (
        datetime.now(UTC) - timedelta(hours=2)
    ).strftime('%Y-%m-%dT%H:%M:%SZ')
    metadata: dict[str, Any] = {
        'action_type': 'send_email',
        'request_id': 'APPROVAL_send_email_expired',
        'created': '2026-01-06T10:00:00Z',
        'expires': expired,
        'status': 'pending',
        'risk_level': 'medium',
        'description': 'Send reply to client',
        'task_file': 'EMAIL_test.md',
    }
    body = '# Approval Request\n\nExpired test.\n'
    content = generate_frontmatter(metadata, body)
    vault_manager.write_task_file(
        filename, content, 'Pending_Approval',
    )
    return filename


def _create_orphaned_in_progress(vault_manager: VaultManager) -> str:
    """Create a file in /In_Progress simulating a crash.

    Returns:
        Filename of the orphaned file.
    """
    filename = 'EMAIL_orphan_20260107.md'
    metadata: dict[str, Any] = {
        'type': 'email',
        'created': '2026-01-07T09:00:00Z',
        'status': 'in_progress',
        'priority': 'high',
        'source': 'gmail_watcher',
        'subject': 'Orphaned task from crash',
    }
    body = '# Orphaned Email\n\nThis was being processed when crash occurred.\n'
    content = generate_frontmatter(metadata, body)
    vault_manager.write_task_file(filename, content, 'In_Progress')
    return filename


class TestApprovalExpiry:
    """Integration test: expired approvals moved to Rejected."""

    def test_expired_approval_moves_to_rejected(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that expired approval is moved to /Rejected."""

    def test_expired_approval_has_rejected_reason(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that rejected file has rejected_reason=expired."""

    def test_non_expired_approval_stays(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that non-expired approval stays in /Pending_Approval."""

    def test_dashboard_no_longer_shows_expired(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that dashboard doesn't show expired approval as pending."""


class TestCrashRecovery:
    """Integration test: recovery of orphaned In_Progress files."""

    def test_orphaned_file_recovered_to_needs_action(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that In_Progress orphan is moved to /Needs_Action."""

    def test_recovery_logged(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that recovery is logged in audit log."""

    def test_recovered_file_can_be_reprocessed(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that recovered file processes normally on next cycle."""


class TestMultipleItemsPipeline:
    """Integration test: multiple items through pipeline simultaneously."""

    def test_multiple_emails_processed_in_one_cycle(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test that multiple inbox items process in a single cycle."""

    def test_dashboard_accurate_after_multiple_items(
        self, integration_components: dict[str, Any],
    ) -> None:
        """Test dashboard counts are accurate after processing."""
```

---

## Shared Integration Conftest (Optional)

If fixtures are shared across integration test files, create:

```python
# tests/integration/conftest.py
"""Shared fixtures for integration tests."""

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from ai_employee.actions.action_executor import ActionExecutor
from ai_employee.actions.approval_handler import ApprovalHandler
from ai_employee.orchestrator.dashboard import DashboardGenerator
from ai_employee.orchestrator.orchestrator import Orchestrator
from ai_employee.reasoning.claude_interface import ClaudeInterface, ReasoningResult
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import VaultManager


@pytest.fixture
def integration_vault(tmp_path: Path) -> VaultManager:
    """Create a fully initialized vault for integration testing."""
    vault_path = tmp_path / 'vault'
    vault_path.mkdir()
    vm = VaultManager(vault_path)
    vm.create_structure()
    (vault_path / '.internal').mkdir(exist_ok=True)
    return vm


@pytest.fixture
def integration_log_writer(integration_vault: VaultManager) -> LogWriter:
    """Create a LogWriter for integration testing."""
    return LogWriter(integration_vault.vault_path)


@pytest.fixture
def mock_claude(
    integration_vault: VaultManager,
    integration_log_writer: LogWriter,
) -> MagicMock:
    """Create a mocked ClaudeInterface."""
    mock = MagicMock(spec=ClaudeInterface)
    mock.reason_about_task.return_value = ReasoningResult(
        analysis='Analysis of the task.',
        priority_assessment='Medium priority.',
        recommended_actions='1. Take action.',
        approval_requests=[
            {
                'action_type': 'send_email',
                'description': 'Send reply',
                'risk_level': 'medium',
                'reasoning': 'Requested by sender.',
            },
        ],
        raw_response='### Analysis\nTest...',
        duration_ms=1500,
        used_fallback=False,
    )
    mock.is_available.return_value = True
    return mock


@pytest.fixture
def integration_components(
    integration_vault: VaultManager,
    integration_log_writer: LogWriter,
    mock_claude: MagicMock,
) -> dict[str, Any]:
    """Create all components for integration testing."""
    approval_handler = ApprovalHandler(
        integration_vault, integration_log_writer,
    )
    action_executor = ActionExecutor(
        integration_vault, integration_log_writer,
    )
    orchestrator = Orchestrator(
        vault_manager=integration_vault,
        log_writer=integration_log_writer,
        claude_interface=mock_claude,
        approval_handler=approval_handler,
        action_executor=action_executor,
        scan_interval=1,
        max_items_per_cycle=10,
    )
    dashboard = DashboardGenerator(
        integration_vault, integration_log_writer,
    )
    return {
        'vault_manager': integration_vault,
        'log_writer': integration_log_writer,
        'claude_interface': mock_claude,
        'approval_handler': approval_handler,
        'action_executor': action_executor,
        'orchestrator': orchestrator,
        'dashboard': dashboard,
    }
```

---

## Completion Checklist

- [ ] `tests/integration/__init__.py` exists
- [ ] `tests/integration/conftest.py` has shared fixtures
- [ ] `tests/integration/test_email_lifecycle.py` created with 8+ tests
- [ ] `tests/integration/test_file_lifecycle.py` created with 3+ tests
- [ ] `tests/integration/test_approval_workflow.py` created with 10+ tests
- [ ] Full email lifecycle: Inbox → Needs_Action → Plans + Pending_Approval → Approved → Done
- [ ] File drop lifecycle: same pipeline with type=file
- [ ] Approval expiry: expired → Rejected with reason
- [ ] Crash recovery: orphaned In_Progress → Needs_Action
- [ ] Multiple items pipeline: concurrent processing in one cycle
- [ ] Dashboard reflects accurate state after each scenario
- [ ] Log entries created for every transition
- [ ] Frontmatter status updated at each stage
- [ ] ClaudeInterface mocked with correct ReasoningResult fields
- [ ] All tests use tmp_path (no side effects)
- [ ] All tests have type hints and docstrings
- [ ] Single quotes throughout
- [ ] No print statements
- [ ] Total: 20+ integration test methods
- [ ] All pass: `python -m pytest tests/integration/ -v`
- [ ] Linting passes
- [ ] Git commit: `test(integration): end-to-end lifecycle tests`