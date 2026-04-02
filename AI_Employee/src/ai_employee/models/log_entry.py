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

import json
from dataclasses import dataclass
from typing import Any, ClassVar, cast

from ai_employee.utils.security import mask_sensitive_data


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
            typed_value = cast('dict[str, Any]', value)
            result[key] = _mask_dict_values(typed_value)
        elif isinstance(value, list):
            typed_value = cast('list[Any]', value)
            result[key] = _mask_list_values(typed_value)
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
            typed_item = cast('dict[str, Any]', item)
            result.append(_mask_dict_values(typed_item))
        elif isinstance(item, list):
            typed_item = cast('list[Any]', item)
            result.append(_mask_list_values(typed_item))
        else:
            result.append(item)
    return result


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
        data: dict[str, Any] = {
            'timestamp': self.timestamp,
            'component': self.component,
            'action': self.action,
            'result': self.result,
            'input': self.input_data,
            'output': self.output_data,
            'error': self.error,
            'duration_ms': self.duration_ms,
            'dry_run': self.dry_run,
        }
        return json.dumps(data, separators=(',', ':'))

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
        try:
            data = json.loads(line)
        except json.JSONDecodeError as e:
            raise ValueError(f'Invalid JSON: {e}') from e

        # Check for required fields
        required_fields = ['timestamp', 'component', 'action', 'result']
        missing_fields = [field for field in required_fields if field not in data]
        if missing_fields:
            raise ValueError(f'Missing required fields: {missing_fields}')

        # Map 'input' to 'input_data' and 'output' to 'output_data'
        return cls(
            timestamp=data['timestamp'],
            component=data['component'],
            action=data['action'],
            result=data['result'],
            input_data=data.get('input'),
            output_data=data.get('output'),
            error=data.get('error'),
            duration_ms=data.get('duration_ms'),
            dry_run=data.get('dry_run', False),
        )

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
        masked_input: dict[str, Any] | None = None
        masked_output: dict[str, Any] | None = None
        masked_error: str | None = None

        if self.input_data is not None:
            masked_input = _mask_dict_values(self.input_data)

        if self.output_data is not None:
            masked_output = _mask_dict_values(self.output_data)

        if self.error is not None:
            masked_error = mask_sensitive_data(self.error)

        return LogEntry(
            timestamp=self.timestamp,
            component=self.component,
            action=self.action,
            result=self.result,
            input_data=masked_input,
            output_data=masked_output,
            error=masked_error,
            duration_ms=self.duration_ms,
            dry_run=self.dry_run,
        )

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
        errors: list[str] = []

        # Check timestamp is not empty
        if not self.timestamp:
            errors.append('timestamp cannot be empty')

        # Check action is not empty
        if not self.action:
            errors.append('action cannot be empty')

        # Check component is valid
        if self.component not in self.VALID_COMPONENTS:
            errors.append(
                f'Invalid component: {self.component}. Must be one of: {self.VALID_COMPONENTS}'
            )

        # Check result is valid
        if self.result not in self.VALID_RESULTS:
            errors.append(f'Invalid result: {self.result}. Must be one of: {self.VALID_RESULTS}')

        return errors
