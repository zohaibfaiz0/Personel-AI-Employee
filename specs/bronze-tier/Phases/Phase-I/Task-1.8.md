
````markdown
# Current Task: 1.8 — Approval Request Model

## Objective
Create the data model for approval request files that live in `/Pending_Approval`. When Claude Code analyzes a task and recommends actions, each action requiring human sign-off produces an ApprovalRequest file. The human approves by moving it to `/Approved` or rejects by moving to `/Rejected`. Requests that are not acted upon within 24 hours expire automatically.

## Files to Create/Modify

### 1. Implementation File
**Path:** `src/ai_employee/models/approval.py`
**Action:** Replace the placeholder content with full implementation

### 2. Test File
**Path:** `tests/unit/test_approval_model.py`
**Action:** Create new file

---

## Dependencies

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, ClassVar
```

This model is nearly self-contained. It only uses stdlib modules. No imports from other `ai_employee` modules are needed.

Reference file locations:
- `specs/bronze-tier/breakdown/refs/exceptions.py` (for pattern reference)
- `specs/bronze-tier/breakdown/refs/task.py` (for pattern reference — similar dataclass)

---

## Approval Request Context

When Claude reasons about a task and recommends actions, the system creates an approval request file in `/Pending_Approval`. The human reviews these in Obsidian and takes action:

- **Approve:** Move file to `/Approved` → system executes the action
- **Reject:** Move file to `/Rejected` → action is not executed
- **Ignore:** After 24 hours, the orchestrator moves it to `/Rejected` with `reason: expired`

Example approval request frontmatter:
```yaml
---
action_type: send_email
request_id: APPROVAL_send_email_abc123_20260107
created: 2026-01-07T10:35:00Z
expires: 2026-01-08T10:35:00Z
status: pending
risk_level: medium
description: Send reply to client regarding invoice request
task_file: EMAIL_abc123_20260107.md
plan_file: PLAN_abc123_20260107.md
reasoning: Client requested January invoice. Draft response prepared with attached PDF.
proposed_action:
  to: client@example.com
  subject: "Re: Invoice Request for January"
  body_preview: "Please find attached the January invoice..."
---

# Approval Request: Send Email

## Proposed Action
Send a reply email to client@example.com regarding their invoice request.

## Details
- **To:** client@example.com
- **Subject:** Re: Invoice Request for January
- **Body Preview:** Please find attached the January invoice...

## Risk Assessment
- **Risk Level:** Medium
- **Reason:** Sending external email to client

## Claude's Reasoning
Client requested January invoice. Draft response prepared with attached PDF.

## Instructions
- ✅ To **approve**: Move this file to the `/Approved` folder
- ❌ To **reject**: Move this file to the `/Rejected` folder
- ⏰ This request **expires** at 2026-01-08T10:35:00Z (24 hours from creation)
```

---

## ApprovalRequest Dataclass

```python
@dataclass
class ApprovalRequest:
    """Represents an approval request file in the vault.

    When the AI system recommends an action that requires human sign-off,
    it creates an ApprovalRequest file in /Pending_Approval. The human
    reviews the request in Obsidian and approves or rejects it by moving
    the file to the appropriate folder.

    Requests that are not acted upon within 24 hours are automatically
    moved to /Rejected with reason 'expired'.

    Attributes:
        action_type: Kind of action being requested.
        request_id: Unique identifier for this request.
        created: ISO-8601 UTC datetime when the request was created.
        expires: ISO-8601 UTC datetime when the request expires.
        status: Current status of the request.
        risk_level: Assessed risk level of the proposed action.
        description: Human-readable description of the proposed action.
        task_file: Filename of the original task that triggered this request.
        plan_file: Filename of the plan file (optional).
        reasoning: Claude's reasoning for recommending this action (optional).
        proposed_action: Dictionary of action-specific parameters (optional).
        approved_by: Who approved the request (optional).
        approved_at: ISO-8601 UTC datetime of approval (optional).
        rejected_reason: Reason for rejection (optional).

    Example:
        >>> request = ApprovalRequest(
        ...     action_type='send_email',
        ...     request_id='APPROVAL_send_email_abc123_20260107',
        ...     created='2026-01-07T10:35:00Z',
        ...     expires='2026-01-08T10:35:00Z',
        ...     status='pending',
        ...     risk_level='medium',
        ...     description='Send reply to client',
        ...     task_file='EMAIL_abc123_20260107.md',
        ... )
        >>> request.is_expired()
        True  # if current time is past expires
    """
