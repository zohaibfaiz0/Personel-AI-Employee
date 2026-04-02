"""Abstract base class for event watchers."""

import logging
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_employee.exceptions import AuthenticationError, TransientError
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import VaultManager


class BaseWatcher(ABC):
    """Abstract base class for all event watchers."""

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        check_interval: int = 120,
        component_name: str = 'watcher',
    ) -> None:
        """Initialize the BaseWatcher."""
        self._vault_manager = vault_manager
        self._log_writer = log_writer
        self._check_interval = check_interval
        self._component_name = component_name
        self._running: bool = False
        self._logger = logging.getLogger(component_name)

    @abstractmethod
    def check_for_updates(self) -> list[Any]:
        """Check for new items to process. Returns list of items."""

    @abstractmethod
    def create_action_file(self, item: Any) -> Path:
        """Create a task file for a detected item. Returns file path."""

    def run(self) -> None:
        """Main run loop: check → process → sleep → repeat."""
        self._running = True
        # ... full loop with error handling ...

    def stop(self) -> None:
        """Stop the run loop."""
        self._running = False

    @property
    def is_running(self) -> bool:
        """Whether the run loop is active."""
        return self._running

    def _sleep_interruptible(self, seconds: int) -> None:
        """Sleep in 1-second increments, checking _running."""
        for _ in range(seconds):
            if not self._running:
                break
            time.sleep(1)

    def _create_system_alert(
        self, title: str, description: str, priority: str = 'high',
    ) -> Path | None:
        """Create alert file in Needs_Action."""
        ...