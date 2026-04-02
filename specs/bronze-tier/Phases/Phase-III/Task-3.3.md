# Current Task: 3.3 — Approval Handler

## Objective
Build the module that creates properly formatted approval request files in `/Pending_Approval`. When Claude analyzes a task and recommends actions that need human sign-off, the ApprovalHandler creates a Markdown file for each action. The human reviews these files in Obsidian and approves (moves to `/Approved`) or rejects (moves to `/Rejected`). Unacted requests expire after 24 hours.

## Files to Create

### 1. Implementation File
**Path:** `src/ai_employee/actions/approval_handler.py`
**Action:** Create new file

### 2. Test File
**Path:** `tests/unit/test_approval_handler.py`
**Action:** Create new file

---

## Dependencies

```python
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from ai_employee.models.approval import ApprovalRequest
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.security import sanitize_filename
from ai_employee.utils.vault import VaultManager
```

---

## Architecture Overview

```
ApprovalHandler
├── __init__()                    — Accepts VaultManager, LogWriter
├── create_approval_request()    — Full pipeline: build model → generate content → write file → log
├── _create_approval_body()      — Generates Markdown body with action details + instructions
├── _generate_filename()         — Builds APPROVAL_REQUEST_<type>_<id>_<date>.md
├── _generate_request_id()       — Builds unique request ID string
└── _calculate_expiry()          — Returns created + 24 hours as ISO-8601 string
```

---

## ApprovalHandler Class

```python
class ApprovalHandler:
    """Creates approval request files for actions requiring human sign-off.

    When Claude recommends an action that needs approval, this handler
    creates a properly formatted Markdown file in /Pending_Approval.
    The file contains all details the human needs to make a decision,
    along with clear instructions for approving or rejecting.

    Approval Lifecycle:
        Created → /Pending_Approval → /Approved (human moves) → executed
                                    → /Rejected (human moves or expired)

    Expiry:
        Requests expire 24 hours after creation. The orchestrator
        automatically moves expired requests to /Rejected.

    Attributes:
        _vault_manager: VaultManager for file operations.
        _log_writer: LogWriter for audit logging.

    Example:
        >>> handler = ApprovalHandler(vault_manager, log_writer)
        >>> path = handler.create_approval_request(
        ...     action_type='send_email',
        ...     task_file='EMAIL_abc123_20260107.md',
        ...     plan_file='PLAN_abc123_20260107.md',
        ...     details={
        ...         'to': 'client@example.com',
        ...         'subject': 'Re: Invoice Request',
        ...         'body_preview': 'Please find attached...',
        ...     },
        ...     description='Send reply to client with invoice',
        ...     risk_level='medium',
        ...     reasoning='Client explicitly requested the invoice.',
        ... )
    """
```

### Constructor

```python
def __init__(
    self,
    vault_manager: VaultManager,
    log_writer: LogWriter,
) -> None:
    """Initialize the ApprovalHandler.

    Args:
        vault_manager: VaultManager instance for file operations.
        log_writer: LogWriter instance for audit logging.
    """
```

**Behavior:**
- Store both parameters as private attributes
- Create logger: `self._logger = logging.getLogger('approval_handler')`

---

### create_approval_request()

```python
def create_approval_request(
    self,
    action_type: str,
    task_file: str,
    plan_file: str | None = None,
    details: dict[str, Any] | None = None,
    description: str = '',
    risk_level: str = 'medium',
    reasoning: str = '',
) -> Path:
    """Create an approval request file in /Pending_Approval.

    Builds an ApprovalRequest model, generates the Markdown content,
    writes the file to the vault, and logs the creation.

    Args:
        action_type: Type of action being requested (e.g., 'send_email',
            'create_file'). Must be a valid ApprovalRequest action type.
        task_file: Filename of the original task that triggered this
            request (e.g., 'EMAIL_abc123_20260107.md').
        plan_file: Filename of the plan file, if any.
        details: Dictionary of action-specific parameters (e.g.,
            email recipient, subject, body preview).
        description: Human-readable description of the proposed action.
        risk_level: Assessed risk level ('low', 'medium', 'high', 'critical').
        reasoning: Claude's reasoning for recommending this action.

    Returns:
        Path to the created approval request file.

    Example:
        >>> path = handler.create_approval_request(
        ...     action_type='send_email',
        ...     task_file='EMAIL_abc123.md',
        ...     description='Reply to client',
        ...     risk_level='medium',
        ...     reasoning='Client needs a response.',
        ... )
        >>> path.name
        'APPROVAL_REQUEST_send_email_..._20260107.md'
    """
```

