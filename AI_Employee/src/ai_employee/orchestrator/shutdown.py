"""Shutdown state preservation for the AI Employee system.

This module provides the ShutdownHandler class that captures
system state on shutdown, enabling clean restarts and
post-mortem debugging.

On shutdown, the handler:
1. Counts files in every vault folder
2. Reads current component statuses from SYSTEM_HEALTH.md
3. Writes SHUTDOWN_STATE.md with full state snapshot
4. Updates SYSTEM_HEALTH.md to show all components stopped
5. Logs the shutdown event

SHUTDOWN_STATE.md Format:
    # Shutdown State
    > Shutdown at: <timestamp>
    > Reason: <reason>

    ## Queue Status
    | Folder | Items |

    ## Components
    | Component | Was Running | PID |

Signal Registration:
    This class does NOT register signal handlers. Signal
    registration is handled by __main__.py (Task 6.1).
    This class only provides handle_shutdown().

Usage:
    >>> from ai_employee.orchestrator.shutdown import ShutdownHandler
    >>>
    >>> handler = ShutdownHandler(vault_manager, log_writer)
    >>> handler.handle_shutdown(reason='SIGINT received')
    True
"""

import logging
from datetime import UTC, datetime

from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import FOLDER_NAMES, VaultManager

logger = logging.getLogger('shutdown')