```

### Fields

```python
# Required fields
action_type: str        # Action kind (validated against VALID_ACTION_TYPES)
request_id: str         # Unique identifier
created: str            # ISO-8601 UTC: '2026-01-07T10:35:00Z'
expires: str            # ISO-8601 UTC: '2026-01-08T10:35:00Z'
status: str             # Current status (validated against VALID_STATUSES)
risk_level: str         # Risk assessment (validated against VALID_RISK_LEVELS)
description: str        # Human-readable action description
task_file: str          # Original task filename

# Optional fields with defaults
plan_file: str | None = None                    # Plan filename
reasoning: str | None = None                    # Claude's reasoning
proposed_action: dict[str, Any] | None = None   # Action parameters
approved_by: str | None = None                  # Approver identity
approved_at: str | None = None                  # Approval timestamp
rejected_reason: str | None = None              # Rejection reason
```

### Class Variables (Constants)

```python
VALID_ACTION_TYPES: ClassVar[list[str]] = [
    'send_email',
    'create_file',
    'modify_file',
    'delete_file',
    'external_api',
    'schedule_task',
]

VALID_RISK_LEVELS: ClassVar[list[str]] = [
    'low',
    'medium',
    'high',
    'critical',
]

VALID_STATUSES: ClassVar[list[str]] = [
    'pending',
    'approved',
    'rejected',
    'expired',
]
```

---

## Methods to Implement

### 1. from_frontmatter (classmethod)

```python
@classmethod
def from_frontmatter(cls, data: dict[str, Any]) -> 'ApprovalRequest':
    """Create an ApprovalRequest from a parsed frontmatter dictionary.

    Extracts known fields from the dictionary and ignores any
    unknown fields.

    Args:
        data: Dictionary from parsed YAML frontmatter.

    Returns:
        ApprovalRequest instance populated from the dictionary.

    Raises:
        ValueError: If any required field is missing from the dict.

    Example:
        >>> data = {
        ...     'action_type': 'send_email',
        ...     'request_id': 'APPROVAL_001',
        ...     'created': '2026-01-07T10:35:00Z',
        ...     'expires': '2026-01-08T10:35:00Z',
        ...     'status': 'pending',
        ...     'risk_level': 'medium',
        ...     'description': 'Send reply email',
        ...     'task_file': 'EMAIL_abc123.md',
        ... }
        >>> request = ApprovalRequest.from_frontmatter(data)
        >>> request.action_type
        'send_email'
    """
```

**Behavior:**
- Check that all 8 required fields are present in `data`
- If any required field is missing, raise `ValueError` listing the missing field(s)
- Extract optional fields using `data.get(field_name)` — missing ones default to `None`
- Silently ignore unknown keys
- Return a new ApprovalRequest instance

---

### 2. to_frontmatter

```python
def to_frontmatter(self) -> dict[str, Any]:
    """Serialize the ApprovalRequest to a frontmatter-compatible dictionary.

    All required fields are always included. Optional fields are
    only included if their value is not None.

    Returns:
        Dictionary suitable for passing to generate_frontmatter().

    Example:
        >>> request = ApprovalRequest(
        ...     action_type='send_email',
        ...     request_id='APPROVAL_001',
        ...     created='2026-01-07T10:35:00Z',
        ...     expires='2026-01-08T10:35:00Z',
        ...     status='pending',
        ...     risk_level='medium',
        ...     description='Send reply',
        ...     task_file='EMAIL_abc123.md',
        ... )
        >>> data = request.to_frontmatter()
        >>> 'plan_file' in data
        False
        >>> data['action_type']
        'send_email'
    """
```

**Behavior:**
- Always include all 8 required fields
- Include each optional field ONLY if its value is not `None`
- Return a plain `dict[str, Any]`
- Do NOT include class variables

---

### 3. validate

```python
def validate(self) -> list[str]:
    """Validate the approval request fields against allowed values.

    Returns:
        List of validation error messages. Empty list if all fields valid.

    Example:
        >>> request = ApprovalRequest(
        ...     action_type='invalid_action',
        ...     request_id='APPROVAL_001',
        ...     created='2026-01-07T10:35:00Z',
        ...     expires='2026-01-08T10:35:00Z',
        ...     status='pending',
        ...     risk_level='medium',
        ...     description='Test',
        ...     task_file='test.md',
        ... )
        >>> errors = request.validate()
        >>> 'action_type' in errors[0]
        True
    """
