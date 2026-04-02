"""Dashboard generator for the AI Employee vault.

This module provides the DashboardGenerator class that produces
a formatted Dashboard.md from the current vault state. The
dashboard provides a real-time overview of:

- Agent status (cloud/local mode, last seen)
- Draft files pending local agent attention
- System component statuses (from SYSTEM_HEALTH.md)
- Pending actions awaiting processing
- Approval requests awaiting human decision
- Recent activity log entries
- Quick stats (file counts per folder)
- Pending signals (cloud-to-local communication)

Security:
    All sensitive data (emails, account numbers) is masked
    in the output using mask_sensitive_data().

Usage:
    >>> from ai_employee.orchestrator.dashboard import DashboardGenerator
    >>>
    >>> generator = DashboardGenerator(vault_manager, log_writer)
    >>> generator.generate()  # Writes Dashboard.md
    >>> content = generator.generate_content()  # Returns string only
"""

import logging
import os
from datetime import UTC, datetime

from ai_employee.exceptions import VaultError
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import parse_frontmatter
from ai_employee.utils.security import mask_sensitive_data
from ai_employee.utils.vault import FOLDER_NAMES, VaultManager

logger = logging.getLogger('dashboard')


class DashboardGenerator:
    """Generates Dashboard.md from current vault state.

    Produces a formatted Markdown dashboard showing:
    - System component statuses
    - Pending actions awaiting processing
    - Approval requests awaiting human decision
    - Recent activity log entries
    - Quick stats (file counts per folder)

    All sensitive data (emails, account numbers) is masked
    in the output using mask_sensitive_data().

    The dashboard is designed to be read in Obsidian, providing
    a real-time overview of the AI Employee's state.

    Attributes:
        _vault_manager: VaultManager for file operations.
        _log_writer: LogWriter for reading recent log entries.

    Example:
        >>> generator = DashboardGenerator(vault_manager, log_writer)
        >>> generator.generate()  # Writes Dashboard.md to vault root
        >>> content = generator.generate_content()  # Returns string
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Initialize the DashboardGenerator.

        Args:
            vault_manager: VaultManager instance for file operations.
            log_writer: LogWriter instance for reading log entries.
        """
        self._vault_manager = vault_manager
        self._log_writer = log_writer

    def generate(self) -> None:
        """Generate and write Dashboard.md to the vault root.

        Calls generate_content() to build the dashboard string,
        then writes it to the vault root as Dashboard.md.
        Logs the generation.
        """
        logger.debug('Generating dashboard')
        content = self.generate_content()
        dashboard_path = self._vault_manager.vault_path / 'Dashboard.md'
        dashboard_path.write_text(content, encoding='utf-8')
        logger.info('Dashboard updated')
        self._log_writer.log_action(
            component='dashboard',
            action='generate',
            result='success',
        )

    def generate_content(self) -> str:
        """Generate the complete Dashboard.md content string.

        Gathers data from all sources, formats each section,
        and combines into the final Markdown string. All
        sensitive data is masked.

        Returns:
            Complete Dashboard.md content as a string.
        """
        now = datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')

        # Gather data
        system_status = self._get_system_status()
        pending_actions = self._get_pending_actions()
        approval_queue = self._get_approval_queue()
        recent_activity = self._get_recent_activity()
        quick_stats = self._get_quick_stats()
        agent_status = self._get_agent_status()
        drafts = self._get_drafts()
        signals = self._get_signals()

        # Format sections
        sections = [
            f'# Dashboard\n\n> Last updated: {now}\n',
            self._format_agent_status(agent_status),
            self._format_drafts(drafts),
            self._format_signals(signals),
            self._format_system_status(system_status),
            self._format_pending_actions(pending_actions),
            self._format_approval_queue(approval_queue),
            self._format_recent_activity(recent_activity),
            self._format_quick_stats(quick_stats),
        ]

        content = '\n---\n\n'.join(sections)

        # Mask sensitive data in final output
        return mask_sensitive_data(content)

    def _get_system_status(self) -> list[dict[str, str]]:
        """Read component statuses from SYSTEM_HEALTH.md.

        Parses the SYSTEM_HEALTH.md file in the vault root to
        extract component status information. If the file doesn't
        exist or can't be parsed, returns default "unknown" statuses.

        Returns:
            List of dicts with keys: name, status, pid, last_seen.
        """
        health_path = self._vault_manager.vault_path / 'SYSTEM_HEALTH.md'
        default_components = [
            {'name': 'Gmail Watcher', 'status': '⚪ Not Started', 'pid': '-', 'last_seen': 'never'},
            {'name': 'File Watcher', 'status': '⚪ Not Started', 'pid': '-', 'last_seen': 'never'},
            {'name': 'Orchestrator', 'status': '⚪ Not Started', 'pid': '-', 'last_seen': 'never'},
        ]

        if not health_path.exists():
            return default_components

        try:
            content = health_path.read_text(encoding='utf-8')
            # Parse the Markdown table rows
            components: list[dict[str, str]] = []
            in_table = False
            for line in content.split('\n'):
                if '|' in line and 'Component' in line:
                    in_table = True
                    continue
                if in_table and '|---' in line:
                    continue
                if in_table and '|' in line:
                    parts = [p.strip() for p in line.split('|')]
                    parts = [p for p in parts if p]  # Remove empty
                    if len(parts) >= 4:
                        components.append(
                            {
                                'name': parts[0],
                                'status': parts[1],
                                'pid': parts[2],
                                'last_seen': parts[3],
                            }
                        )
                elif in_table and '|' not in line:
                    break

            return components if components else default_components
        except Exception as e:
            logger.warning('Failed to parse SYSTEM_HEALTH.md: %s', e)
            return default_components

    def _get_pending_actions(self) -> list[dict[str, str]]:
        """Scan /Needs_Action for pending task summaries.

        Returns:
            List of dicts with keys: file, type, priority, created, subject.
        """
        files = self._vault_manager.scan_folder(
            'Needs_Action',
            sort_by_priority=True,
        )
        actions: list[dict[str, str]] = []

        for filepath in files:
            try:
                content = self._vault_manager.read_task_file(
                    filepath.name,
                    'Needs_Action',
                )
                metadata, _ = parse_frontmatter(content)
                actions.append(
                    {
                        'file': filepath.name,
                        'type': str(metadata.get('type', 'unknown')),
                        'priority': str(metadata.get('priority', 'medium')),
                        'created': str(metadata.get('created', 'unknown')),
                        'subject': str(metadata.get('subject', filepath.stem)),
                    }
                )
            except (VaultError, ValueError) as e:
                logger.warning(
                    'Failed to read %s for dashboard: %s',
                    filepath.name,
                    e,
                )
                actions.append(
                    {
                        'file': filepath.name,
                        'type': 'unknown',
                        'priority': 'unknown',
                        'created': 'unknown',
                        'subject': filepath.stem,
                    }
                )

        return actions

    def _get_approval_queue(self) -> list[dict[str, str]]:
        """Scan /Pending_Approval for approval request summaries.

        Returns:
            List of dicts with keys: file, action, risk, expires, description.
        """
        files = self._vault_manager.scan_folder('Pending_Approval')
        approvals: list[dict[str, str]] = []

        for filepath in files:
            try:
                content = self._vault_manager.read_task_file(
                    filepath.name,
                    'Pending_Approval',
                )
                metadata, _ = parse_frontmatter(content)
                approvals.append(
                    {
                        'file': filepath.name,
                        'action': str(metadata.get('action_type', 'unknown')),
                        'risk': str(metadata.get('risk_level', 'unknown')),
                        'expires': str(metadata.get('expires', 'unknown')),
                        'description': str(metadata.get('description', '')),
                    }
                )
            except (VaultError, ValueError) as e:
                logger.warning(
                    'Failed to read %s for dashboard: %s',
                    filepath.name,
                    e,
                )
                approvals.append(
                    {
                        'file': filepath.name,
                        'action': 'unknown',
                        'risk': 'unknown',
                        'expires': 'unknown',
                        'description': '',
                    }
                )

        return approvals

    def _get_recent_activity(self) -> list[dict[str, str]]:
        """Read the last 20 log entries.

        Returns:
            List of dicts with keys: timestamp, component, action, result.
        """
        try:
            entries = self._log_writer.get_recent_entries(count=20)
            return [
                {
                    'timestamp': entry.timestamp,
                    'component': entry.component,
                    'action': entry.action,
                    'result': entry.result,
                }
                for entry in entries
            ]
        except Exception as e:
            logger.warning('Failed to read recent log entries: %s', e)
            return []

    def _get_quick_stats(self) -> dict[str, int]:
        """Count files in each vault folder.

        Returns:
            Dict mapping folder names to file counts.
        """
        stats: dict[str, int] = {}
        for folder in FOLDER_NAMES:
            try:
                stats[folder] = self._vault_manager.count_files(folder)
            except VaultError:
                stats[folder] = 0

        return stats

    def _get_agent_status(self) -> dict[str, str]:
        """Get current agent status from environment.

        Returns:
            Dict with agent_mode, agent_id, can_execute, can_approve.
        """
        return {
            'agent_mode': os.environ.get('AGENT_MODE', 'local'),
            'agent_id': os.environ.get('AGENT_ID', 'auto-generated'),
            'can_execute': str(os.environ.get('AGENT_MODE', 'local') == 'local'),
            'can_approve': 'true',
        }

    def _get_drafts(self) -> list[dict[str, str]]:
        """Scan Plans and Pending_Approval for draft files.

        Drafts have draft:true in frontmatter, created by cloud agent.

        Returns:
            List of dicts with keys: file, folder, type, created, drafted_by.
        """
        drafts: list[dict[str, str]] = []

        # Scan Plans folder for drafts
        try:
            files = self._vault_manager.scan_folder('Plans')
            for filepath in files:
                try:
                    content = self._vault_manager.read_task_file(filepath.name, 'Plans')
                    metadata, _ = parse_frontmatter(content)
                    if metadata.get('draft'):
                        drafts.append(
                            {
                                'file': filepath.name,
                                'folder': 'Plans',
                                'type': str(metadata.get('type', 'unknown')),
                                'created': str(metadata.get('created', 'unknown')),
                                'drafted_by': str(metadata.get('agent', 'unknown')),
                            }
                        )
                except (VaultError, ValueError):
                    pass
        except VaultError:
            pass

        # Scan Pending_Approval folder for drafts
        try:
            files = self._vault_manager.scan_folder('Pending_Approval')
            for filepath in files:
                try:
                    content = self._vault_manager.read_task_file(filepath.name, 'Pending_Approval')
                    metadata, _ = parse_frontmatter(content)
                    if metadata.get('draft'):
                        drafts.append(
                            {
                                'file': filepath.name,
                                'folder': 'Pending_Approval',
                                'type': str(metadata.get('action_type', 'unknown')),
                                'created': str(metadata.get('created', 'unknown')),
                                'drafted_by': str(metadata.get('drafted_by', 'unknown')),
                            }
                        )
                except (VaultError, ValueError):
                    pass
        except VaultError:
            pass

        return drafts

    def _get_signals(self) -> list[dict[str, str]]:
        """Scan Updates/ folder for pending signals.

        Returns:
            List of dicts with keys: file, signal_type, from_agent, created.
        """
        signals: list[dict[str, str]] = []
        updates_path = self._vault_manager.vault_path / 'Updates'

        if not updates_path.exists():
            return signals

        for signal_file in updates_path.glob('SIGNAL_*.md'):
            try:
                content = signal_file.read_text(encoding='utf-8')
                metadata, _ = parse_frontmatter(content)
                signals.append(
                    {
                        'file': signal_file.name,
                        'signal_type': str(metadata.get('signal_type', 'unknown')),
                        'from_agent': str(metadata.get('from_agent', 'unknown')),
                        'created': str(metadata.get('created', 'unknown')),
                    }
                )
            except ValueError:
                pass

        # Sort by created timestamp
        signals.sort(key=lambda s: s['created'])
        return signals

    def _format_system_status(
        self,
        statuses: list[dict[str, str]],
    ) -> str:
        """Format system status as a Markdown section.

        Args:
            statuses: List of component status dicts.

        Returns:
            Formatted Markdown string for the system status section.
        """
        lines = [
            '## System Status\n',
            '| Component | Status | PID | Last Seen |',
            '|-----------|--------|-----|-----------|',
        ]
        for comp in statuses:
            lines.append(
                f'| {comp["name"]} | {comp["status"]} | {comp["pid"]} | {comp["last_seen"]} |',
            )
        return '\n'.join(lines) + '\n'

    def _format_pending_actions(
        self,
        actions: list[dict[str, str]],
    ) -> str:
        """Format pending actions as a Markdown section.

        Args:
            actions: List of pending action dicts.

        Returns:
            Formatted Markdown string for the pending actions section.
        """
        count = len(actions)
        lines = [
            f'## Pending Actions ({count} items)\n',
        ]
        if not actions:
            lines.append('No pending actions.\n')
            return '\n'.join(lines)

        lines.extend(
            [
                '| File | Type | Priority | Created | Subject |',
                '|------|------|----------|---------|---------|',
            ]
        )
        for action in actions:
            lines.append(
                f'| {action["file"]} | {action["type"]} '
                f'| {action["priority"]} | {action["created"]} '
                f'| {action["subject"]} |',
            )
        return '\n'.join(lines) + '\n'

    def _format_approval_queue(
        self,
        approvals: list[dict[str, str]],
    ) -> str:
        """Format approval queue as a Markdown section.

        Args:
            approvals: List of approval request dicts.

        Returns:
            Formatted Markdown string for the approval queue section.
        """
        count = len(approvals)
        lines = [
            f'## Approval Queue ({count} items)\n',
        ]
        if not approvals:
            lines.append('No pending approvals.\n')
            return '\n'.join(lines)

        lines.extend(
            [
                '| File | Action | Risk | Expires | Description |',
                '|------|--------|------|---------|-------------|',
            ]
        )
        for approval in approvals:
            lines.append(
                f'| {approval["file"]} | {approval["action"]} '
                f'| {approval["risk"]} | {approval["expires"]} '
                f'| {approval["description"]} |',
            )
        return '\n'.join(lines) + '\n'

    def _format_recent_activity(
        self,
        activities: list[dict[str, str]],
    ) -> str:
        """Format recent activity as a Markdown section.

        Args:
            activities: List of activity dicts.

        Returns:
            Formatted Markdown string for the recent activity section.
        """
        lines = [
            '## Recent Activity\n',
        ]
        if not activities:
            lines.append('No recent activity.\n')
            return '\n'.join(lines)

        for activity in activities:
            timestamp = activity['timestamp']
            # Extract time portion if full ISO format
            if 'T' in timestamp:
                time_part = timestamp.split('T')[1].split('.')[0]
                if time_part.endswith('Z'):
                    time_part = time_part[:-1]
            else:
                time_part = timestamp
            lines.append(
                f'- [{time_part}] {activity["component"]}: '
                f'{activity["action"]} — {activity["result"]}',
            )
        return '\n'.join(lines) + '\n'

    def _format_quick_stats(
        self,
        stats: dict[str, int],
    ) -> str:
        """Format quick stats as a Markdown section.

        Args:
            stats: Dict mapping folder names to file counts.

        Returns:
            Formatted Markdown string for the quick stats section.
        """
        lines = [
            '## Quick Stats\n',
            '| Folder | Count |',
            '|--------|-------|',
        ]
        for folder, count in stats.items():
            lines.append(f'| {folder} | {count} |')
        return '\n'.join(lines) + '\n'

    def _format_agent_status(
        self,
        status: dict[str, str],
    ) -> str:
        """Format agent status as a Markdown section.

        Args:
            status: Dict with agent status info.

        Returns:
            Formatted Markdown string for the agent status section.
        """
        mode = status.get('agent_mode', 'local')
        mode_emoji = '☁️' if mode == 'cloud' else '🏠'

        lines = [
            '## Agent Status\n',
            f'**Mode:** {mode_emoji} {mode.upper()}',
            f'**Agent ID:** `{status.get("agent_id", "unknown")}`',
            f'**Can Execute:** {status.get("can_execute", "false")}',
            f'**Can Approve:** {status.get("can_approve", "false")}',
            '',
        ]
        return '\n'.join(lines)

    def _format_drafts(
        self,
        drafts: list[dict[str, str]],
    ) -> str:
        """Format drafts as a Markdown section.

        Args:
            drafts: List of draft file dicts.

        Returns:
            Formatted Markdown string for the drafts section.
        """
        count = len(drafts)
        lines = [
            f'## Drafts ({count} pending)\n',
        ]
        if not drafts:
            lines.append('No draft files pending local agent attention.\n')
            return '\n'.join(lines)

        lines.extend(
            [
                '| File | Folder | Type | Created | Drafted By |',
                '|------|--------|------|---------|------------|',
            ]
        )
        for draft in drafts:
            lines.append(
                f'| {draft["file"]} | {draft["folder"]} | {draft["type"]} '
                f'| {draft["created"]} | {draft["drafted_by"]} |',
            )
        return '\n'.join(lines) + '\n'

    def _format_signals(
        self,
        signals: list[dict[str, str]],
    ) -> str:
        """Format signals as a Markdown section.

        Args:
            signals: List of signal dicts.

        Returns:
            Formatted Markdown string for the signals section.
        """
        count = len(signals)
        lines = [
            f'## Signals ({count} pending)\n',
        ]
        if not signals:
            lines.append('No pending signals.\n')
            return '\n'.join(lines)

        lines.extend(
            [
                '| File | Type | From Agent | Created |',
                '|------|------|------------|---------|',
            ]
        )
        for signal in signals:
            lines.append(
                f'| {signal["file"]} | {signal["signal_type"]} '
                f'| {signal["from_agent"]} | {signal["created"]} |',
            )
        return '\n'.join(lines) + '\n'
