# Current Task: 1.12 — Test Fixtures and Conftest

## Objective
Create shared test fixtures in `conftest.py` and populate the static sample vault directory under `tests/fixtures/sample_vault/`. These fixtures are used by integration tests and any future unit tests that need a pre-built vault, a LogWriter, or a VaultManager. The static sample vault provides deterministic test data that can be copied into `tmp_path` for isolated tests.

This task does NOT create new test classes — it provides infrastructure that later tasks (Phase 2+) will use.

## Files to Create/Modify

### 1. Conftest File
**Path:** `tests/conftest.py`
**Action:** Replace the empty placeholder with full implementation

### 2. Static Sample Vault Files
**Path:** `tests/fixtures/sample_vault/`
**Action:** Create directory structure with template files and one sample email

---

## Dependencies

```python
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import VaultManager, FOLDER_NAMES
```

Reference file locations:
- `specs/bronze-tier/breakdown/refs/exceptions.py`
- `specs/bronze-tier/breakdown/refs/vault.py`
- `specs/bronze-tier/breakdown/refs/logging_config.py`
- `specs/bronze-tier/breakdown/refs/task.py`
- `specs/bronze-tier/breakdown/refs/markdown.py`

---

## Conftest Architecture

The conftest.py provides these fixtures at the `tests/` level (available to ALL tests):

```
tests/conftest.py
├── vault_path        — tmp_path-based vault root (session-independent)
├── sample_vault      — full vault structure with all folders + template files
├── vault_manager     — VaultManager instance pointing at sample_vault
├── log_writer        — LogWriter instance pointing at sample_vault
├── sample_email_file — creates a test email file in Needs_Action
├── dry_run_env       — sets DRY_RUN=true in environment
├── live_mode_env     — sets DRY_RUN=false in environment  
├── mock_gmail_service — MagicMock for Gmail API service object
```

---

## Fixtures to Implement

### 1. sample_vault

```python
@pytest.fixture
def sample_vault(tmp_path: Path) -> Path:
    """Create a complete vault structure with template files.

    Creates all 10 state folders, Inbox/attachments/, .internal/,
    and populates Config/ with template handbook and goals files.
    Also creates Dashboard.md and SYSTEM_HEALTH.md templates.

    Args:
        tmp_path: Pytest temporary directory.

    Returns:
        Path to the vault root directory.
    """
```

**Behavior:**
- Create a `vault` subdirectory under `tmp_path`
- Create all folders from `FOLDER_NAMES`
- Create `Inbox/attachments/`
- Create `.internal/`
- Write `Dashboard.md` with basic template content
- Write `SYSTEM_HEALTH.md` with basic template content
- Write `Config/Company_Handbook.md` with test content
- Write `Config/Business_Goals.md` with test content
- Return the vault root path

**Template content for fixtures should be MINIMAL (not full templates from setup_vault):**
```python
# Dashboard.md
'# Dashboard\n\n> Last updated: never\n'

# SYSTEM_HEALTH.md
'# System Health\n\n> Last checked: never\n'

# Company_Handbook.md
'# Company Handbook\n\n## 1. Company Identity\n\n- **Company Name:** Test Corp\n'

# Business_Goals.md
'# Business Goals\n\n## Revenue Targets\n\n- **Monthly Target:** $10000\n'
```

---

### 2. vault_manager

```python
@pytest.fixture
def vault_manager(sample_vault: Path) -> VaultManager:
    """Create a VaultManager instance with a pre-built vault.

    Uses the sample_vault fixture as the vault root. No LogWriter
    is attached (to keep tests simple and fast).

    Args:
        sample_vault: Path to the vault root from sample_vault fixture.

    Returns:
        Configured VaultManager instance.
    """
```

**Behavior:**
- Create `VaultManager(vault_path=sample_vault)` with no log_writer
- Return the instance

---

### 3. log_writer

```python
@pytest.fixture
def log_writer(sample_vault: Path) -> LogWriter:
    """Create a LogWriter instance pointing at the sample vault.

    Args:
        sample_vault: Path to the vault root from sample_vault fixture.

    Returns:
        Configured LogWriter instance.
    """
```

**Behavior:**
- Create `LogWriter(vault_path=sample_vault)`
- Return the instance

---

### 4. vault_manager_with_logging