```

**Behavior:**
- Check `action_type` is in `VALID_ACTION_TYPES`
- Check `risk_level` is in `VALID_RISK_LEVELS`
- Check `status` is in `VALID_STATUSES`
- Check `request_id` is non-empty
- Check `created` is non-empty
- Check `expires` is non-empty
- Check `description` is non-empty
- Check `task_file` is non-empty
- Return ALL errors found (don't stop at first)
- Return empty list if valid

---

### 4. is_expired

```python
def is_expired(self, now: datetime | None = None) -> bool:
    """Check whether this approval request has expired.

    Compares the expires timestamp against the current UTC time
    (or a provided reference time for testing).

    Args:
        now: Reference time for comparison. Defaults to current UTC time.
            Accepts both timezone-aware and naive datetimes.
            If naive, it is assumed to be UTC.

    Returns:
        True if the current time is past the expiry timestamp.

    Example:
        >>> from datetime import datetime, timezone
        >>> request = ApprovalRequest(
        ...     action_type='send_email',
        ...     request_id='APPROVAL_001',
        ...     created='2026-01-07T10:35:00Z',
        ...     expires='2026-01-08T10:35:00Z',
        ...     status='pending',
        ...     risk_level='medium',
        ...     description='Test',
        ...     task_file='test.md',
        ... )
        >>> future = datetime(2026, 1, 9, tzinfo=timezone.utc)
        >>> request.is_expired(now=future)
        True
        >>> past = datetime(2026, 1, 7, 12, 0, 0, tzinfo=timezone.utc)
        >>> request.is_expired(now=past)
        False
    """
