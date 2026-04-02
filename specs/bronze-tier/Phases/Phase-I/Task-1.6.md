
```markdown
# Current Task: 1.6 — Log Entry Model

## Objective
Create the data model for structured audit log entries. Every action, decision, and state transition in the AI Employee system is logged as a LogEntry. These entries are stored as JSONL (JSON Lines) format — one JSON object per line in log files.

## Files to Create/Modify

### 1. Implementation File
**Path:** `src/ai_employee/models/log_entry.py`
**Action:** Replace the placeholder content with full implementation

### 2. Test File
**Path:** `tests/unit/test_log_entry.py`
**Action:** Create new file

---

## Dependencies

```python
from dataclasses import dataclass, field, asdict
from typing import Any
import json

from ai_employee.utils.security import mask_sensitive_data
```

Reference file locations:
- `specs/bronze-tier/breakdown/refs/exceptions.py`
- `specs/bronze-tier/breakdown/refs/security.py`

---

## Log Entry Context

Every action in the system produces a log entry stored in `/Logs/YYYY/MM/DD.jsonl`:

```jsonl
{"timestamp":"2026-01-07T10:30:00Z","component":"gmail_watcher","action":"poll_gmail","input":{"query":"is:unread"},"output":{"emails_found":3},"result":"success","error":null,"duration_ms":1245,"dry_run":false}
{"timestamp":"2026-01-07T10:30:02Z","component":"gmail_watcher","action":"create_inbox_file","input":{"message_id":"abc123"},"output":{"file":"EMAIL_abc123.md"},"result":"success","error":null,"duration_ms":45,"dry_run":false}
```

Each line is a complete, self-contained JSON object that can be parsed independently.

---

## LogEntry Dataclass

```python
@dataclass
class LogEntry:
    """Represents a single audit log entry.

    Every action in the AI Employee system produces a LogEntry that is
    serialized to JSONL format in the vault's /Logs directory. Entries
    are append-only and provide a complete audit trail.

    Attributes:
        timestamp: ISO-8601 UTC datetime string (e.g., '2026-01-07T10:30:00Z').
        component: Name of the component that generated this entry.
        action: Descriptive name of the action performed.
        result: Outcome of the action.
        input_data: Relevant input parameters (optional).
        output_data: Relevant output/results (optional).
        error: Error message if result is 'failure' (optional).
        duration_ms: Operation duration in milliseconds (optional).
        dry_run: Whether this was executed in DRY_RUN mode.

    Example:
        >>> entry = LogEntry(
        ...     timestamp='2026-01-07T10:30:00Z',
        ...     component='gmail_watcher',
        ...     action='poll_gmail',
        ...     result='success',
        ...     duration_ms=1245,
        ... )
        >>> print(entry.to_json_line())
        {"timestamp":"2026-01-07T10:30:00Z","component":"gmail_watcher",...}
    """
```

### Fields

```python
# Required fields
timestamp: str              # ISO-8601 UTC: '2026-01-07T10:30:00Z'
component: str              # Component name (validated against VALID_COMPONENTS)
action: str                 # Action name (snake_case, descriptive)
result: str                 # Result (validated against VALID_RESULTS)

# Optional fields with defaults
input_data: dict[str, Any] | None = None    # Input parameters
output_data: dict[str, Any] | None = None   # Output/results
error: str | None = None                     # Error message
duration_ms: int | None = None               # Duration in milliseconds
dry_run: bool = False                        # DRY_RUN mode flag
```

### Class Variables (Constants)

```python
VALID_COMPONENTS: ClassVar[list[str]] = [
    'gmail_watcher',
    'filesystem_watcher', 
    'orchestrator',
    'claude_interface',
    'action_executor',
    'watchdog',
    'system',
]

VALID_RESULTS: ClassVar[list[str]] = [
    'success',
    'failure',
    'skipped',
    'retry',
    'pending_approval',
]
```

---

## Methods to Implement

### 1. to_json_line

```python
def to_json_line(self) -> str:
    """Serialize the log entry to a single JSON line.

    Produces a compact JSON string (no pretty-printing, no trailing newline)
    suitable for appending to a JSONL file.

    Returns:
        JSON string representation of the entry.

    Example:
        >>> entry = LogEntry(
        ...     timestamp='2026-01-07T10:30:00Z',
        ...     component='gmail_watcher',
        ...     action='poll_gmail',
        ...     result='success',
        ... )
        >>> line = entry.to_json_line()
        >>> '"timestamp":"2026-01-07T10:30:00Z"' in line
        True
    """
