# Current Task: 1.7 — Task Model

## Objective
Create the data model for task files flowing through the vault state machine. Every file that enters the system (emails, dropped files, system alerts) is represented as a Task with standardized frontmatter fields. The Task dataclass provides serialization to/from YAML frontmatter dicts and validation of field values against allowed constants.

## Files to Create/Modify

### 1. Implementation File
**Path:** `src/ai_employee/models/task.py`
**Action:** Replace the placeholder content with full implementation

### 2. Test File
**Path:** `tests/unit/test_task_model.py`
**Action:** Create new file

---

## Dependencies

```python
from dataclasses import dataclass
from typing import Any, ClassVar
```

No external module imports are needed — this model is self-contained. It works with dicts that come from `parse_frontmatter()` (Task 1.4) but does NOT import from `markdown.py`.

Reference file locations:
- `specs/bronze-tier/breakdown/refs/exceptions.py` (for pattern reference)
- `specs/bronze-tier/breakdown/refs/log_entry.py` (for pattern reference — similar dataclass)

---

## Task Context

Every file flowing through the vault state machine has YAML frontmatter describing it as a task. The Task model represents the **common fields** shared by all task types. Type-specific fields (like `from`, `message_id` for emails, or `original_name` for files) are NOT part of this model — they live in the frontmatter but are ignored by `from_frontmatter()`.

Example email task frontmatter:
```yaml
---
type: email
created: 2026-01-07T10:30:00Z
status: pending
priority: high
source: gmail_watcher
from: client@example.com
subject: Invoice Request for January
message_id: 18d4a5b2c3e4f567
---
```

Example file task frontmatter:
```yaml
---
type: file
created: 2026-01-07T14:22:00Z
status: pending
priority: medium
source: filesystem_watcher
original_name: quarterly_report.pdf
subject: New File: quarterly_report.pdf
---
```

The Task model extracts the common fields (`type`, `created`, `status`, `priority`, `source`, `subject`, etc.) and ignores the rest (`from`, `message_id`, `original_name`, etc.).

---

## Task Dataclass

```python
@dataclass
class Task:
    """Represents a task file in the vault state machine.

    Every file flowing through the vault (emails, dropped files, system alerts)
    is represented as a Task with standardized frontmatter. This dataclass
    models the common fields shared across all task types.

    The Task lifecycle follows the vault state machine:
        Inbox → Needs_Action → Plans → Pending_Approval → Approved → In_Progress → Done
                                              ↓
                                          Rejected

    Attributes:
        type: Kind of task (email, file, system_alert, manual).
        created: ISO-8601 UTC datetime when the task was created.
        status: Current state in the vault state machine.
        priority: Urgency level determining processing order.
        source: Component that created this task.
        task_id: Optional unique identifier for the task.
        subject: Optional human-readable title/subject.
        assigned_to: Optional assignee for the task.
        due_date: Optional ISO-8601 UTC deadline.
        completed_date: Optional ISO-8601 UTC completion timestamp.
        tags: Optional list of classification tags.

    Example:
        >>> task = Task(
        ...     type='email',
        ...     created='2026-01-07T10:30:00Z',
        ...     status='pending',
        ...     priority='high',
        ...     source='gmail_watcher',
        ...     subject='Invoice Request for January',
        ... )
        >>> data = task.to_frontmatter()
        >>> restored = Task.from_frontmatter(data)
        >>> restored.subject
        'Invoice Request for January'
    """
```

### Fields

```python
# Required fields
type: str               # Task type (validated against VALID_TYPES)
created: str            # ISO-8601 UTC: '2026-01-07T10:30:00Z'
status: str             # Current state (validated against VALID_STATUSES)
priority: str           # Urgency (validated against VALID_PRIORITIES)
source: str             # Creating component name

# Optional fields with defaults
task_id: str | None = None              # Unique identifier
subject: str | None = None              # Human-readable title
assigned_to: str | None = None          # Assignee
due_date: str | None = None             # ISO-8601 UTC deadline
completed_date: str | None = None       # ISO-8601 UTC completion time
tags: list[str] | None = None           # Classification tags
```