```

**Behavior:**
- If `now` is None, use `datetime.now(timezone.utc)`
- Parse `self.expires` using `datetime.fromisoformat()` 
- Handle the trailing `Z` in ISO-8601 strings: replace `'Z'` with `'+00:00'` before parsing (Python 3.10 compatibility) OR use the fact that Python 3.11+ `fromisoformat` handles `Z`. Since we target Python 3.13+, `fromisoformat` handles `Z` natively.
- If `now` is naive (no tzinfo), treat it as UTC by attaching `timezone.utc`
- Compare: return `now >= expires_dt`
- If `expires` cannot be parsed, return `False` (don't crash — log would be nice but no logging import required for this model)

---

## Module Structure

```python
"""Data model for approval request files in the vault.

This module defines the ApprovalRequest dataclass representing files
in the /Pending_Approval folder. When Claude recommends an action that
needs human sign-off, an approval request is created. The human reviews
it in Obsidian and approves (move to /Approved) or rejects (move to
/Rejected). Unacted requests expire after 24 hours.

Approval Lifecycle:
    Created → Pending_Approval → Approved → In_Progress → Done
                     ↓
                 Rejected (manual or expired)

Action Types:
    - send_email: Compose and send an email
    - create_file: Create a new file in the vault
    - modify_file: Modify an existing file
    - delete_file: Delete a file
    - external_api: Call an external API
    - schedule_task: Schedule a future task

Risk Levels:
    - low: No external impact, easily reversible
    - medium: External communication or moderate changes
    - high: Financial impact or irreversible changes
    - critical: Requires immediate attention, major impact

Usage:
    >>> from ai_employee.models.approval import ApprovalRequest
    >>>
    >>> # Create a request
    >>> request = ApprovalRequest(
    ...     action_type='send_email',
    ...     request_id='APPROVAL_send_email_abc123_20260107',
    ...     created='2026-01-07T10:35:00Z',
    ...     expires='2026-01-08T10:35:00Z',
    ...     status='pending',
    ...     risk_level='medium',
    ...     description='Send reply to client',
    ...     task_file='EMAIL_abc123_20260107.md',
    ... )
    >>>
    >>> # Serialize to frontmatter dict
    >>> data = request.to_frontmatter()
    >>>
    >>> # Deserialize from frontmatter dict
    >>> restored = ApprovalRequest.from_frontmatter(data)
    >>>
    >>> # Check expiry
    >>> request.is_expired()
    True  # if past expires timestamp
    >>>
    >>> # Validate fields
    >>> errors = request.validate()
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, ClassVar


@dataclass
class ApprovalRequest:
    """Represents an approval request file in the vault."""

    # Required fields
    action_type: str
    request_id: str
    created: str
    expires: str
    status: str
    risk_level: str
    description: str
    task_file: str

    # Optional fields
    plan_file: str | None = None
    reasoning: str | None = None
    proposed_action: dict[str, Any] | None = None
    approved_by: str | None = None
    approved_at: str | None = None
    rejected_reason: str | None = None

    # Class variables (not instance fields)
    VALID_ACTION_TYPES: ClassVar[list[str]] = [
        'send_email',
        'create_file',
        'modify_file',
        'delete_file',
        'external_api',
        'schedule_task',
    ]

    VALID_RISK_LEVELS: ClassVar[list[str]] = [
        'low',
        'medium',
        'high',
        'critical',
    ]

    VALID_STATUSES: ClassVar[list[str]] = [
        'pending',
        'approved',
        'rejected',
        'expired',
    ]

    @classmethod
    def from_frontmatter(cls, data: dict[str, Any]) -> 'ApprovalRequest':
        ...

    def to_frontmatter(self) -> dict[str, Any]:
        ...

    def validate(self) -> list[str]:
        ...

    def is_expired(self, now: datetime | None = None) -> bool:
        ...
```

---

## Tests to Implement

### tests/unit/test_approval_model.py

```python
"""Tests for ApprovalRequest data model."""

from datetime import datetime, timezone, timedelta

import pytest

from ai_employee.models.approval import ApprovalRequest
```

### Test Classes and Methods

```python
class TestApprovalRequestCreation:
    """Tests for ApprovalRequest instantiation."""

    def test_creation_with_required_fields(self) -> None:
        """Test creating a request with only the 8 required fields."""

    def test_creation_with_all_fields(self) -> None:
        """Test creating a request with all fields specified."""

    def test_default_values_are_none(self) -> None:
        """Test that optional fields default to None."""

    def test_proposed_action_accepts_dict(self) -> None:
        """Test that proposed_action field accepts a dictionary."""


class TestApprovalFromFrontmatter:
    """Tests for from_frontmatter class method."""

    def test_from_frontmatter_valid(self) -> None:
        """Test creating from a valid frontmatter dict."""

    def test_from_frontmatter_missing_required_field_raises(self) -> None:
        """Test that a single missing required field raises ValueError."""

    def test_from_frontmatter_missing_multiple_required_raises(self) -> None:
        """Test that multiple missing required fields are reported."""

    def test_from_frontmatter_ignores_unknown_fields(self) -> None:
        """Test that unknown keys are silently ignored."""

    def test_from_frontmatter_with_optional_fields(self) -> None:
        """Test that optional fields are extracted when present."""

    def test_from_frontmatter_missing_optional_uses_defaults(self) -> None:
        """Test that missing optional fields default to None."""

    def test_from_frontmatter_with_proposed_action_dict(self) -> None:
        """Test that proposed_action dict is correctly extracted."""


class TestApprovalToFrontmatter:
    """Tests for to_frontmatter method."""

    def test_to_frontmatter_includes_all_required_fields(self) -> None:
        """Test that all 8 required fields are always present."""

    def test_to_frontmatter_includes_set_optional_fields(self) -> None:
        """Test that non-None optional fields are included."""

    def test_to_frontmatter_excludes_none_optional_fields(self) -> None:
        """Test that None optional fields are excluded."""

    def test_to_frontmatter_roundtrip(self) -> None:
        """Test that from_frontmatter(to_frontmatter()) matches original."""

    def test_to_frontmatter_roundtrip_with_all_fields(self) -> None:
        """Test roundtrip with all fields populated."""

    def test_to_frontmatter_does_not_include_class_variables(self) -> None:
        """Test that VALID_ACTION_TYPES etc. are NOT in output."""


class TestApprovalValidate:
    """Tests for validate method."""

    def test_validate_valid_returns_empty_list(self) -> None:
        """Test that a fully valid request returns no errors."""

    def test_validate_invalid_action_type(self) -> None:
        """Test that an invalid action_type produces an error."""

    def test_validate_invalid_risk_level(self) -> None:
        """Test that an invalid risk_level produces an error."""

    def test_validate_invalid_status(self) -> None:
        """Test that an invalid status produces an error."""

    def test_validate_empty_request_id(self) -> None:
        """Test that empty request_id produces an error."""

    def test_validate_empty_created(self) -> None:
        """Test that empty created produces an error."""

    def test_validate_empty_expires(self) -> None:
        """Test that empty expires produces an error."""

    def test_validate_empty_description(self) -> None:
        """Test that empty description produces an error."""

    def test_validate_empty_task_file(self) -> None:
        """Test that empty task_file produces an error."""

    def test_validate_multiple_errors_all_reported(self) -> None:
        """Test that multiple invalid fields produce multiple errors."""


class TestApprovalIsExpired:
    """Tests for is_expired method."""

    def test_is_expired_true_when_past_expiry(self) -> None:
        """Test that request is expired when now is past expires."""

    def test_is_expired_false_when_before_expiry(self) -> None:
        """Test that request is not expired when now is before expires."""

    def test_is_expired_true_when_exactly_at_expiry(self) -> None:
        """Test that request is expired when now equals expires."""

    def test_is_expired_uses_current_time_when_no_now(self) -> None:
        """Test that is_expired uses current UTC time by default."""

    def test_is_expired_handles_timezone_aware_now(self) -> None:
        """Test is_expired with timezone-aware datetime."""

    def test_is_expired_handles_naive_now_as_utc(self) -> None:
        """Test that naive datetime is treated as UTC."""

    def test_is_expired_handles_z_suffix_in_expires(self) -> None:
        """Test parsing of ISO-8601 timestamps with Z suffix."""

    def test_is_expired_returns_false_on_unparseable_expires(self) -> None:
        """Test that an unparseable expires string returns False."""


class TestApprovalClassVariables:
    """Tests for class-level constants."""

    def test_valid_action_types_contains_expected(self) -> None:
        """Test that VALID_ACTION_TYPES has all expected values."""

    def test_valid_risk_levels_contains_expected(self) -> None:
        """Test that VALID_RISK_LEVELS has low, medium, high, critical."""

    def test_valid_statuses_contains_expected(self) -> None:
        """Test that VALID_STATUSES has pending, approved, rejected, expired."""

    def test_class_variables_are_not_instance_fields(self) -> None:
        """Test that class variables don't appear as dataclass fields."""
