"""Claude Code subprocess interface for AI reasoning."""

import logging
from dataclasses import dataclass
from typing import Any

from ai_employee.exceptions import ConfigurationError, ReasoningError, TransientError
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


@dataclass
class ReasoningResult:
    """Result from Claude reasoning about a task.

    Attributes:
        plan_content: Markdown content for the plan file.
        approval_requests: List of approval request data dicts.
            Each dict contains at minimum 'action_type' and 'description'.
        raw_response: Raw Claude output string.
        duration_ms: Time taken for reasoning in milliseconds.
    """

    plan_content: str
    approval_requests: list[dict[str, Any]]
    raw_response: str
    duration_ms: int


class ClaudeInterface:
    """Wrapper for invoking Claude Code as a subprocess."""

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        timeout: int = 300,
    ) -> None: ...

    def is_available(self) -> bool:
        """Check if claude CLI is available."""
        ...

    def reason_about_task(
        self, task_content: str, task_type: str,
    ) -> ReasoningResult:
        """Invoke Claude to reason about a task.

        Args:
            task_content: Full Markdown content of the task file.
            task_type: Type of task ('email', 'file', 'system_alert').

        Returns:
            ReasoningResult with plan content and approval requests.

        Raises:
            ReasoningError: If Claude fails to produce a valid response.
            TransientError: If timeout or temporary failure occurs.
            ConfigurationError: If Claude CLI is not installed.
        """
        ...