class ShutdownHandler:
    """Handles graceful shutdown with state preservation.





    When the system shuts down (via signal, manual stop, or error),


    this handler captures the current state and writes it to


    SHUTDOWN_STATE.md for post-mortem analysis and clean restart.





    The handler:


    1. Counts files in every vault folder


    2. Reads current component statuses from SYSTEM_HEALTH.md


    3. Generates SHUTDOWN_STATE.md with full state snapshot


    4. Updates SYSTEM_HEALTH.md to mark all components as stopped


    5. Logs the shutdown event





    This class does NOT register signal handlers - that is done


    by the entry point (__main__.py). This class only provides


    the handle_shutdown() method.





    Attributes:


        _vault_manager: VaultManager for file operations.


        _log_writer: LogWriter for audit logging.





    Example:


        >>> handler = ShutdownHandler(vault_manager, log_writer)


        >>> handler.handle_shutdown(reason='SIGINT received')


        True


    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Initialize the ShutdownHandler.

        Args:
            vault_manager: VaultManager instance for file operations.
            log_writer: LogWriter instance for audit logging.
        """
        self._vault_manager = vault_manager
        self._log_writer = log_writer
        self._logger = logging.getLogger('shutdown')

    def handle_shutdown(
        self,
        reason: str = 'Unknown',
        components: list[dict[str, str]] | None = None,
    ) -> bool:
        """Execute the full shutdown state preservation pipeline.

        Captures current vault state, writes SHUTDOWN_STATE.md,
        updates SYSTEM_HEALTH.md, and logs the event.

        Args:
            reason: Human-readable shutdown reason
                (e.g., 'SIGINT received', 'Manual stop', 'Fatal error').
            components: Optional list of component status dicts with
                keys: name, was_running, pid. If None, reads from
                SYSTEM_HEALTH.md.

        Returns:
            True if shutdown state was saved successfully,
            False if any error occurred (still attempts all steps).
        """
        self._logger.info('Shutdown initiated: %s', reason)
        success = True
        now = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')

        # 1. Get folder counts
        try:
            folder_counts = self._get_folder_counts()
        except Exception as e:
            self._logger.error('Failed to get folder counts: %s', e)
            folder_counts = {}
            success = False

        # 2. Get component statuses
        if components is None:
            try:
                components = self._get_component_statuses()
            except Exception as e:
                self._logger.error('Failed to get component statuses: %s', e)
                components = []
                success = False

        # 3. Generate and write SHUTDOWN_STATE.md
        try:
            content = self._generate_shutdown_state(
                reason=reason,
                timestamp=now,
                folder_counts=folder_counts,
                components=components,
            )
            shutdown_path = self._vault_manager.vault_path / 'SHUTDOWN_STATE.md'
            shutdown_path.write_text(content, encoding='utf-8')
            self._logger.info('SHUTDOWN_STATE.md written')
        except Exception as e:
            self._logger.error('Failed to write SHUTDOWN_STATE.md: %s', e)
            success = False

        # 4. Update SYSTEM_HEALTH.md
        try:
            self._update_system_health_stopped(now)
            self._logger.info('SYSTEM_HEALTH.md updated (all stopped)')
        except Exception as e:
            self._logger.error('Failed to update SYSTEM_HEALTH.md: %s', e)
            success = False

        # 5. Log shutdown event
        try:
            self._log_shutdown(reason, now, folder_counts)
        except Exception as e:
            self._logger.error('Failed to log shutdown event: %s', e)
            success = False

        self._logger.info('Shutdown complete (success=%s)', success)
        return success

    def _generate_shutdown_state(
        self,
        reason: str,
        timestamp: str,
        folder_counts: dict[str, int],
        components: list[dict[str, str]],
    ) -> str:
        """Build the SHUTDOWN_STATE.md content string.

        Args:
            reason: Shutdown reason string.
            timestamp: ISO 8601 shutdown timestamp.
            folder_counts: Dict mapping folder names to file counts.
            components: List of component status dicts.

        Returns:
            Complete Markdown content for SHUTDOWN_STATE.md.
        """
        lines = [
            '# Shutdown State\n',
            f'> Shutdown at: {timestamp}',
            f'> Reason: {reason}\n',
            '## Queue Status\n',
            '| Folder | Items |',
            '|--------|-------|',
        ]

        for folder, count in folder_counts.items():
            lines.append(f'| {folder} | {count} |')

        lines.append('')
        lines.append('## Components\n')
        lines.append('| Component | Was Running | PID |')
        lines.append('|-----------|-------------|-----|')

        for comp in components:
            lines.append(
                f'| {comp.get("name", "Unknown")} '
                f'| {comp.get("was_running", "Unknown")} '
                f'| {comp.get("pid", "-")} |'
            )

        lines.append('')
        lines.append('## Notes\n')
        lines.append(
            'This file is generated automatically on shutdown. '
            'It can be used to verify state before restart.\n'
        )

        return '\n'.join(lines) + '\n'

    def _get_folder_counts(self) -> dict[str, int]:
        """Count files in each vault folder.

        Returns:
            Dict mapping folder names to file counts.
            Excludes Logs and Config folders.
        """
        counts: dict[str, int] = {}
        state_folders = [f for f in FOLDER_NAMES if f not in ('Logs', 'Config')]
        for folder in state_folders:
            try:
                counts[folder] = self._vault_manager.count_files(folder)
            except Exception as e:
                self._logger.warning(
                    'Failed to count files in %s: %s',
                    folder,
                    e,
                )
                counts[folder] = 0
        return counts

    def _get_component_statuses(self) -> list[dict[str, str]]:
        """Read component statuses from SYSTEM_HEALTH.md.

        Parses the existing SYSTEM_HEALTH.md table to extract
        component names, statuses, and PIDs.

        Returns:
            List of dicts with keys: name, was_running, pid.
        """
        health_path = self._vault_manager.vault_path / 'SYSTEM_HEALTH.md'
        components: list[dict[str, str]] = []

        if not health_path.exists():
            return components

        try:
            content = health_path.read_text(encoding='utf-8')
            in_table = False
            for line in content.split('\n'):
                if '|' in line and 'Component' in line:
                    in_table = True
                    continue
                if in_table and '|---' in line:
                    continue
                if in_table and '|' in line:
                    parts = [p.strip() for p in line.split('|')]
                    parts = [p for p in parts if p]
                    if len(parts) >= 3:
                        status = parts[1] if len(parts) > 1 else 'Unknown'
                        was_running = 'Yes' if '🟢' in status or '🟡' in status else 'No'
                        components.append(
                            {
                                'name': parts[0],
                                'was_running': was_running,
                                'pid': parts[2] if len(parts) > 2 else '-',
                            }
                        )
                elif in_table and '|' not in line:
                    break
        except Exception as e:
            self._logger.warning(
                'Failed to parse SYSTEM_HEALTH.md: %s',
                e,
            )

        return components

    def _update_system_health_stopped(self, timestamp: str) -> None:
        """Update SYSTEM_HEALTH.md to mark all components as stopped.

        Rewrites the file with all components showing '⚪ Not Started'
        status, PID as -, and the shutdown timestamp.

        Args:
            timestamp: ISO 8601 timestamp of the shutdown.
        """
        # Read existing components or use defaults
        components = self._get_component_statuses()
        if not components:
            components = [
                {'name': 'Gmail Watcher', 'was_running': 'No', 'pid': '-'},
                {'name': 'File Watcher', 'was_running': 'No', 'pid': '-'},
                {'name': 'Orchestrator', 'was_running': 'No', 'pid': '-'},
            ]

        lines = [
            '# System Health\n',
            f'> Last checked: {timestamp}\n',
            '| Component | Status | PID | Last Seen | Restarts |',
            '|-----------|--------|-----|-----------|----------|',
        ]

        for comp in components:
            lines.append(f'| {comp["name"]} | ⚪ Not Started | - | {timestamp} | 0 |')

        lines.append('')
        lines.append('## Recent Events')
        lines.append(f'- [{timestamp}] System shutdown')
        lines.append('')

        content = '\n'.join(lines) + '\n'

        health_path = self._vault_manager.vault_path / 'SYSTEM_HEALTH.md'
        health_path.write_text(content, encoding='utf-8')

    def _log_shutdown(
        self,
        reason: str,
        timestamp: str,
        folder_counts: dict[str, int],
    ) -> None:
        """Write shutdown event to the audit log.

        Args:
            reason: Shutdown reason string.
            timestamp: ISO 8601 shutdown timestamp.
            folder_counts: Dict of folder names to file counts.
        """
        self._log_writer.log_action(
            component='shutdown',
            action='system_shutdown',
            result='success',
            input_data={'reason': reason, 'timestamp': timestamp},
            output_data={'folder_counts': folder_counts},
        )