```python
@pytest.fixture
def vault_manager_with_logging(
    sample_vault: Path,
    log_writer: LogWriter,
) -> VaultManager:
    """Create a VaultManager with an attached LogWriter.

    Useful for tests that need to verify logging behavior.

    Args:
        sample_vault: Path to the vault root.
        log_writer: LogWriter instance.

    Returns:
        VaultManager with logging enabled.
    """
```

**Behavior:**
- Create `VaultManager(vault_path=sample_vault, log_writer=log_writer)`
- Return the instance

---

### 5. sample_email_file

```python
@pytest.fixture
def sample_email_file(sample_vault: Path) -> Path:
    """Create a sample email task file in Needs_Action folder.

    Creates a realistic email task file with proper frontmatter
    that can be used in integration tests.

    Args:
        sample_vault: Path to the vault root.

    Returns:
        Path to the created email file.
    """
```

**Behavior:**
- Create file `Needs_Action/EMAIL_test001.md` with this content:

```python
metadata = {
    'type': 'email',
    'created': '2026-01-07T10:30:00Z',
    'status': 'needs_action',
    'priority': 'high',
    'source': 'gmail_watcher',
    'subject': 'Invoice Request for January',
    'message_id': 'test001',
}
body = (
    '# New Email: Invoice Request for January\n'
    '\n'
    '**From:** client@example.com\n'
    '**Subject:** Invoice Request for January\n'
    '**Received:** 2026-01-07T10:30:00Z\n'
    '\n'
    '## Content\n'
    '\n'
    'Please send the January invoice at your earliest convenience.\n'
    '\n'
    '## Suggested Actions\n'
    '\n'
    '- [ ] Analyze email content and intent\n'
    '- [ ] Draft appropriate response\n'
    '- [ ] Determine if any follow-up tasks are needed\n'
)
content = generate_frontmatter(metadata, body)
```

- Write to `sample_vault / 'Needs_Action' / 'EMAIL_test001.md'`
- Return the file path

---

### 6. sample_file_task

```python
@pytest.fixture
def sample_file_task(sample_vault: Path) -> Path:
    """Create a sample file drop task in Inbox folder.

    Args:
        sample_vault: Path to the vault root.

    Returns:
        Path to the created file task.
    """
```

**Behavior:**
- Create file `Inbox/FILE_report_20260107.md` with frontmatter:

```python
metadata = {
    'type': 'file',
    'created': '2026-01-07T14:22:00Z',
    'status': 'pending',
    'priority': 'medium',
    'source': 'filesystem_watcher',
    'subject': 'New File: quarterly_report.pdf',
}
body = (
    '# New File: quarterly_report.pdf\n'
    '\n'
    '**File Name:** quarterly_report.pdf\n'
    '**Size:** 240.0 KB\n'
    '**Type:** PDF Document (.pdf)\n'
)
```

- Return the file path

---

### 7. dry_run_env

```python
@pytest.fixture
def dry_run_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set DRY_RUN=true in environment for the duration of the test.

    Args:
        monkeypatch: Pytest monkeypatch fixture.
    """
```

**Behavior:**
- `monkeypatch.setenv('DRY_RUN', 'true')`

---

### 8. live_mode_env

```python
@pytest.fixture
def live_mode_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set DRY_RUN=false in environment for the duration of the test.

    Args:
        monkeypatch: Pytest monkeypatch fixture.
    """
```

**Behavior:**
- `monkeypatch.setenv('DRY_RUN', 'false')`

---

### 9. mock_gmail_service

```python
@pytest.fixture
def mock_gmail_service() -> MagicMock:
    """Create a MagicMock for the Gmail API service object.

    Provides a pre-configured mock that mimics the structure of
    the Gmail API client for use in Gmail watcher tests.

    Returns:
        MagicMock configured as a Gmail service.
    """
```

**Behavior:**
- Create a `MagicMock()` instance
- Configure it to have the chain: `service.users().messages().list().execute()`
- Configure it to have the chain: `service.users().messages().get().execute()`
- Return the mock

The mock should support the typical Gmail API call pattern:
```python
# This pattern should work with the mock:
service.users().messages().list(userId='me', q='is:unread').execute()
service.users().messages().get(userId='me', id='msg_id', format='full').execute()
```

---

### 10. make_task_content (helper fixture/function)

