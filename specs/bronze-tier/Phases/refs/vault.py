"""Vault manager for file-based state machine operations."""

import logging
import os
import tempfile
from pathlib import Path
from typing import Any

from ai_employee.exceptions import VaultError
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import (
    parse_frontmatter,
    generate_frontmatter,
    update_frontmatter,
)

logger = logging.getLogger(__name__)

FOLDER_NAMES: list[str] = [
    'Inbox', 'Needs_Action', 'Plans', 'Pending_Approval',
    'Approved', 'In_Progress', 'Done', 'Rejected', 'Logs', 'Config',
]

STATUS_MAP: dict[str, str] = {
    'Inbox': 'pending', 'Needs_Action': 'needs_action',
    'Plans': 'planned', 'Pending_Approval': 'pending_approval',
    'Approved': 'approved', 'In_Progress': 'in_progress',
    'Done': 'done', 'Rejected': 'rejected',
}

VALID_TRANSITIONS: dict[str, list[str]] = {
    'Inbox': ['Needs_Action'],
    'Needs_Action': ['Plans', 'Rejected'],
    'Plans': ['Pending_Approval'],
    'Pending_Approval': ['Approved', 'Rejected'],
    'Approved': ['In_Progress'],
    'In_Progress': ['Done', 'Needs_Action'],
    'Done': [], 'Rejected': [],
}

class VaultManager:
    """Manages the vault file structure and enforces state machine transitions."""

    def __init__(self, vault_path: Path, log_writer: LogWriter | None = None) -> None:
        self._vault_path = vault_path.resolve()
        self._log_writer = log_writer

    @property
    def vault_path(self) -> Path:
        return self._vault_path

    def create_structure(self) -> None: ...
    def validate_structure(self) -> list[str]: ...
    def get_folder(self, folder_name: str) -> Path: ...
    def move_task(self, filename: str, from_folder: str, to_folder: str) -> Path: ...
    def _atomic_write(self, filepath: Path, content: str) -> None: ...
    def write_task_file(self, filename: str, content: str, folder: str) -> Path: ...
    def read_task_file(self, filename: str, folder: str) -> str: ...
    def scan_folder(self, folder: str, sort_by_priority: bool = False) -> list[Path]: ...
    def count_files(self, folder: str) -> int: ...
    def write_dashboard(self, content: str) -> Path: ...
    def write_system_health(self, content: str) -> Path: ...
    def read_company_handbook(self) -> str: ...
    def read_business_goals(self) -> str: ...
    def get_handbook_mtime(self) -> float | None: ...