### Class Variables (Constants)

```python
VALID_TYPES: ClassVar[list[str]] = [
    'email',
    'file',
    'system_alert',
    'manual',
]

VALID_STATUSES: ClassVar[list[str]] = [
    'pending',
    'needs_action',
    'planned',
    'pending_approval',
    'approved',
    'in_progress',
    'done',
    'rejected',
]

VALID_PRIORITIES: ClassVar[list[str]] = [
    'critical',
    'high',
    'medium',
    'low',
]

PRIORITY_SORT_ORDER: ClassVar[dict[str, int]] = {
    'critical': 0,
    'high': 1,
    'medium': 2,
    'low': 3,
}
```

---

## Methods to Implement

### 1. from_frontmatter (classmethod)

```python
@classmethod
def from_frontmatter(cls, data: dict[str, Any]) -> 'Task':
    """Create a Task from a parsed frontmatter dictionary.

    Extracts known fields from the dictionary and ignores any
    unknown/type-specific fields (e.g., 'from', 'message_id').

    Args:
        data: Dictionary from parsed YAML frontmatter.

    Returns:
        Task instance populated from the dictionary.

    Raises:
        ValueError: If any required field is missing from the dict.

    Example:
        >>> data = {
        ...     'type': 'email',
        ...     'created': '2026-01-07T10:30:00Z',
        ...     'status': 'pending',
        ...     'priority': 'high',
        ...     'source': 'gmail_watcher',
        ...     'from': 'client@example.com',  # ignored
        ... }
        >>> task = Task.from_frontmatter(data)
        >>> task.type
        'email'
    """
```

**Behavior:**
- Check that all 5 required fields (`type`, `created`, `status`, `priority`, `source`) are present in `data`
- If any required field is missing, raise `ValueError` with a message listing the missing field(s)
- Extract optional fields using `data.get(field_name)` — missing optional fields default to `None`
- Silently ignore any keys in `data` that are not Task fields (e.g., `from`, `message_id`, `original_name`)
- Return a new Task instance

---

### 2. to_frontmatter

```python
def to_frontmatter(self) -> dict[str, Any]:
    """Serialize the Task to a frontmatter-compatible dictionary.

    All required fields are always included. Optional fields are
    only included if their value is not None.

    Returns:
        Dictionary suitable for passing to generate_frontmatter().

    Example:
        >>> task = Task(
        ...     type='email',
        ...     created='2026-01-07T10:30:00Z',
        ...     status='pending',
        ...     priority='high',
        ...     source='gmail_watcher',
        ... )
        >>> data = task.to_frontmatter()
        >>> 'subject' in data
        False
        >>> data['type']
        'email'
    """
```

**Behavior:**
- Always include the 5 required fields: `type`, `created`, `status`, `priority`, `source`
- Include each optional field ONLY if its value is not `None`
- Return a plain `dict[str, Any]` (compatible with `yaml.safe_dump`)
- Do NOT include class variables (`VALID_TYPES`, etc.)

---

### 3. validate

```python
def validate(self) -> list[str]:
    """Validate the task fields against allowed values.

    Returns:
        List of validation error messages. Empty list if all fields valid.

    Example:
        >>> task = Task(
        ...     type='invalid_type',
        ...     created='2026-01-07T10:30:00Z',
        ...     status='pending',
        ...     priority='high',
        ...     source='gmail_watcher',
        ... )
        >>> errors = task.validate()
        >>> 'type' in errors[0]
        True
    """
```