```python
@pytest.fixture
def make_task_content() -> Any:
    """Provide a factory function for creating task file content.

    Returns a callable that generates Markdown content with
    valid frontmatter for testing.

    Returns:
        Callable that accepts optional overrides and returns content string.

    Example:
        >>> content = make_task_content(priority='critical', type='email')
    """
```

**Behavior:**
- Return an inner function that creates task content:

```python
def _make(
    task_type: str = 'email',
    status: str = 'pending',
    priority: str = 'medium',
    source: str = 'test',
    subject: str = 'Test Task',
    **extra: Any,
) -> str:
    metadata: dict[str, Any] = {
        'type': task_type,
        'created': '2026-01-07T10:30:00Z',
        'status': status,
        'priority': priority,
        'source': source,
        'subject': subject,
        **extra,
    }
    return generate_frontmatter(metadata, f'# {subject}\n\nTest content.\n')
return _make
```

---

## Static Sample Vault Files

Create these files under `tests/fixtures/sample_vault/`:

### Directory Structure

```
tests/fixtures/sample_vault/
├── Dashboard.md
├── SYSTEM_HEALTH.md
├── Inbox/
│   ├── .gitkeep
│   └── attachments/
│       └── .gitkeep
├── Needs_Action/
│   ├── .gitkeep
│   └── EMAIL_test001.md
├── Plans/
│   └── .gitkeep
├── Pending_Approval/
│   └── .gitkeep
├── Approved/
│   └── .gitkeep
├── In_Progress/
│   └── .gitkeep
├── Done/
│   └── .gitkeep
├── Rejected/
│   └── .gitkeep
├── Logs/
│   └── .gitkeep
└── Config/
    ├── Company_Handbook.md
    └── Business_Goals.md
```

### File: `tests/fixtures/sample_vault/Dashboard.md`

```markdown
# 📊 AI Employee Dashboard

> Last updated: never

## System Status

| Component | Status | Details |
|-----------|--------|---------|
| Gmail Watcher | ⚪ Not Started | - |
| File Watcher | ⚪ Not Started | - |
| Orchestrator | ⚪ Not Started | - |
| Watchdog | ⚪ Not Started | - |

## Quick Stats

| Metric | Count |
|--------|-------|
| Inbox | 0 |
| Needs Action | 1 |
| Pending Approval | 0 |
| In Progress | 0 |
| Done (Today) | 0 |
```

### File: `tests/fixtures/sample_vault/SYSTEM_HEALTH.md`

```markdown
# System Health

> Last checked: never

| Component | Status | PID | Last Seen | Restarts (10m) |
|-----------|--------|-----|-----------|----------------|
| Gmail Watcher | ⚪ Not Started | - | never | 0 |
| File Watcher | ⚪ Not Started | - | never | 0 |
| Orchestrator | ⚪ Not Started | - | never | 0 |
| Watchdog | ⚪ Not Started | - | never | 0 |

## Recent Events

- System not yet started
```

### File: `tests/fixtures/sample_vault/Config/Company_Handbook.md`

```markdown
# Company Handbook

## 1. Company Identity

- **Company Name:** Test Corp
- **Industry:** Technology
- **Size:** 10 employees

## 2. Communication Style

- **Tone:** Professional
- **Language:** English

## 3. Key Contacts

| Name | Email | Role |
|------|-------|------|
| Alice | alice@testcorp.com | CEO |
| Bob | bob@testcorp.com | CTO |

## 4. Business Rules

- Never send emails without approval
- Flag invoices over $1000 as high priority

## 5. Priorities

1. Customer satisfaction
2. Revenue growth

## 6. Sensitive Topics

- Financial decisions over $5000
- Legal matters

## 7. Regular Tasks

| Task | Frequency | Details |
|------|-----------|---------|
| Weekly report | Weekly | Summary of activities |
```

### File: `tests/fixtures/sample_vault/Config/Business_Goals.md`

```markdown
# Business Goals

## Revenue Targets

- **Monthly Target:** $50000
- **Quarterly Target:** $150000

## Key Metrics

| Metric | Current | Target |
|--------|---------|--------|
| MRR | $45000 | $50000 |
| Churn | 2% | 1% |

## Active Projects

### Project 1: Website Redesign

- **Status:** In Progress
- **Deadline:** 2026-03-01
- **Priority:** High
```

