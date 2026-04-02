"""Watchdog process monitor for the AI Employee system.

This module provides the Watchdog class that monitors system
components, detects crashed processes via PID checking, and
manages automatic restarts with configurable limits.

Features:
    - PID-based process health checking (cross-platform)
    - Automatic restart with configurable max attempts
    - Restart windowing (max N restarts within M seconds)
    - SYSTEM_HEALTH.md generation for dashboard consumption
    - Critical system alerts when components fail permanently

SYSTEM_HEALTH.md Format:
    Written to vault root after every check cycle.
    Parsed by DashboardGenerator for the System Status section.

    | Component | Status | PID | Last Seen | Restarts |
    |-----------|--------|-----|-----------|----------|
    | Gmail Watcher | 🟢 Running | 12345 | <timestamp> | 0 |

Status Values:
    🟢 Running    — PID alive, no recent restarts
    🟡 Degraded   — PID alive but restarted recently
    🔴 Stopped    — PID not found
    🔴 Failed     — Exceeded max restarts
    ⚪ Not Started — Never been started

Usage:
    >>> from ai_employee.orchestrator.watchdog import Watchdog
    >>>
    >>> watchdog = Watchdog(vault_manager, log_writer)
    >>> watchdog.register_process(
    ...     name='Gmail Watcher',
    ...     start_command=['python', '-m', 'ai_employee.watchers.gmail'],
    ...     pid_file=Path('.internal/gmail.pid'),
    ...     pid=12345,
    ... )
    >>> watchdog.run()  # Blocks until stop()
"""

import logging
import os
import subprocess
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ai_employee.exceptions import VaultError
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import VaultManager

logger = logging.getLogger('watchdog')


@dataclass
class ProcessInfo:
    """Information about a monitored process.

    Tracks the state, PID, restart history, and start command
    for a single system component managed by the Watchdog.

    Attributes:
        name: Human-readable name (e.g., 'Gmail Watcher').
        start_command: Command list to start/restart the process.
        pid_file: Path to the PID file for this component.
        pid: Current process ID, or None if not running.
        status: Current status string (e.g., '🟢 Running').
        last_seen: ISO timestamp of last successful health check.
        restart_count: Number of restarts in the current window.
        restart_timestamps: Datetime list for restart windowing.
        last_error: Most recent error message, or None.

    Example:
        >>> info = ProcessInfo(
        ...     name='Gmail Watcher',
        ...     start_command=['python', '-m', 'ai_employee.watchers.gmail_watcher'],
        ...     pid_file=Path('vault/.internal/gmail_watcher.pid'),
        ... )
    """

    name: str
    start_command: list[str]
    pid_file: Path
    pid: int | None = None
    status: str = '⚪ Not Started'
    last_seen: str = 'never'
    restart_count: int = 0
    restart_timestamps: list[datetime] = field(default_factory=list)  # pyright: ignore[reportUnknownVariableType]
    last_error: str | None = None