```

**Behavior:**
- Convert dataclass to dict
- Rename `input_data` to `input` and `output_data` to `output` in JSON
- Use `json.dumps()` with `separators=(',', ':')` for compact output
- No trailing newline
- Handle None values (include them as `null` in JSON)

---

### 2. from_json_line (classmethod)

```python
@classmethod
def from_json_line(cls, line: str) -> 'LogEntry':
    """Deserialize a log entry from a JSON line.

    Args:
        line: JSON string (single line from JSONL file).

    Returns:
        LogEntry instance.

    Raises:
        ValueError: If JSON is invalid or missing required fields.

    Example:
        >>> line = '{"timestamp":"2026-01-07T10:30:00Z","component":"gmail_watcher","action":"poll","result":"success"}'
        >>> entry = LogEntry.from_json_line(line)
        >>> entry.component
        'gmail_watcher'
    """
```

**Behavior:**
- Parse JSON with `json.loads()`
- Map `input` back to `input_data` and `output` back to `output_data`
- Handle missing optional fields by using defaults
- Raise `ValueError` if required fields are missing
- Raise `ValueError` if JSON is malformed

---

### 3. mask_sensitive

```python
def mask_sensitive(self) -> 'LogEntry':
    """Return a copy of this entry with sensitive data masked.

    Creates a new LogEntry with email addresses and other sensitive
    information masked in input_data, output_data, and error fields.
    The original entry is not modified.

    Returns:
        New LogEntry with masked sensitive data.

    Example:
        >>> entry = LogEntry(
        ...     timestamp='2026-01-07T10:30:00Z',
        ...     component='gmail_watcher',
        ...     action='receive_email',
        ...     result='success',
        ...     input_data={'from': 'client@example.com'},
        ... )
        >>> masked = entry.mask_sensitive()
        >>> masked.input_data['from']
        'c***@example.com'
    """
```

**Behavior:**
- Create a new LogEntry (don't modify self)
- Apply `mask_sensitive_data()` from security module to:
  - All string values in `input_data` dict (recursively if nested)
  - All string values in `output_data` dict (recursively if nested)
  - The `error` field if it's a string
- Preserve non-string values unchanged
- Handle nested dicts and lists

---

### 4. validate (optional but recommended)

```python
def validate(self) -> list[str]:
    """Validate the log entry fields.

    Returns:
        List of validation error messages. Empty if valid.

    Example:
        >>> entry = LogEntry(
        ...     timestamp='2026-01-07T10:30:00Z',
        ...     component='invalid_component',
        ...     action='test',
        ...     result='success',
        ... )
        >>> errors = entry.validate()
        >>> 'component' in errors[0]
        True
    """
```

**Behavior:**
- Check `component` is in `VALID_COMPONENTS`
- Check `result` is in `VALID_RESULTS`
- Check `timestamp` is non-empty
- Check `action` is non-empty
- Return list of error messages (empty list if valid)

---

## Module Structure

```python
"""Data model for structured audit log entries.

This module defines the LogEntry dataclass used throughout the AI Employee
system for audit logging. Each entry represents a single action and is
serialized to JSONL format (one JSON object per line).

Log File Format:
    /Logs/YYYY/MM/DD.jsonl
    
    Each line is a complete JSON object:
    {"timestamp":"...","component":"...","action":"...","result":"..."}

Usage:
    >>> from ai_employee.models.log_entry import LogEntry
    >>> 
    >>> # Create an entry
    >>> entry = LogEntry(
    ...     timestamp='2026-01-07T10:30:00Z',
    ...     component='gmail_watcher',
    ...     action='poll_gmail',
    ...     result='success',
    ...     duration_ms=1245,
    ... )
    >>> 
    >>> # Serialize to JSON line
    >>> line = entry.to_json_line()
    >>> 
    >>> # Deserialize from JSON line
    >>> restored = LogEntry.from_json_line(line)
    >>> 
    >>> # Mask sensitive data before logging
    >>> safe_entry = entry.mask_sensitive()
"""