### File: `tests/fixtures/sample_vault/Needs_Action/EMAIL_test001.md`

```markdown
---
type: email
created: '2026-01-07T10:30:00Z'
status: needs_action
priority: high
source: gmail_watcher
subject: Invoice Request for January
message_id: test001
---
# New Email: Invoice Request for January

**From:** client@example.com
**Subject:** Invoice Request for January
**Received:** 2026-01-07T10:30:00Z

## Content

Please send the January invoice at your earliest convenience.

## Suggested Actions

- [ ] Analyze email content and intent
- [ ] Draft appropriate response
- [ ] Determine if any follow-up tasks are needed
```

---

## Conftest Module Structure

```python
"""Shared test fixtures for the AI Employee project.

This module provides pytest fixtures available to all tests (unit and
integration). Fixtures create isolated temporary vault structures,
pre-configured components, and mock objects for testing.

Fixtures:
    sample_vault: Complete vault structure in tmp_path
    vault_manager: VaultManager instance with sample vault
    log_writer: LogWriter instance with sample vault
    vault_manager_with_logging: VaultManager with attached LogWriter
    sample_email_file: Sample email task in Needs_Action
    sample_file_task: Sample file task in Inbox
    dry_run_env: Sets DRY_RUN=true
    live_mode_env: Sets DRY_RUN=false
    mock_gmail_service: MagicMock for Gmail API
    make_task_content: Factory for creating task file content
"""

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import FOLDER_NAMES, VaultManager


@pytest.fixture
def sample_vault(tmp_path: Path) -> Path:
    ...


@pytest.fixture
def vault_manager(sample_vault: Path) -> VaultManager:
    ...


@pytest.fixture
def log_writer(sample_vault: Path) -> LogWriter:
    ...


@pytest.fixture
def vault_manager_with_logging(
    sample_vault: Path,
    log_writer: LogWriter,
) -> VaultManager:
    ...


@pytest.fixture
def sample_email_file(sample_vault: Path) -> Path:
    ...


@pytest.fixture
def sample_file_task(sample_vault: Path) -> Path:
    ...


@pytest.fixture
def dry_run_env(monkeypatch: pytest.MonkeyPatch) -> None:
    ...


@pytest.fixture
def live_mode_env(monkeypatch: pytest.MonkeyPatch) -> None:
    ...


@pytest.fixture
def mock_gmail_service() -> MagicMock:
    ...


@pytest.fixture
def make_task_content() -> Any:
    ...
```

---

## Verification Tests

Since this task creates FIXTURES (not application code), the verification is different. We need to verify:
1. All fixtures work (can be used in tests)
2. All previously passing tests STILL pass
3. Static sample vault files are well-formed

Create a SMALL verification test file:

### tests/unit/test_conftest_fixtures.py

