"""Centralized logging configuration with dual-output support.

Provides setup_logging(), JSONLFileHandler, and LogWriter.
"""

import json
import logging
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_employee.models.log_entry import LogEntry
from ai_employee.utils.security import mask_sensitive_data


class LogWriter:
    """High-level API for writing structured audit log entries.

    Example:
        >>> writer = LogWriter(vault_path=Path('/vault'))
        >>> writer.log_action(
        ...     component='gmail_watcher',
        ...     action='poll_gmail',
        ...     result='success',
        ... )
    """

    def __init__(self, vault_path: Path) -> None:
        """Initialize the LogWriter."""
        ...

    def log_action(
        self,
        component: str,
        action: str,
        result: str,
        input_data: dict[str, Any] | None = None,
        output_data: dict[str, Any] | None = None,
        error: str | None = None,
        duration_ms: int | None = None,
        dry_run: bool = False,
    ) -> LogEntry:
        """Record a structured audit log entry. Returns masked LogEntry."""
        ...

    def get_recent_entries(
        self,
        count: int = 20,
        date: datetime | None = None,
    ) -> list[LogEntry]:
        """Read the most recent log entries from a day's log file."""
        ...