"""Approval handler for creating structured approval request files."""

import logging
from pathlib import Path
from typing import Any

from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


class ApprovalHandler:
    """Creates properly formatted approval request files in /Pending_Approval."""

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None: ...

    def create_approval_request(
        self,
        action_type: str,
        task_file: str,
        plan_file: str,
        details: dict[str, Any],
    ) -> Path:
        """Create an approval request file in /Pending_Approval.

        Args:
            action_type: Type of action (e.g., 'send_email').
            task_file: Name of the source task file.
            plan_file: Name of the associated plan file.
            details: Dict with action details (description, risk_level, etc.).

        Returns:
            Path to the created approval file.
        """
        ...