```python
"""Verification tests for shared conftest fixtures.

These tests verify that all fixtures provided by conftest.py
work correctly and produce valid objects/structures.
"""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import FOLDER_NAMES, VaultManager


class TestSampleVaultFixture:
    """Tests for sample_vault fixture."""

    def test_creates_all_state_folders(self, sample_vault: Path) -> None:
        """Test that all FOLDER_NAMES folders exist."""

    def test_creates_attachments_dir(self, sample_vault: Path) -> None:
        """Test that Inbox/attachments/ exists."""

    def test_creates_internal_dir(self, sample_vault: Path) -> None:
        """Test that .internal/ exists."""

    def test_creates_dashboard(self, sample_vault: Path) -> None:
        """Test that Dashboard.md exists."""

    def test_creates_system_health(self, sample_vault: Path) -> None:
        """Test that SYSTEM_HEALTH.md exists."""

    def test_creates_company_handbook(self, sample_vault: Path) -> None:
        """Test that Config/Company_Handbook.md exists."""

    def test_creates_business_goals(self, sample_vault: Path) -> None:
        """Test that Config/Business_Goals.md exists."""


class TestVaultManagerFixture:
    """Tests for vault_manager fixture."""

    def test_is_vault_manager_instance(self, vault_manager: VaultManager) -> None:
        """Test that fixture returns a VaultManager."""

    def test_vault_path_is_set(self, vault_manager: VaultManager) -> None:
        """Test that vault_path points to a real directory."""

    def test_structure_is_valid(self, vault_manager: VaultManager) -> None:
        """Test that vault structure passes validation."""


class TestLogWriterFixture:
    """Tests for log_writer fixture."""

    def test_is_log_writer_instance(self, log_writer: LogWriter) -> None:
        """Test that fixture returns a LogWriter."""

    def test_can_write_entry(self, log_writer: LogWriter) -> None:
        """Test that log_writer can write a log entry."""


class TestSampleEmailFileFixture:
    """Tests for sample_email_file fixture."""

    def test_file_exists(self, sample_email_file: Path) -> None:
        """Test that the email file is created."""

    def test_file_in_needs_action(self, sample_email_file: Path) -> None:
        """Test that file is in Needs_Action folder."""

    def test_has_valid_frontmatter(self, sample_email_file: Path) -> None:
        """Test that file has parseable frontmatter."""

    def test_frontmatter_has_required_fields(self, sample_email_file: Path) -> None:
        """Test that frontmatter contains type, status, priority, source."""


class TestSampleFileTaskFixture:
    """Tests for sample_file_task fixture."""

    def test_file_exists(self, sample_file_task: Path) -> None:
        """Test that the file task is created."""

    def test_file_in_inbox(self, sample_file_task: Path) -> None:
        """Test that file is in Inbox folder."""


class TestDryRunEnvFixture:
    """Tests for dry_run_env fixture."""

    def test_dry_run_is_set(
        self, dry_run_env: None, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that DRY_RUN env var is set to true."""


class TestLiveModeEnvFixture:
    """Tests for live_mode_env fixture."""

    def test_live_mode_is_set(
        self, live_mode_env: None, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that DRY_RUN env var is set to false."""


class TestMockGmailServiceFixture:
    """Tests for mock_gmail_service fixture."""

    def test_is_magic_mock(self, mock_gmail_service: MagicMock) -> None:
        """Test that fixture returns a MagicMock."""

    def test_supports_users_messages_list_chain(
        self, mock_gmail_service: MagicMock,
    ) -> None:
        """Test that mock supports users().messages().list().execute() chain."""

    def test_supports_users_messages_get_chain(
        self, mock_gmail_service: MagicMock,
    ) -> None:
        """Test that mock supports users().messages().get().execute() chain."""


class TestMakeTaskContentFixture:
    """Tests for make_task_content fixture."""

    def test_returns_callable(self, make_task_content: Any) -> None:
        """Test that fixture returns a callable."""

    def test_produces_valid_content(self, make_task_content: Any) -> None:
        """Test that callable produces parseable Markdown content."""

    def test_accepts_overrides(self, make_task_content: Any) -> None:
        """Test that callable accepts keyword argument overrides."""

    def test_default_values(self, make_task_content: Any) -> None:
        """Test that default values are sensible."""
```

---

## Completion Checklist

- [ ] `tests/conftest.py` has module-level docstring
- [ ] `sample_vault` fixture creates all 10 folders + attachments + .internal
- [ ] `sample_vault` fixture creates Dashboard.md, SYSTEM_HEALTH.md, handbook, goals
- [ ] `vault_manager` fixture returns working VaultManager instance
- [ ] `log_writer` fixture returns working LogWriter instance
- [ ] `vault_manager_with_logging` fixture combines both
- [ ] `sample_email_file` fixture creates valid email in Needs_Action
- [ ] `sample_file_task` fixture creates valid file task in Inbox
- [ ] `dry_run_env` fixture sets DRY_RUN=true
- [ ] `live_mode_env` fixture sets DRY_RUN=false
- [ ] `mock_gmail_service` fixture returns usable MagicMock
- [ ] `make_task_content` fixture returns factory callable
- [ ] Static `tests/fixtures/sample_vault/` directory populated with all files
- [ ] Static sample vault has .gitkeep in empty folders
- [ ] Static EMAIL_test001.md has valid frontmatter
- [ ] `tests/unit/test_conftest_fixtures.py` created to verify fixtures
- [ ] All fixture verification tests pass
- [ ] ALL previously passing tests still pass
- [ ] All type hints on all fixtures and test methods
- [ ] Google-style docstrings on all fixtures
- [ ] No print() statements
- [ ] Single quotes throughout
- [ ] Git commit: `test(fixtures): shared test fixtures and sample vault`