

"""Data model for structured audit log entries.

This module defines the LogEntry dataclass used throughout the AI Employee
system for audit logging. Each entry represents a single action and is
serialized to JSONL format (one JSON object per line).
"""

from dataclasses import dataclass
from typing import Any, ClassVar
import json

from ai_employee.utils.security import mask_sensitive_data


def _mask_dict_values(data: dict[str, Any]) -> dict[str, Any]:
    """Recursively mask sensitive data in a dictionary."""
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
    """Recursively mask sensitive data in a list."""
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
        """Serialize the log entry to a single JSON line.

        Returns:
            Compact JSON string (no trailing newline).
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
        """
        try:
            data = json.loads(line.strip())
        except json.JSONDecodeError as e:
            raise ValueError(f'Invalid JSON: {e}') from e

        required = ['timestamp', 'component', 'action', 'result']
        missing = [f for f in required if f not in data]
        if missing:
            raise ValueError(f'Missing required fields: {", ".join(missing)}')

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
        """Return a copy with sensitive data masked.

        Returns:
            New LogEntry with masked sensitive data.
        """
        masked_input = _mask_dict_values(self.input_data) if self.input_data else self.input_data
        masked_output = _mask_dict_values(self.output_data) if self.output_data else self.output_data
        masked_error = mask_sensitive_data(self.error) if self.error else self.error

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
        """
        errors: list[str] = []
        if self.component not in self.VALID_COMPONENTS:
            errors.append(
                f'Invalid component: {self.component!r}. '
                f'Must be one of: {", ".join(self.VALID_COMPONENTS)}'
            )
        if self.result not in self.VALID_RESULTS:
            errors.append(
                f'Invalid result: {self.result!r}. '
                f'Must be one of: {", ".join(self.VALID_RESULTS)}'
            )
        if not self.timestamp:
            errors.append('timestamp must not be empty')
        if not self.action:
            errors.append('action must not be empty')
        return errors