```

---

## Completion Checklist

- [ ] `src/ai_employee/models/approval.py` has module-level docstring
- [ ] `ApprovalRequest` dataclass defined with 8 required + 6 optional fields
- [ ] Class variables `VALID_ACTION_TYPES`, `VALID_RISK_LEVELS`, `VALID_STATUSES` defined with `ClassVar`
- [ ] `from_frontmatter()` classmethod: creates ApprovalRequest from dict, raises ValueError on missing required fields, ignores unknown fields
- [ ] `to_frontmatter()` method: returns dict with required fields always present, optional fields excluded when None
- [ ] `validate()` method: returns list of error strings, checks action_type/risk_level/status against valid lists, checks required strings non-empty
- [ ] `is_expired()` method: compares expires timestamp against current/provided UTC time, handles Z suffix, handles naive datetimes, returns False on parse failure
- [ ] All methods have type hints (parameters + return)
- [ ] All methods have Google-style docstrings
- [ ] Only stdlib imports needed (dataclasses, datetime, typing)
- [ ] `tests/unit/test_approval_model.py` created with module docstring
- [ ] All test methods have docstrings and `-> None` return type
- [ ] Roundtrip test: `ApprovalRequest.from_frontmatter(request.to_frontmatter())` matches original
- [ ] Expiry tests cover: past, future, exact, naive, timezone-aware, unparseable
- [ ] All tests pass: `uv run pytest tests/unit/test_approval_model.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/models/approval.py tests/unit/test_approval_model.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/models/approval.py`
- [ ] No print() statements
- [ ] No bare except: clauses
- [ ] Single quotes used throughout
- [ ] Git commit: `feat(models): ApprovalRequest dataclass with expiry logic`
````