from dataclasses import dataclass, field
from typing import Any, ClassVar
import json

from ai_employee.utils.security import mask_sensitive_data


@dataclass
class LogEntry:
    """Represents a single audit log entry."""
    
    # Required fields
    timestamp: str
    component: str
    action: str
    result: str
    
    # Optional fields
    input_data: dict[str, Any] | None = None
    output_data: dict[str, Any] | None = None
    error: str | None = None
    duration_ms: int | None = None
    dry_run: bool = False
    
    # Class variables (not instance fields)
    VALID_COMPONENTS: ClassVar[list[str]] = [
        'gmail_watcher',
        'filesystem_watcher',
        'orchestrator',
        'claude_interface',
        'action_executor',
        'watchdog',
        'system',
    ]
    
    VALID_RESULTS: ClassVar[list[str]] = [
        'success',
        'failure',
        'skipped',
        'retry',
        'pending_approval',
    ]
    
    def to_json_line(self) -> str:
        ...
    
    @classmethod
    def from_json_line(cls, line: str) -> 'LogEntry':
        ...
    
    def mask_sensitive(self) -> 'LogEntry':
        ...
    
    def validate(self) -> list[str]:
        ...
```

---

## Helper Function for Recursive Masking

```python
def _mask_dict_values(data: dict[str, Any]) -> dict[str, Any]:
    """Recursively mask sensitive data in a dictionary.

    Args:
        data: Dictionary that may contain sensitive strings.

    Returns:
        New dictionary with string values masked.
    """
    result: dict[str, Any] = {}
    for key, value in data.items():
        if isinstance(value, str):
            result[key] = mask_sensitive_data(value)
        elif isinstance(value, dict):
            result[key] = _mask_dict_values(value)
        elif isinstance(value, list):
            result[key] = _mask_list_values(value)
        else:
            result[key] = value
    return result


def _mask_list_values(data: list[Any]) -> list[Any]:
    """Recursively mask sensitive data in a list.

    Args:
        data: List that may contain sensitive strings.

    Returns:
        New list with string values masked.
    """
    result: list[Any] = []
    for item in data:
        if isinstance(item, str):
            result.append(mask_sensitive_data(item))
        elif isinstance(item, dict):
            result.append(_mask_dict_values(item))
        elif isinstance(item, list):
            result.append(_mask_list_values(item))
        else:
            result.append(item)
    return result
```

---

## Tests to Implement

### tests/unit/test_log_entry.py

```python
"""Tests for LogEntry data model."""

import json

import pytest

from ai_employee.models.log_entry import LogEntry
```

### Test Classes and Methods

```python
class TestLogEntryCreation:
    """Tests for LogEntry instantiation."""

    def test_create_with_required_fields(self) -> None:
        """Test creating entry with only required fields."""

    def test_create_with_all_fields(self) -> None:
        """Test creating entry with all fields specified."""

    def test_default_values(self) -> None:
        """Test that optional fields have correct defaults."""

    def test_input_data_accepts_dict(self) -> None:
        """Test that input_data accepts a dictionary."""

    def test_output_data_accepts_dict(self) -> None:
        """Test that output_data accepts a dictionary."""


class TestLogEntryToJsonLine:
    """Tests for to_json_line method."""

    def test_to_json_line_valid_json(self) -> None:
        """Test that output is valid JSON."""

    def test_to_json_line_no_trailing_newline(self) -> None:
        """Test that output has no trailing newline."""

    def test_to_json_line_compact_format(self) -> None:
        """Test that output is compact (no extra whitespace)."""

    def test_to_json_line_includes_all_fields(self) -> None:
        """Test that all fields are included in output."""

    def test_to_json_line_renames_input_data_to_input(self) -> None:
        """Test that input_data becomes 'input' in JSON."""

    def test_to_json_line_renames_output_data_to_output(self) -> None:
        """Test that output_data becomes 'output' in JSON."""

    def test_to_json_line_handles_none_values(self) -> None:
        """Test that None values become null in JSON."""

    def test_to_json_line_handles_nested_dicts(self) -> None:
        """Test serialization of nested dictionaries."""


