"""Signal system for Cloud-to-Local agent communication.

This module provides a mechanism for Cloud agents to signal Local agents
about tasks that need attention. Cloud agents can write signals to the
Updates/ folder, and Local agents can read and act on them.

Signal Types:
    - execution_blocked: Cloud agent cannot execute an approval
    - task_ready: A task is ready for local processing
    - approval_needed: An approval requires local agent attention

Signal Flow:
    1. Cloud agent encounters a situation requiring local agent action
    2. Cloud agent writes a signal file to Updates/
    3. Local agent scans Updates/ on each cycle
    4. Local agent reads signal, takes action, moves signal to Done/

File Format:
    SIGNAL_<type>_<timestamp>.md

    ---
    type: signal
    signal_type: execution_blocked | task_ready | approval_needed
    from_agent: cloud-agent-xxx
    created: 2025-01-07T12:00:00Z
    approval_file: APPROVAL_REQUEST_xxx.md
    ---

    # Signal Description

    Details about the signal...

Usage:
    >>> from ai_employee.utils.signals import SignalWriter, SignalReader
    >>> from ai_employee.utils.vault import VaultManager
    >>>
    >>> vault = VaultManager(Path('/path/to/vault'))
    >>>
    >>> # Write a signal (Cloud agent)
    >>> writer = SignalWriter(vault)
    >>> writer.write_execution_blocked('APPROVAL_REQUEST_xxx.md')
    >>>
    >>> # Read signals (Local agent)
    >>> reader = SignalReader(vault)
    >>> signals = reader.scan_pending()
    >>> for signal in signals:
    ...     print(f'{signal.signal_type}: {signal.filename}')
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path  # noqa: TC003 - Path is used at runtime in from_file()
from typing import TYPE_CHECKING, Any

from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter

if TYPE_CHECKING:
    from ai_employee.utils.vault import VaultManager

logger = logging.getLogger(__name__)


# Valid signal types
SIGNAL_TYPES = frozenset(
    [
        'execution_blocked',
        'task_ready',
        'approval_needed',
    ]
)


@dataclass
class Signal:
    """Represents a signal file in the Updates/ folder.

    Attributes:
        filename: The signal filename.
        signal_type: Type of signal (execution_blocked, task_ready, etc.).
        from_agent: Agent ID that created the signal.
        created: ISO timestamp when signal was created.
        approval_file: Optional related approval file.
        details: Optional dict of additional details.
        body: The markdown body content.
        path: Absolute path to the signal file.
    """

    filename: str
    signal_type: str
    from_agent: str
    created: str
    approval_file: str | None = None
    details: dict[str, Any] = field(default_factory=dict)
    body: str = ''
    path: Path | None = None

    @classmethod
    def from_file(cls, path: Path) -> Signal:
        """Parse a signal file into a Signal object.

        Args:
            path: Path to the signal file.

        Returns:
            Parsed Signal object.

        Raises:
            ValueError: If the file is not a valid signal.
        """
        content = path.read_text(encoding='utf-8')
        metadata, body = parse_frontmatter(content)

        if metadata.get('type') != 'signal':
            raise ValueError(f'Not a signal file: {path}')

        signal_type = metadata.get('signal_type', '')
        if signal_type not in SIGNAL_TYPES:
            raise ValueError(f'Invalid signal type: {signal_type}')

        return cls(
            filename=path.name,
            signal_type=signal_type,
            from_agent=metadata.get('from_agent', 'unknown'),
            created=metadata.get('created', ''),
            approval_file=metadata.get('approval_file'),
            details=metadata.get('details', {}),
            body=body,
            path=path,
        )


class SignalWriter:
    """Writes signal files to the Updates/ folder.

    Used by Cloud agents to notify Local agents of actions needed.

    Example:
        >>> writer = SignalWriter(vault_manager, agent_id='cloud-001')
        >>> writer.write_execution_blocked('APPROVAL_REQUEST_send_email_xxx.md')
    """

    def __init__(
        self,
        vault_manager: VaultManager,
        agent_id: str | None = None,
    ) -> None:
        """Initialize the SignalWriter.

        Args:
            vault_manager: VaultManager for file operations.
            agent_id: Optional agent ID. If not provided, uses 'unknown'.
        """
        self._vault_manager = vault_manager
        self._agent_id = agent_id or 'unknown'
        self._logger = logging.getLogger('signal_writer')

    def write_signal(
        self,
        signal_type: str,
        body: str = '',
        approval_file: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> Path:
        """Write a signal file to the Updates/ folder.

        Args:
            signal_type: Type of signal (execution_blocked, task_ready, etc.).
            body: Markdown body content.
            approval_file: Optional related approval file.
            details: Optional dict of additional details.

        Returns:
            Path to the created signal file.

        Raises:
            ValueError: If signal_type is invalid.
        """
        if signal_type not in SIGNAL_TYPES:
            raise ValueError(f'Invalid signal type: {signal_type}')

        # Ensure Updates folder exists
        updates_path = self._vault_manager.vault_path / 'Updates'
        updates_path.mkdir(parents=True, exist_ok=True)

        # Generate filename
        timestamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')
        filename = f'SIGNAL_{signal_type}_{timestamp}.md'

        # Build metadata
        metadata: dict[str, Any] = {
            'type': 'signal',
            'signal_type': signal_type,
            'from_agent': self._agent_id,
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
        }

        if approval_file:
            metadata['approval_file'] = approval_file

        if details:
            metadata['details'] = details

        # Write file
        content = generate_frontmatter(metadata, body)
        signal_path = updates_path / filename
        signal_path.write_text(content, encoding='utf-8')

        self._logger.info('Wrote signal: %s', filename)
        return signal_path

    def write_execution_blocked(
        self,
        approval_file: str,
        reason: str = 'Cloud agent cannot execute',
    ) -> Path:
        """Write an execution_blocked signal.

        Used when a Cloud agent encounters an approval that requires
        execution by a Local agent.

        Args:
            approval_file: The approval file that was blocked.
            reason: Human-readable reason for the block.

        Returns:
            Path to the created signal file.
        """
        body = (
            f'# Execution Blocked\n\n'
            f'**Approval File:** {approval_file}\n'
            f'**From Agent:** {self._agent_id}\n'
            f'**Reason:** {reason}\n\n'
            f'## Action Required\n\n'
            f'The Local agent should process this approval file.\n'
        )

        return self.write_signal(
            signal_type='execution_blocked',
            body=body,
            approval_file=approval_file,
            details={'reason': reason},
        )

    def write_task_ready(
        self,
        task_file: str,
        task_type: str,
        description: str = '',
    ) -> Path:
        """Write a task_ready signal.

        Used when a Cloud agent has prepared a task that is ready
        for local processing.

        Args:
            task_file: The task file that is ready.
            task_type: Type of the task.
            description: Human-readable description.

        Returns:
            Path to the created signal file.
        """
        body = (
            f'# Task Ready\n\n'
            f'**Task File:** {task_file}\n'
            f'**Task Type:** {task_type}\n'
            f'**From Agent:** {self._agent_id}\n'
            f'**Description:** {description}\n\n'
            f'## Action Required\n\n'
            f'The Local agent should process this task.\n'
        )

        return self.write_signal(
            signal_type='task_ready',
            body=body,
            details={'task_file': task_file, 'task_type': task_type},
        )

    def write_approval_needed(
        self,
        approval_file: str,
        risk_level: str = 'medium',
        description: str = '',
    ) -> Path:
        """Write an approval_needed signal.

        Used when a Cloud agent has created an approval that requires
        local agent attention (especially for high-risk actions).

        Args:
            approval_file: The approval file that needs attention.
            risk_level: Risk level of the approval.
            description: Human-readable description.

        Returns:
            Path to the created signal file.
        """
        body = (
            f'# Approval Needed\n\n'
            f'**Approval File:** {approval_file}\n'
            f'**Risk Level:** {risk_level}\n'
            f'**From Agent:** {self._agent_id}\n'
            f'**Description:** {description}\n\n'
            f'## Action Required\n\n'
            f'The Local agent should review and approve this action.\n'
        )

        return self.write_signal(
            signal_type='approval_needed',
            body=body,
            approval_file=approval_file,
            details={'risk_level': risk_level},
        )


class SignalReader:
    """Reads signal files from the Updates/ folder.

    Used by Local agents to scan for and process signals.

    Example:
        >>> reader = SignalReader(vault_manager)
        >>> signals = reader.scan_pending()
        >>> for signal in signals:
        ...     print(f'{signal.signal_type}: {signal.filename}')
    """

    def __init__(self, vault_manager: VaultManager) -> None:
        """Initialize the SignalReader.

        Args:
            vault_manager: VaultManager for file operations.
        """
        self._vault_manager = vault_manager
        self._logger = logging.getLogger('signal_reader')

    def scan_pending(self) -> list[Signal]:
        """Scan the Updates/ folder for pending signals.

        Returns:
            List of Signal objects, sorted by creation time (oldest first).
        """
        updates_path = self._vault_manager.vault_path / 'Updates'
        if not updates_path.exists():
            return []

        signals: list[Signal] = []
        for signal_file in updates_path.glob('SIGNAL_*.md'):
            try:
                signal = Signal.from_file(signal_file)
                signals.append(signal)
            except ValueError as e:
                self._logger.warning('Invalid signal file %s: %s', signal_file, e)

        # Sort by creation time (oldest first)
        signals.sort(key=lambda s: s.created)
        return signals

    def read_signal(self, filename: str) -> Signal | None:
        """Read a specific signal file.

        Args:
            filename: Name of the signal file.

        Returns:
            Signal object if found, None otherwise.
        """
        signal_path = self._vault_manager.vault_path / 'Updates' / filename
        if not signal_path.exists():
            return None

        try:
            return Signal.from_file(signal_path)
        except ValueError as e:
            self._logger.warning('Invalid signal file %s: %s', filename, e)
            return None

    def mark_done(self, signal: Signal) -> bool:
        """Move a signal to the Done/ folder after processing.

        Args:
            signal: The Signal object to mark as done.

        Returns:
            True if successful, False otherwise.
        """
        if signal.path is None or not signal.path.exists():
            return False

        try:
            done_path = self._vault_manager.vault_path / 'Done'
            done_path.mkdir(parents=True, exist_ok=True)

            dest = done_path / signal.filename
            signal.path.rename(dest)
            self._logger.info('Marked signal as done: %s', signal.filename)
            return True
        except Exception as e:
            self._logger.error('Failed to mark signal as done: %s', e)
            return False

    def get_pending_by_type(self, signal_type: str) -> list[Signal]:
        """Get pending signals of a specific type.

        Args:
            signal_type: Type of signal to filter by.

        Returns:
            List of Signal objects of the specified type.
        """
        if signal_type not in SIGNAL_TYPES:
            raise ValueError(f'Invalid signal type: {signal_type}')

        return [s for s in self.scan_pending() if s.signal_type == signal_type]

    def get_pending_approvals(self) -> list[str]:
        """Get list of approval files referenced by pending signals.

        Returns:
            List of approval filenames from signals.
        """
        approval_files: list[str] = []
        for signal in self.scan_pending():
            if signal.approval_file:
                approval_files.append(signal.approval_file)
        return approval_files