class Watchdog:
    """Monitors system components and restarts crashed processes.

    The watchdog runs a continuous loop checking registered processes
    via PID. When a process is found dead:
    1. Attempts to restart it via subprocess
    2. Tracks restart count within a configurable time window
    3. If max restarts exceeded, creates a critical system alert
       in /Needs_Action and marks the component as Failed

    SYSTEM_HEALTH.md is updated after every check cycle with
    current component statuses.

    Attributes:
        _vault_manager: VaultManager for file operations.
        _log_writer: LogWriter for audit logging.
        _processes: Dict mapping process name to ProcessInfo.
        _check_interval: Seconds between health checks.
        _max_restarts: Max restart attempts within the window.
        _restart_window: Seconds for the restart counting window.
        _running: Whether the watchdog loop is active.

    Example:
        >>> watchdog = Watchdog(vault_manager, log_writer)
        >>> watchdog.register_process(
        ...     name='Gmail Watcher',
        ...     start_command=['python', '-m', 'ai_employee.watchers.gmail'],
        ...     pid_file=Path('.internal/gmail.pid'),
        ... )
        >>> watchdog.run()  # Blocks until stop() called
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        check_interval: int = 60,
        max_restarts: int = 3,
        restart_window: int = 600,
    ) -> None:
        """Initialize the Watchdog.

        Args:
            vault_manager: VaultManager instance for file operations.
            log_writer: LogWriter instance for audit logging.
            check_interval: Seconds between health check cycles.
                Defaults to 60.
            max_restarts: Maximum restart attempts within
                restart_window before giving up. Defaults to 3.
            restart_window: Seconds for the restart counting window.
                Defaults to 600 (10 minutes).
        """
        self._vault_manager = vault_manager
        self._log_writer = log_writer
        self._processes: dict[str, ProcessInfo] = {}
        self._check_interval = check_interval
        self._max_restarts = max_restarts
        self._restart_window = restart_window
        self._running = False
        self._logger = logging.getLogger('watchdog')

    def register_process(
        self,
        name: str,
        start_command: list[str],
        pid_file: Path,
        pid: int | None = None,
    ) -> None:
        """Register a process for monitoring.

        If a PID is provided, the process is assumed to already
        be running. If not, status is set to 'Not Started'.

        Args:
            name: Human-readable process name.
            start_command: Command list to start/restart the process.
            pid_file: Path to the PID file (relative to vault).
            pid: Current PID if already running. Defaults to None.
        """
        if not pid_file.is_absolute():
            pid_file = self._vault_manager.vault_path / pid_file

        info = ProcessInfo(
            name=name,
            start_command=start_command,
            pid_file=pid_file,
            pid=pid,
        )

        if pid is not None and self._is_process_running(pid):
            info.status = '🟢 Running'
            info.last_seen = datetime.now(UTC).strftime(
                '%Y-%m-%dT%H:%M:%SZ',
            )

        self._processes[name] = info
        self._logger.info('Registered process: %s (PID: %s)', name, pid)

    def run(self) -> None:
        """Run the watchdog monitoring loop.

        Continuously checks all registered processes at
        check_interval. Updates SYSTEM_HEALTH.md after each
        check cycle. Exits when stop() is called.
        """
        self._running = True
        self._logger.info(
            'Watchdog started (interval=%ds, max_restarts=%d, window=%ds)',
            self._check_interval,
            self._max_restarts,
            self._restart_window,
        )

        # Create initial SYSTEM_HEALTH.md on startup
        self._update_system_health()

        try:
            while self._running:
                self.check_all()
                self._update_system_health()

                for _ in range(self._check_interval):
                    if not self._running:
                        break
                    time.sleep(1)
        finally:
            self._logger.info('Watchdog stopped')

    def stop(self) -> None:
        """Stop the watchdog monitoring loop.

        Sets _running to False. The run() loop will exit
        after the current sleep interval completes.
        """
        self._logger.info('Watchdog stop requested')
        self._running = False

    def check_all(self) -> dict[str, str]:
        """Check all registered processes and return their statuses.

        For each registered process:
        - Checks if the PID is still alive
        - If dead and under max restarts: attempts restart
        - If dead and over max restarts: creates system alert
        - Updates ProcessInfo with current status

        Returns:
            Dict mapping process names to status strings.
        """
        statuses: dict[str, str] = {}

        for name, info in self._processes.items():
            try:
                self._check_process(info)
            except Exception as e:
                self._logger.error(
                    'Error checking process %s: %s',
                    name,
                    e,
                )
                info.status = '🔴 Stopped'
                info.last_error = str(e)

            statuses[name] = info.status

        return statuses

    def _check_process(self, info: ProcessInfo) -> None:
        """Check a single process and take action if needed.

        If process is running: update last_seen, set status.
        If process is dead: attempt restart or create alert.

        Args:
            info: ProcessInfo for the process to check.
        """
        if info.pid is None:
            return

        if self._is_process_running(info.pid):
            now = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
            info.last_seen = now
            if info.restart_count > 0:
                info.status = '🟡 Degraded'
            else:
                info.status = '🟢 Running'
            return

        self._logger.warning(
            'Process %s (PID %d) is not running',
            info.name,
            info.pid,
        )
        info.status = '🔴 Stopped'

        self._prune_restart_history(info)

        if info.restart_count >= self._max_restarts:
            self._logger.error(
                'Process %s exceeded max restarts (%d) within window',
                info.name,
                self._max_restarts,
            )
            info.status = '🔴 Failed'
            self._create_system_alert(info)
            self._log_writer.log_action(
                component='watchdog',
                action='max_restarts_exceeded',
                result='failure',
                input_data={
                    'process': info.name,
                    'restart_count': info.restart_count,
                },
                error=f'Exceeded max restarts ({self._max_restarts})',
            )
            return

        success = self._restart_process(info)
        if success:
            self._log_writer.log_action(
                component='watchdog',
                action='restart_process',
                result='success',
                input_data={
                    'process': info.name,
                    'restart_count': info.restart_count,
                },
            )
        else:
            self._log_writer.log_action(
                component='watchdog',
                action='restart_process',
                result='failure',
                input_data={'process': info.name},
                error=info.last_error or 'Restart failed',
            )

    @staticmethod
    def _is_process_running(pid: int) -> bool:
        """Check if a process with the given PID is alive.

        Uses os.kill(pid, 0) which checks existence without
        sending a signal.

        Args:
            pid: Process ID to check.

        Returns:
            True if the process is alive, False otherwise.
        """
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        except OSError:
            return False

    def _restart_process(self, info: ProcessInfo) -> bool:
        """Attempt to restart a crashed process.

        Starts the process using its start_command via subprocess.Popen.
        Updates the ProcessInfo with the new PID and restart count.
        Writes the new PID to the pid_file.

        Args:
            info: ProcessInfo for the process to restart.

        Returns:
            True if restart succeeded, False otherwise.
        """
        self._logger.info(
            'Restarting process: %s (attempt %d/%d)',
            info.name,
            info.restart_count + 1,
            self._max_restarts,
        )

        try:
            process = subprocess.Popen(
                info.start_command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            info.pid = process.pid
            info.status = '🟡 Degraded'
            info.restart_count += 1
            info.restart_timestamps.append(datetime.now(UTC))
            info.last_seen = datetime.now(UTC).strftime(
                '%Y-%m-%dT%H:%M:%SZ',
            )
            info.last_error = None

            info.pid_file.parent.mkdir(parents=True, exist_ok=True)
            info.pid_file.write_text(str(info.pid), encoding='utf-8')

            self._logger.info(
                'Process %s restarted with PID %d',
                info.name,
                info.pid,
            )
            return True

        except (OSError, subprocess.SubprocessError) as e:
            self._logger.error(
                'Failed to restart %s: %s',
                info.name,
                e,
            )
            info.last_error = str(e)
            info.status = '🔴 Stopped'
            return False

    def _prune_restart_history(self, info: ProcessInfo) -> None:
        """Remove restart timestamps outside the restart window.

        Updates restart_count to reflect only restarts within
        the current window.

        Args:
            info: ProcessInfo to prune.
        """
        now = datetime.now(UTC)
        cutoff = now.timestamp() - self._restart_window
        info.restart_timestamps = [ts for ts in info.restart_timestamps if ts.timestamp() > cutoff]
        info.restart_count = len(info.restart_timestamps)

    def _create_system_alert(self, info: ProcessInfo) -> None:
        """Create a critical system alert in /Needs_Action.

        Written when a process exceeds max restarts. The alert
        file has frontmatter describing the failure and suggests
        remediation steps.

        Args:
            info: ProcessInfo for the failed process.
        """
        now = datetime.now(UTC)
        timestamp_str = now.strftime('%Y-%m-%dT%H:%M:%SZ')
        date_slug = now.strftime('%Y%m%dT%H%M%SZ')
        filename = f'SYSTEM_ALERT_{info.name.replace(" ", "_")}_{date_slug}.md'

        metadata: dict[str, Any] = {
            'type': 'system_alert',
            'created': timestamp_str,
            'status': 'needs_action',
            'priority': 'critical',
            'source': 'watchdog',
            'subject': f'Process Failed: {info.name}',
            'component': info.name,
            'restart_count': info.restart_count,
        }

        body = (
            f'# System Alert: {info.name} Failed\n'
            '\n'
            f'**Component:** {info.name}\n'
            f'**Last PID:** {info.pid}\n'
            f'**Restarts Attempted:** {info.restart_count}\n'
            f'**Last Error:** {info.last_error or "Unknown"}\n'
            f'**Time:** {timestamp_str}\n'
            '\n'
            '## Details\n'
            '\n'
            f'The {info.name} process has exceeded the maximum number of '
            f'restart attempts ({self._max_restarts}) within the restart '
            f'window ({self._restart_window}s). Manual intervention is required.\n'
            '\n'
            '## Suggested Actions\n'
            '\n'
            '- [ ] Check system logs for root cause\n'
            '- [ ] Verify configuration and credentials\n'
            '- [ ] Restart the component manually\n'
            '- [ ] Monitor for recurrence\n'
        )

        content = generate_frontmatter(metadata, body)

        try:
            self._vault_manager.write_task_file(filename, content, 'Needs_Action')
            self._logger.info(
                'Created system alert for %s: %s',
                info.name,
                filename,
            )
        except VaultError as e:
            self._logger.error(
                'Failed to create system alert for %s: %s',
                info.name,
                e,
            )

    def _update_system_health(self) -> None:
        """Write/update SYSTEM_HEALTH.md with current component statuses.

        Generates the full SYSTEM_HEALTH.md content and writes it
        to the vault root. This file is read by the DashboardGenerator.
        """
        now = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')

        lines = [
            '# System Health\n',
            f'> Last checked: {now}\n',
            '| Component | Status | PID | Last Seen | Restarts |',
            '|-----------|--------|-----|-----------|----------|',
        ]

        for info in self._processes.values():
            pid_str = str(info.pid) if info.pid is not None else '-'
            lines.append(
                f'| {info.name} | {info.status} '
                f'| {pid_str} | {info.last_seen} '
                f'| {info.restart_count} |',
            )

        lines.append('')
        lines.append('## Recent Events')

        all_running = all(
            '🟢' in info.status or '⚪' in info.status for info in self._processes.values()
        )
        if all_running:
            lines.append(f'- [{now}] All components healthy')
        else:
            for info in self._processes.values():
                if '🔴' in info.status or '🟡' in info.status:
                    lines.append(
                        f'- [{now}] {info.name}: {info.status}',
                    )
                    if info.last_error:
                        lines.append(
                            f'  - Error: {info.last_error}',
                        )

        content = '\n'.join(lines) + '\n'

        health_path = self._vault_manager.vault_path / 'SYSTEM_HEALTH.md'
        health_path.write_text(content, encoding='utf-8')
        self._logger.debug('SYSTEM_HEALTH.md updated')

    def get_process_statuses(self) -> dict[str, ProcessInfo]:
        """Return current status of all registered processes.

        Returns:
            Dict mapping process names to ProcessInfo instances.
        """
        return dict(self._processes)