**Behavior:**
- Check `type` is in `VALID_TYPES` → error message if not
- Check `status` is in `VALID_STATUSES` → error message if not
- Check `priority` is in `VALID_PRIORITIES` → error message if not
- Check `created` is non-empty string → error message if empty
- Check `source` is non-empty string → error message if empty
- Return list of ALL error messages found (don't stop at first error)
- Return empty list if everything is valid

---

## Module Structure

```python
"""Data model for task files in the vault state machine.

This module defines the Task dataclass representing files that flow
through the vault's folder-based state machine. Each task file has
YAML frontmatter with standardized fields that this model captures.

Task Lifecycle:
    Inbox → Needs_Action → Plans → Pending_Approval → Approved → In_Progress → Done
                                          ↓
                                      Rejected

Task Types:
    - email: Incoming email from Gmail watcher
    - file: Dropped file from filesystem watcher
    - system_alert: Internal system alert
    - manual: Manually created task

Usage:
    >>> from ai_employee.models.task import Task
    >>>
    >>> # Create a task
    >>> task = Task(
    ...     type='email',
    ...     created='2026-01-07T10:30:00Z',
    ...     status='pending',
    ...     priority='high',
    ...     source='gmail_watcher',
    ...     subject='Invoice Request',
    ... )
    >>>
    >>> # Serialize to frontmatter dict
    >>> data = task.to_frontmatter()
    >>>
    >>> # Deserialize from frontmatter dict
    >>> restored = Task.from_frontmatter(data)
    >>>
    >>> # Validate fields
    >>> errors = task.validate()
"""

from dataclasses import dataclass
from typing import Any, ClassVar


@dataclass
class Task:
    """Represents a task file in the vault state machine."""

    # Required fields
    type: str
    created: str
    status: str
    priority: str
    source: str

    # Optional fields
    task_id: str | None = None
    subject: str | None = None
    assigned_to: str | None = None
    due_date: str | None = None
    completed_date: str | None = None
    tags: list[str] | None = None

    # Class variables (not instance fields)
    VALID_TYPES: ClassVar[list[str]] = [
        'email',
        'file',
        'system_alert',
        'manual',
    ]

    VALID_STATUSES: ClassVar[list[str]] = [
        'pending',
        'needs_action',
        'planned',
        'pending_approval',
        'approved',
        'in_progress',
        'done',
        'rejected',
    ]

    VALID_PRIORITIES: ClassVar[list[str]] = [
        'critical',
        'high',
        'medium',
        'low',
    ]

    PRIORITY_SORT_ORDER: ClassVar[dict[str, int]] = {
        'critical': 0,
        'high': 1,
        'medium': 2,
        'low': 3,
    }

    @classmethod
    def from_frontmatter(cls, data: dict[str, Any]) -> 'Task':
        ...

    def to_frontmatter(self) -> dict[str, Any]:
        ...

    def validate(self) -> list[str]:
        ...
```

---

## Tests to Implement

### tests/unit/test_task_model.py

```python
"""Tests for Task data model."""

import pytest

from ai_employee.models.task import Task
```

### Test Classes and Methods

```python
class TestTaskCreation:
    """Tests for Task instantiation."""

    def test_task_creation_with_required_fields_only(self) -> None:
        """Test creating a task with only the 5 required fields."""

    def test_task_creation_with_all_fields(self) -> None:
        """Test creating a task with all fields specified."""

    def test_default_values_are_none(self) -> None:
        """Test that optional fields default to None."""

    def test_tags_accepts_list(self) -> None:
        """Test that tags field accepts a list of strings."""


class TestTaskFromFrontmatter:
    """Tests for from_frontmatter class method."""

    def test_from_frontmatter_valid_dict(self) -> None:
        """Test creating a Task from a valid frontmatter dict."""

    def test_from_frontmatter_missing_required_field_raises(self) -> None:
        """Test that missing required fields raise ValueError."""

    def test_from_frontmatter_missing_multiple_required_raises(self) -> None:
        """Test that multiple missing required fields are reported."""

    def test_from_frontmatter_ignores_unknown_fields(self) -> None:
        """Test that unknown keys (e.g., 'from', 'message_id') are silently ignored."""

    def test_from_frontmatter_with_optional_fields(self) -> None:
        """Test that optional fields are extracted when present."""

    def test_from_frontmatter_missing_optional_uses_defaults(self) -> None:
        """Test that missing optional fields default to None."""

    def test_from_frontmatter_with_tags_list(self) -> None:
        """Test that tags are correctly extracted as a list."""


class TestTaskToFrontmatter:
    """Tests for to_frontmatter method."""

    def test_to_frontmatter_includes_all_required_fields(self) -> None:
        """Test that all 5 required fields are always present."""

    def test_to_frontmatter_includes_set_optional_fields(self) -> None:
        """Test that non-None optional fields are included."""

    def test_to_frontmatter_excludes_none_optional_fields(self) -> None:
        """Test that optional fields with None are excluded."""

    def test_to_frontmatter_roundtrip_consistency(self) -> None:
        """Test that from_frontmatter(task.to_frontmatter()) matches original."""

    def test_to_frontmatter_roundtrip_with_all_fields(self) -> None:
        """Test roundtrip with all fields populated."""

    def test_to_frontmatter_does_not_include_class_variables(self) -> None:
        """Test that VALID_TYPES, etc. are NOT in the output dict."""


class TestTaskValidate:
    """Tests for validate method."""

    def test_validate_valid_returns_empty_list(self) -> None:
        """Test that a fully valid task returns no errors."""

    def test_validate_invalid_type_returns_error(self) -> None:
        """Test that an invalid type produces an error message."""

    def test_validate_invalid_status_returns_error(self) -> None:
        """Test that an invalid status produces an error message."""

    def test_validate_invalid_priority_returns_error(self) -> None:
        """Test that an invalid priority produces an error message."""

    def test_validate_empty_created_returns_error(self) -> None:
        """Test that empty created string produces an error."""

    def test_validate_empty_source_returns_error(self) -> None:
        """Test that empty source string produces an error."""

    def test_validate_multiple_errors_all_reported(self) -> None:
        """Test that multiple invalid fields produce multiple errors."""


class TestTaskClassVariables:
    """Tests for class-level constants."""

    def test_valid_types_contains_expected(self) -> None:
        """Test that VALID_TYPES has email, file, system_alert, manual."""

    def test_valid_statuses_contains_expected(self) -> None:
        """Test that VALID_STATUSES has all 8 states."""

    def test_valid_priorities_contains_expected(self) -> None:
        """Test that VALID_PRIORITIES has critical, high, medium, low."""

    def test_priority_sort_order_critical_is_zero(self) -> None:
        """Test that critical maps to 0 (highest priority)."""

    def test_priority_sort_order_low_is_three(self) -> None:
        """Test that low maps to 3 (lowest priority)."""

    def test_priority_sort_order_covers_all_priorities(self) -> None:
        """Test that every priority in VALID_PRIORITIES has a sort order."""

    def test_class_variables_are_not_instance_fields(self) -> None:
        """Test that class variables don't appear as dataclass fields."""
```

---

## Completion Checklist

- [ ] `src/ai_employee/models/task.py` has module-level docstring
- [ ] `Task` dataclass defined with 5 required + 6 optional fields
- [ ] Class variables `VALID_TYPES`, `VALID_STATUSES`, `VALID_PRIORITIES`, `PRIORITY_SORT_ORDER` defined with `ClassVar`
- [ ] `from_frontmatter()` classmethod: creates Task from dict, raises ValueError on missing required fields, ignores unknown fields
- [ ] `to_frontmatter()` method: returns dict with required fields always present, optional fields excluded when None
- [ ] `validate()` method: returns list of error strings, checks type/status/priority against valid lists, checks created/source non-empty
- [ ] All methods have type hints (parameters + return)
- [ ] All methods have Google-style docstrings
- [ ] No imports from other ai_employee modules needed (self-contained)
- [ ] `tests/unit/test_task_model.py` created with module docstring
- [ ] All test methods have docstrings and `-> None` return type
- [ ] Roundtrip test: `Task.from_frontmatter(task.to_frontmatter())` matches original
- [ ] All tests pass: `uv run pytest tests/unit/test_task_model.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/models/task.py tests/unit/test_task_model.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/models/task.py`
- [ ] No print() statements
- [ ] No bare except: clauses
- [ ] Single quotes used throughout
- [ ] Git commit: `feat(models): Task dataclass with frontmatter serialization`