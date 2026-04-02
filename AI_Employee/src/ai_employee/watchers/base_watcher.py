"""Abstract base class for event watchers.

This module defines BaseWatcher — the abstract base class that all
watchers in the AI Employee system inherit from. It provides a
common run loop with error handling, graceful shutdown, and system
alert creation.

Watchers are long-running components that detect external events
and create task files in the vault for the orchestrator to process.

Watcher Hierarchy:
    BaseWatcher (ABC)
    ├── GmailWatcher       — Polls Gmail for new emails
    └── FilesystemWatcher  — Watches drop folder for new files

Error Handling:
    - TransientError: Log and retry next cycle
    - AuthenticationError: Create system alert, continue
    - Other exceptions: Create system alert, continue

Usage:
    >>> class MyWatcher(BaseWatcher):
    ...     def check_for_updates(self) -> list[Any]:
    ...         return []
    ...     def create_action_file(self, item: Any) -> Path:
    ...         return Path('task.md')
    ...
    >>> watcher = MyWatcher(vault_manager, log_writer, check_interval=60)
    >>> watcher.run()  # Blocks until stop() called
"""

import logging
import time
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ai_employee.exceptions import AuthenticationError, TransientError
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import VaultManager


class BaseWatcher(ABC):
    """Abstract base class for all event watchers.

    Watchers are long-running components that detect external events
    (new emails, dropped files, etc.) and create task files in the
    vault for the orchestrator to process.

    The base class provides:
    - A run loop with configurable check interval
    - Error handling for transient, authentication, and unexpected errors
    - Graceful shutdown via stop()
    - System alert creation for critical errors
    - Interruptible sleep to allow fast shutdown

    Subclasses must implement:
    - check_for_updates(): Detect new items to process
    - create_action_file(): Create a vault task file from a detected item

    Error Handling Strategy:
    - TransientError: Log warning, continue to next cycle (will retry)
    - AuthenticationError: Create system alert, continue (needs human fix)
    - Any other Exception: Log error, create system alert, continue

    The watcher never crashes — it logs errors and keeps running.
    Only stop() or a KeyboardInterrupt will terminate the loop.

    Attributes:
        _vault_manager: VaultManager for file operations.
        _log_writer: LogWriter for audit logging.
        _check_interval: Seconds between checks.
        _running: Whether the run loop is active.
        _component_name: Name of this watcher for logging.

    Example:
        >>> class MyWatcher(BaseWatcher):
        ...     def check_for_updates(self) -> list[dict]:
        ...         return [{'id': '1', 'data': 'test'}]
        ...     def create_action_file(self, item: dict) -> Path:
        ...         return self._vault_manager.write_task_file(...)
        ...
        >>> watcher = MyWatcher(vault_manager, log_writer, check_interval=60)
        >>> watcher.run()  # Blocks until stop() is called
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        check_interval: int = 120,
        component_name: str = 'watcher',
    ) -> None:
        """Initialize the BaseWatcher.

        Args:
            vault_manager: VaultManager instance for file operations.
            log_writer: LogWriter instance for audit logging.
            check_interval: Seconds between update checks. Defaults to 120.
            component_name: Name used in log entries. Defaults to 'watcher'.
        """
        self._vault_manager = vault_manager
        self._log_writer = log_writer
        self._check_interval = check_interval
        self._component_name = component_name
        self._running: bool = False
        self._logger = logging.getLogger(component_name)

    @abstractmethod
    def check_for_updates(self) -> list[Any]:
        """Check for new items to process.

        Subclasses implement this to poll their data source
        (Gmail API, filesystem, etc.) for new items.

        Returns:
            List of new items found. Each item will be passed
            to create_action_file(). Empty list if no new items.
        """

    @abstractmethod
    def create_action_file(self, item: Any) -> Path:
        """Create a task file in the vault for a detected item.

        Subclasses implement this to generate a properly formatted
        Markdown file with frontmatter and write it to the vault.

        Args:
            item: A single item from check_for_updates().

        Returns:
            Path to the created task file.
        """

    def run(self) -> None:
        """Start the watcher's main run loop.

        Runs continuously until stop() is called. Each cycle:
        1. Calls check_for_updates() to find new items
        2. Calls create_action_file() for each item
        3. Logs results
        4. Sleeps for check_interval seconds (interruptible)

        Error handling:
        - TransientError: Logs warning, continues to next cycle
        - AuthenticationError: Creates system alert, continues
        - Other exceptions: Logs error, creates system alert, continues

        The loop never crashes — only stop() or KeyboardInterrupt exits.
        """
        self._running = True
        self._logger.info(
            'Starting %s (interval: %ds)',
            self._component_name,
            self._check_interval,
        )

        while self._running:
            try:
                # 1. Check for updates
                items = self.check_for_updates()

                # 2. Process each item
                for item in items:
                    try:
                        filepath = self.create_action_file(item)
                        self._logger.info('Created action file: %s', filepath.name)
                        self._log_writer.log_action(
                            component=self._component_name,
                            action='create_action_file',
                            result='success',
                            output_data={'file': str(filepath.name)},
                        )
                    except Exception as e:
                        self._logger.error(
                            'Failed to create action file: %s',
                            e,
                        )
                        self._log_writer.log_action(
                            component=self._component_name,
                            action='create_action_file',
                            result='failure',
                            error=str(e),
                        )

                # 3. Log cycle result
                if items:
                    self._logger.info(
                        '%s found %d new item(s)',
                        self._component_name,
                        len(items),
                    )

            except TransientError as e:
                self._logger.warning('Transient error (will retry): %s', e)
                self._log_writer.log_action(
                    component=self._component_name,
                    action='check_for_updates',
                    result='retry',
                    error=str(e),
                )

            except AuthenticationError as e:
                self._logger.error('Authentication error: %s', e)
                self._create_system_alert(
                    title=f'Authentication Error: {self._component_name}',
                    description=str(e),
                    priority='critical',
                )
                self._log_writer.log_action(
                    component=self._component_name,
                    action='check_for_updates',
                    result='failure',
                    error=str(e),
                )

            except Exception as e:
                self._logger.error('Unexpected error: %s', e)
                self._create_system_alert(
                    title=f'Error in {self._component_name}',
                    description=str(e),
                    priority='high',
                )
                self._log_writer.log_action(
                    component=self._component_name,
                    action='check_for_updates',
                    result='failure',
                    error=str(e),
                )

            # 4. Sleep (interruptible)
            if self._running:
                self._sleep_interruptible(self._check_interval)

        self._logger.info('%s stopped', self._component_name)

    def stop(self) -> None:
        """Stop the watcher's run loop.

        Sets _running to False, which causes the run loop to exit
        after the current cycle completes or the sleep is interrupted.
        This method is thread-safe and can be called from another thread.
        """
        self._logger.info('Stopping %s...', self._component_name)
        self._running = False

    @property
    def is_running(self) -> bool:
        """Whether the watcher's run loop is currently active.

        Returns:
            True if the watcher is running, False otherwise.
        """
        return self._running

    def _sleep_interruptible(self, seconds: int) -> None:
        """Sleep for the given duration, checking _running periodically.

        Instead of sleeping for the full duration in one call, sleeps
        in small increments (1 second) and checks _running between each.
        This allows the watcher to respond to stop() within ~1 second
        instead of waiting for the full check_interval.

        Args:
            seconds: Total seconds to sleep.
        """
        for _ in range(seconds):
            if not self._running:
                break
            time.sleep(1)

    def _create_system_alert(
        self,
        title: str,
        description: str,
        priority: str = 'high',
    ) -> Path | None:
        """Create a system alert file in the Needs_Action folder.

        System alerts notify the human operator of critical issues
        that require intervention (auth failures, repeated errors, etc.).

        Args:
            title: Alert title for the filename and heading.
            description: Detailed description of the issue.
            priority: Alert priority level. Defaults to 'high'.

        Returns:
            Path to the created alert file, or None if creation failed.
        """
        timestamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')
        filename = f'ALERT_{self._component_name}_{timestamp}.md'

        metadata = {
            'type': 'system_alert',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'needs_action',
            'priority': priority,
            'source': self._component_name,
            'subject': title,
        }

        body = (
            f'# System Alert: {title}\n'
            '\n'
            f'**Component:** {self._component_name}\n'
            f'**Time:** {metadata["created"]}\n'
            f'**Priority:** {priority}\n'
            '\n'
            '## Description\n'
            '\n'
            f'{description}\n'
            '\n'
            '## Suggested Actions\n'
            '\n'
            '- [ ] Investigate the issue\n'
            '- [ ] Check system logs for details\n'
            '- [ ] Resolve and move this file to Done\n'
        )

        content = generate_frontmatter(metadata, body)

        try:
            filepath = self._vault_manager.write_task_file(
                filename,
                content,
                'Needs_Action',
            )
            self._logger.info('Created system alert: %s', filename)
            return filepath
        except Exception as e:
            self._logger.error('Failed to create system alert: %s', e)
            return None