class TestLogEntryFromJsonLine:
    """Tests for from_json_line class method."""

    def test_from_json_line_valid(self) -> None:
        """Test parsing a valid JSON line."""

    def test_from_json_line_roundtrip(self) -> None:
        """Test that from_json_line(to_json_line()) returns equivalent entry."""

    def test_from_json_line_maps_input_to_input_data(self) -> None:
        """Test that 'input' in JSON becomes input_data."""

    def test_from_json_line_maps_output_to_output_data(self) -> None:
        """Test that 'output' in JSON becomes output_data."""

    def test_from_json_line_handles_missing_optional_fields(self) -> None:
        """Test parsing JSON with missing optional fields."""

    def test_from_json_line_invalid_json_raises(self) -> None:
        """Test that invalid JSON raises ValueError."""

    def test_from_json_line_missing_required_raises(self) -> None:
        """Test that missing required fields raises ValueError."""

    def test_from_json_line_handles_null_values(self) -> None:
        """Test parsing JSON with null values."""


class TestLogEntryMaskSensitive:
    """Tests for mask_sensitive method."""

    def test_mask_sensitive_returns_new_instance(self) -> None:
        """Test that mask_sensitive returns a new LogEntry."""

    def test_mask_sensitive_does_not_modify_original(self) -> None:
        """Test that original entry is not modified."""

    def test_mask_sensitive_masks_email_in_input_data(self) -> None:
        """Test that emails in input_data are masked."""

    def test_mask_sensitive_masks_email_in_output_data(self) -> None:
        """Test that emails in output_data are masked."""

    def test_mask_sensitive_masks_email_in_error(self) -> None:
        """Test that emails in error field are masked."""

    def test_mask_sensitive_handles_nested_dicts(self) -> None:
        """Test masking in nested dictionaries."""

    def test_mask_sensitive_handles_lists(self) -> None:
        """Test masking in lists."""

    def test_mask_sensitive_preserves_non_string_values(self) -> None:
        """Test that numbers, booleans, etc. are preserved."""

    def test_mask_sensitive_handles_none_values(self) -> None:
        """Test that None values don't cause errors."""


class TestLogEntryValidate:
    """Tests for validate method."""

    def test_validate_valid_entry(self) -> None:
        """Test that valid entry returns empty list."""

    def test_validate_invalid_component(self) -> None:
        """Test that invalid component is caught."""

    def test_validate_invalid_result(self) -> None:
        """Test that invalid result is caught."""

    def test_validate_empty_timestamp(self) -> None:
        """Test that empty timestamp is caught."""

    def test_validate_empty_action(self) -> None:
        """Test that empty action is caught."""

    def test_validate_multiple_errors(self) -> None:
        """Test that multiple errors are all reported."""


class TestLogEntryClassVariables:
    """Tests for class-level constants."""

    def test_valid_components_contains_expected(self) -> None:
        """Test that VALID_COMPONENTS has all expected values."""

    def test_valid_results_contains_expected(self) -> None:
        """Test that VALID_RESULTS has all expected values."""

    def test_class_variables_are_lists(self) -> None:
        """Test that class variables are lists (not accidentally instance vars)."""
```

---

## Completion Checklist

- [ ] `src/ai_employee/models/log_entry.py` has module-level docstring
- [ ] `LogEntry` dataclass defined with all fields
- [ ] Class variables `VALID_COMPONENTS` and `VALID_RESULTS` defined with `ClassVar`
- [ ] `to_json_line()` method implemented (compact JSON, no newline)
- [ ] `from_json_line()` classmethod implemented (handles field mapping)
- [ ] `mask_sensitive()` method implemented (returns new instance)
- [ ] `validate()` method implemented (returns list of errors)
- [ ] Helper functions `_mask_dict_values` and `_mask_list_values` implemented
- [ ] All methods have type hints (parameters + return)
- [ ] All methods have Google-style docstrings
- [ ] Imports from `ai_employee.utils.security` work correctly
- [ ] `tests/unit/test_log_entry.py` created with module docstring
- [ ] All test methods have docstrings
- [ ] Roundtrip test: `from_json_line(entry.to_json_line())` works
- [ ] All tests pass: `uv run pytest tests/unit/test_log_entry.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/models/log_entry.py tests/unit/test_log_entry.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/models/log_entry.py`
- [ ] No print() statements
- [ ] No bare except: clauses
- [ ] Single quotes used throughout
- [ ] Git commit: `feat(models): LogEntry dataclass with JSON serialization`
```