**Behavior:**
1. Generate timestamps:
   ```python
   now = datetime.now(timezone.utc)
   created = now.strftime('%Y-%m-%dT%H:%M:%SZ')
   expires = self._calculate_expiry(now)
   ```
2. Generate request ID: `request_id = self._generate_request_id(action_type, task_file)`
3. Generate filename: `filename = self._generate_filename(action_type, request_id)`
4. Create `ApprovalRequest` model instance:
   ```python
   approval = ApprovalRequest(
       action_type=action_type,
       request_id=request_id,
       created=created,
       expires=expires,
       status='pending',
       risk_level=risk_level,
       description=description,
       task_file=task_file,
       plan_file=plan_file,
       reasoning=reasoning,
       proposed_action=details,
   )
   ```
5. Validate the model: `errors = approval.validate()`
   - If errors, log warning but continue (don't block on validation)
6. Convert to frontmatter dict: `metadata = approval.to_frontmatter()`
7. Generate body: `body = self._create_approval_body(action_type, description, details, risk_level, reasoning, expires, task_file, plan_file)`
8. Generate full content: `content = generate_frontmatter(metadata, body)`
9. Write file: `filepath = self._vault_manager.write_task_file(filename, content, 'Pending_Approval')`
10. Log the creation:
    ```python
    self._log_writer.log_action(
        component='approval_handler',
        action='create_approval_request',
        result='success',
        output_data={
            'file': filename,
            'action_type': action_type,
            'risk_level': risk_level,
            'task_file': task_file,
        },
    )
    ```
11. Return filepath

---

### _create_approval_body()

```python
def _create_approval_body(
    self,
    action_type: str,
    description: str,
    details: dict[str, Any] | None,
    risk_level: str,
    reasoning: str,
    expires: str,
    task_file: str,
    plan_file: str | None,
) -> str:
    """Generate the Markdown body for an approval request file.

    Creates a human-readable body with all the information needed
    to make an approval decision, plus clear instructions.

    Args:
        action_type: Type of action being requested.
        description: Human-readable action description.
        details: Action-specific parameters dict.
        risk_level: Risk assessment level.
        reasoning: Claude's reasoning for the recommendation.
        expires: ISO-8601 expiry timestamp.
        task_file: Original task filename.
        plan_file: Plan filename, if any.

    Returns:
        Markdown body string.
    """
```

**Behavior — generate this body structure:**
```python
lines: list[str] = []
lines.append(f'# Approval Request: {action_type.replace("_", " ").title()}')
lines.append('')
lines.append('## Proposed Action')
lines.append('')
lines.append(description if description else 'No description provided.')
lines.append('')

if details:
    lines.append('## Details')
    lines.append('')
    for key, value in details.items():
        display_key = key.replace('_', ' ').title()
        lines.append(f'- **{display_key}:** {value}')
    lines.append('')

lines.append('## Risk Assessment')
lines.append('')
lines.append(f'- **Risk Level:** {risk_level}')
lines.append('')

if reasoning:
    lines.append("## Claude's Reasoning")
    lines.append('')
    lines.append(reasoning)
    lines.append('')

lines.append('## Source')
lines.append('')
lines.append(f'- **Task File:** {task_file}')
if plan_file:
    lines.append(f'- **Plan File:** {plan_file}')
lines.append('')

lines.append('## Instructions')
lines.append('')
lines.append('- ✅ To **approve**: Move this file to the `/Approved` folder')
lines.append('- ❌ To **reject**: Move this file to the `/Rejected` folder')
lines.append(f'- ⏰ This request **expires** at {expires} (24 hours from creation)')
lines.append('')

return '\n'.join(lines)
```

---

### _generate_filename()

```python
def _generate_filename(self, action_type: str, request_id: str) -> str:
    """Generate the filename for an approval request file.

    Args:
        action_type: Type of action.
        request_id: Unique request ID.

    Returns:
        Filename string following the pattern:
        APPROVAL_REQUEST_<action_type>_<date>.md

    Example:
        >>> handler._generate_filename('send_email', 'APPROVAL_send_email_abc123_20260107')
        'APPROVAL_REQUEST_send_email_20260107T103500Z.md'
    """
```

**Behavior:**
- Generate timestamp: `datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')`
- Sanitize action_type: `sanitized_type = sanitize_filename(action_type)`
- Build: `f'APPROVAL_REQUEST_{sanitized_type}_{timestamp}.md'`
- Return the filename

---

### _generate_request_id()

```python
def _generate_request_id(self, action_type: str, task_file: str) -> str:
    """Generate a unique request ID for an approval request.

    Args:
        action_type: Type of action.
        task_file: Original task filename.

    Returns:
        Request ID string.

    Example:
        >>> handler._generate_request_id('send_email', 'EMAIL_abc123_20260107.md')
        'APPROVAL_send_email_EMAIL_abc123_20260107_...'
    """
```

**Behavior:**
- Extract task stem: `task_stem = Path(task_file).stem`
- Generate timestamp: `timestamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')`
- Build: `f'APPROVAL_{action_type}_{task_stem}_{timestamp}'`
- Return the ID

---

### _calculate_expiry()

```python
def _calculate_expiry(self, created: datetime) -> str:
    """Calculate the expiry timestamp (created + 24 hours).

    Args:
        created: Creation datetime (timezone-aware UTC).

    Returns:
        ISO-8601 expiry timestamp string.

    Example:
        >>> from datetime import datetime, timezone
        >>> created = datetime(2026, 1, 7, 10, 35, 0, tzinfo=timezone.utc)
        >>> handler._calculate_expiry(created)
        '2026-01-08T10:35:00Z'
    """
```

**Behavior:**
- `expiry = created + timedelta(hours=24)`
- Return `expiry.strftime('%Y-%m-%dT%H:%M:%SZ')`

---

## Module Structure

```python
"""Approval handler for creating approval request files.

This module provides the ApprovalHandler class that creates
properly formatted approval request files in /Pending_Approval.
Each file contains all details needed for a human to make an
approval decision, plus clear instructions for approving or
rejecting the proposed action.

Approval Lifecycle:
    Claude recommends action → ApprovalHandler creates request file
    → File appears in /Pending_Approval in Obsidian
    → Human reviews and moves to /Approved or /Rejected
    → Orchestrator detects and acts accordingly
    → Unacted requests expire after 24 hours → /Rejected

File Format:
    APPROVAL_REQUEST_<action_type>_<timestamp>.md
    
    Frontmatter fields from ApprovalRequest model.
    Body with: Proposed Action, Details, Risk Assessment,
    Claude's Reasoning, Source, Instructions.

Usage:
    >>> from ai_employee.actions.approval_handler import ApprovalHandler
    >>>
    >>> handler = ApprovalHandler(vault_manager, log_writer)
    >>> path = handler.create_approval_request(
    ...     action_type='send_email',
    ...     task_file='EMAIL_abc123.md',
    ...     description='Reply to client with invoice',
    ...     risk_level='medium',
    ...     reasoning='Client requested invoice.',
    ... )
"""

import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from ai_employee.models.approval import ApprovalRequest
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.security import sanitize_filename
from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


class ApprovalHandler:
    """Creates approval request files for actions requiring human sign-off."""

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None: ...

    def create_approval_request(
        self,
        action_type: str,
        task_file: str,
        plan_file: str | None = None,
        details: dict[str, Any] | None = None,
        description: str = '',
        risk_level: str = 'medium',
        reasoning: str = '',
    ) -> Path: ...

    def _create_approval_body(
        self,
        action_type: str,
        description: str,
        details: dict[str, Any] | None,
        risk_level: str,
        reasoning: str,
        expires: str,
        task_file: str,
        plan_file: str | None,
    ) -> str: ...

    def _generate_filename(self, action_type: str, request_id: str) -> str: ...

    def _generate_request_id(self, action_type: str, task_file: str) -> str: ...

    def _calculate_expiry(self, created: datetime) -> str: ...
```

---

## Tests to Implement

### tests/unit/test_approval_handler.py

```python
"""Tests for ApprovalHandler module."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from ai_employee.actions.approval_handler import ApprovalHandler
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import parse_frontmatter
from ai_employee.utils.vault import VaultManager
```

### Test Fixtures

```python
@pytest.fixture
def approval_handler(
    vault_manager: VaultManager,
    log_writer: LogWriter,
) -> ApprovalHandler:
    """Create an ApprovalHandler for testing."""
    return ApprovalHandler(
        vault_manager=vault_manager,
        log_writer=log_writer,
    )
```

### Test Classes and Methods

```python
class TestApprovalHandlerInit:
    """Tests for ApprovalHandler initialization."""

    def test_stores_vault_manager(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that vault_manager is stored."""

    def test_stores_log_writer(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that log_writer is stored."""


class TestCreateApprovalRequest:
    """Tests for create_approval_request method."""

    def test_creates_file_in_pending_approval(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that file is created in Pending_Approval folder."""

    def test_returns_path(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that a Path is returned."""

    def test_file_exists(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that the created file exists on disk."""

    def test_valid_frontmatter(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that file has parseable YAML frontmatter."""

    def test_frontmatter_has_action_type(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that frontmatter includes action_type."""

    def test_frontmatter_has_request_id(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that frontmatter includes request_id."""

    def test_frontmatter_has_created(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that frontmatter includes created timestamp."""

    def test_frontmatter_has_expires(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that frontmatter includes expires timestamp."""

    def test_frontmatter_has_status_pending(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that frontmatter status is 'pending'."""

    def test_frontmatter_has_risk_level(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that frontmatter includes risk_level."""

    def test_frontmatter_has_task_file(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that frontmatter includes task_file reference."""

    def test_frontmatter_includes_plan_file_when_provided(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that plan_file is in frontmatter when provided."""

    def test_frontmatter_excludes_plan_file_when_none(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that plan_file is excluded from frontmatter when None."""

    def test_frontmatter_includes_proposed_action_when_provided(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that proposed_action dict is in frontmatter."""

    def test_expiry_is_24h_from_creation(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that expires is approximately 24 hours after created."""

    def test_logs_creation(
        self, approval_handler: ApprovalHandler, log_writer: LogWriter,
        sample_vault: Path,
    ) -> None:
        """Test that creation is logged via LogWriter."""

    def test_with_all_optional_params(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test creation with all optional parameters filled."""

    def test_with_minimal_params(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test creation with only required parameters."""


class TestCreateApprovalBody:
    """Tests for _create_approval_body method."""

    def test_includes_action_heading(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that body has # Approval Request: heading."""

    def test_includes_proposed_action(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that body includes ## Proposed Action section."""

    def test_includes_description(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that body includes the description text."""

    def test_includes_details_when_provided(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that details dict items are rendered."""

    def test_excludes_details_when_none(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that ## Details section is absent when no details."""

    def test_includes_risk_assessment(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that body includes ## Risk Assessment section."""

    def test_includes_reasoning_when_provided(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that Claude's reasoning is included when provided."""

    def test_excludes_reasoning_when_empty(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that reasoning section is absent when empty."""

    def test_includes_source_task_file(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that source section includes task_file."""

    def test_includes_source_plan_file(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that source section includes plan_file when provided."""

    def test_includes_approve_instructions(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that body has approval instructions with ✅."""

    def test_includes_reject_instructions(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that body has rejection instructions with ❌."""

    def test_includes_expiry_notice(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that body mentions expiry with ⏰."""

    def test_detail_keys_formatted_as_title(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that detail keys have underscores replaced and are title-cased."""


class TestGenerateFilename:
    """Tests for _generate_filename method."""

    def test_starts_with_approval_request(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that filename starts with APPROVAL_REQUEST_."""

    def test_includes_action_type(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that action type is in the filename."""

    def test_ends_with_md(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that filename ends with .md."""

    def test_sanitized_action_type(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that action type is sanitized in filename."""

    def test_includes_timestamp(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that filename includes a timestamp component."""


class TestGenerateRequestId:
    """Tests for _generate_request_id method."""

    def test_starts_with_approval(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that ID starts with APPROVAL_."""

    def test_includes_action_type(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that action type is in the ID."""

    def test_includes_task_stem(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that task file stem is in the ID."""

    def test_includes_timestamp(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that ID includes a timestamp."""


class TestCalculateExpiry:
    """Tests for _calculate_expiry method."""

    def test_is_24_hours_after_created(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that expiry is exactly 24 hours after created."""

    def test_returns_iso_format(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that return value is ISO-8601 formatted string."""

    def test_ends_with_z(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test that timestamp ends with Z (UTC indicator)."""

    def test_specific_known_value(
        self, approval_handler: ApprovalHandler,
    ) -> None:
        """Test with a known input/output pair."""
```

---

## Completion Checklist

- [ ] `src/ai_employee/actions/approval_handler.py` has module-level docstring
- [ ] `ApprovalHandler.__init__()` accepts vault_manager and log_writer
- [ ] `create_approval_request()` creates file in /Pending_Approval with proper frontmatter
- [ ] `create_approval_request()` builds ApprovalRequest model and validates
- [ ] `create_approval_request()` logs creation via LogWriter
- [ ] `create_approval_request()` returns Path to created file
- [ ] `_create_approval_body()` generates readable Markdown with all sections
- [ ] Body includes: Proposed Action, Details, Risk Assessment, Reasoning, Source, Instructions
- [ ] Body has ✅ approve, ❌ reject, ⏰ expiry instructions
- [ ] `_generate_filename()` follows `APPROVAL_REQUEST_<type>_<timestamp>.md` pattern
- [ ] `_generate_request_id()` creates unique ID with action_type + task_stem + timestamp
- [ ] `_calculate_expiry()` returns created + 24 hours as ISO-8601 string
- [ ] Frontmatter includes all required ApprovalRequest fields
- [ ] Optional fields (plan_file, reasoning, proposed_action) excluded when None
- [ ] All methods have type hints and Google-style docstrings
- [ ] Uses `logging.getLogger('approval_handler')`
- [ ] No print() statements
- [ ] No bare except: clauses
- [ ] `encoding='utf-8'` on any file operations
- [ ] Single quotes throughout
- [ ] `tests/unit/test_approval_handler.py` has module docstring
- [ ] All test methods have docstrings and `-> None` return type
- [ ] 6 test classes with 38+ test methods total
- [ ] Tests verify frontmatter content, body content, filename pattern, expiry calculation
- [ ] Tests use conftest fixtures: sample_vault, vault_manager, log_writer
- [ ] All tests pass: `uv run pytest tests/unit/test_approval_handler.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/actions/approval_handler.py tests/unit/test_approval_handler.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/actions/approval_handler.py`
- [ ] Git commit: `feat(actions): approval handler creating structured request files`