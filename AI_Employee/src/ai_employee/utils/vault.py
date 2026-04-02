"""Vault manager for file-based state machine operations.

This module provides the VaultManager class — the core component
responsible for all vault file operations. It enforces the state
machine transitions, provides atomic file writes, and manages
the vault directory structure.

Vault Structure:
    Inbox/ → Needs_Action/ → Plans/ → Pending_Approval/ → Approved/ → In_Progress/ → Done/
                                              ↓
                                          Rejected/

State Transitions:
    Each folder represents a state. Files move between folders
    according to VALID_TRANSITIONS rules. The frontmatter 'status'
    field is updated on each transition.

Atomic Writes:
    All file writes use a temp-file-then-rename pattern to prevent
    partial writes from corrupting data.

Usage:
    >>> from pathlib import Path
    >>> from ai_employee.utils.logging_config import LogWriter
    >>> from ai_employee.utils.vault import VaultManager
    >>>
    >>> vault = VaultManager(
    ...     vault_path=Path('/path/to/vault'),
    ...     log_writer=LogWriter(Path('/path/to/vault')),
    ... )
    >>> vault.create_structure()
    >>> vault.write_task_file('test.md', content, 'Inbox')
    >>> vault.move_task('test.md', 'Inbox', 'Needs_Action')
"""

import logging
import os
import tempfile
from pathlib import Path

from ai_employee.exceptions import VaultError
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import parse_frontmatter, update_frontmatter

logger = logging.getLogger(__name__)


# --- Constants ---

FOLDER_NAMES: list[str] = [
    'Inbox',
    'Needs_Action',
    'Plans',
    'Pending_Approval',
    'Approved',
    'In_Progress',
    'Done',
    'Rejected',
    'Logs',
    'Config',
    'Updates',  # Cloud → Local signals
]

# Agent subfolders within In_Progress
AGENT_SUBFOLDERS: list[str] = ['cloud', 'local']

STATUS_MAP: dict[str, str] = {
    'Inbox': 'pending',
    'Needs_Action': 'needs_action',
    'Plans': 'planned',
    'Pending_Approval': 'pending_approval',
    'Approved': 'approved',
    'In_Progress': 'in_progress',
    'Done': 'done',
    'Rejected': 'rejected',
}

VALID_TRANSITIONS: dict[str, list[str]] = {
    'Inbox': ['Needs_Action'],
    'Needs_Action': ['Plans', 'Rejected'],
    'Plans': ['Pending_Approval'],
    'Pending_Approval': ['Approved', 'Rejected'],
    'Approved': ['In_Progress'],
    'In_Progress': ['Done', 'Needs_Action'],
    'Done': [],
    'Rejected': [],
}

_PRIORITY_SORT_ORDER: dict[str, int] = {
    'critical': 0,
    'high': 1,
    'medium': 2,
    'low': 3,
}


class VaultManager:
    """Manages the vault file structure and enforces state machine transitions.

    The VaultManager is the central module for all vault file operations.
    It ensures files only move between valid states, updates frontmatter
    on transitions, and provides atomic write operations.

    The vault is an Obsidian vault (a directory of Markdown files) with
    specific folders representing states in the task processing pipeline.

    Attributes:
        vault_path: Absolute path to the vault root directory.
        log_writer: LogWriter instance for audit logging.

    Example:
        >>> from pathlib import Path
        >>> from ai_employee.utils.logging_config import LogWriter
        >>> vault = VaultManager(
        ...     vault_path=Path('/path/to/vault'),
        ...     log_writer=LogWriter(Path('/path/to/vault')),
        ... )
        >>> vault.create_structure()
        >>> vault.move_task('test.md', 'Inbox', 'Needs_Action')
    """

    def __init__(self, vault_path: Path, log_writer: LogWriter | None = None) -> None:
        """Initialize the VaultManager.

        Args:
            vault_path: Path to the vault root directory. Will be resolved
                to an absolute path.
            log_writer: Optional LogWriter for audit logging. If None,
                transitions are not logged (useful for testing).
        """
        self._vault_path = vault_path.resolve()
        self._log_writer = log_writer

    @property
    def vault_path(self) -> Path:
        """The absolute path to the vault root directory."""
        return self._vault_path

    def create_structure(self) -> None:
        """Create all vault folders if they don't exist.

        Creates the complete folder hierarchy including Config/ and
        Inbox/attachments/. Also ensures config template files exist.
        This operation is idempotent — safe to call multiple times.

        Example:
            >>> vault.create_structure()
        """
        for folder_name in FOLDER_NAMES:
            folder_path = self._vault_path / folder_name
            folder_path.mkdir(parents=True, exist_ok=True)
            logger.debug('Created folder: %s', folder_path)

        # Also create Inbox/attachments/
        attachments_path = self._vault_path / 'Inbox' / 'attachments'
        attachments_path.mkdir(parents=True, exist_ok=True)
        logger.debug('Created folder: %s', attachments_path)

        # Create agent-specific In_Progress subfolders
        for agent in AGENT_SUBFOLDERS:
            agent_folder = self._vault_path / 'In_Progress' / agent
            agent_folder.mkdir(parents=True, exist_ok=True)
            logger.debug('Created agent folder: %s', agent_folder)

        # Ensure config template files exist
        self.ensure_config_templates()

    def validate_structure(self) -> list[str]:
        """Check that all required vault folders exist.

        Returns:
            List of missing folder names. Empty if structure is valid.

        Example:
            >>> missing = vault.validate_structure()
            >>> if missing:
            ...     print(f'Missing folders: {missing}')
        """
        missing: list[str] = []
        for folder_name in FOLDER_NAMES:
            folder_path = self._vault_path / folder_name
            if not folder_path.exists():
                missing.append(folder_name)
        return missing

    def get_folder(self, folder_name: str) -> Path:
        """Get the absolute path for a vault folder.

        Args:
            folder_name: Name of the folder (must be in FOLDER_NAMES or 'Config').

        Returns:
            Absolute path to the folder.

        Raises:
            VaultError: If folder_name is not a valid vault folder.

        Example:
            >>> path = vault.get_folder('Inbox')
            >>> path.name
            'Inbox'
        """
        if folder_name not in FOLDER_NAMES:
            raise VaultError(f'Invalid vault folder name: {folder_name!r}')
        return self._vault_path / folder_name

    def move_task(self, filename: str, from_folder: str, to_folder: str) -> Path:
        """Move a task file between vault folders with state machine validation.

        Validates the transition is allowed, updates the file's frontmatter
        status field, and performs an atomic move (write to temp → rename).

        Args:
            filename: Name of the Markdown file to move (e.g., 'EMAIL_abc123.md').
            from_folder: Source folder name (e.g., 'Inbox').
            to_folder: Destination folder name (e.g., 'Needs_Action').

        Returns:
            Path to the file in its new location.

        Raises:
            VaultError: If the transition is not valid.
            VaultError: If the source file does not exist.
            VaultError: If a file operation fails.

        Example:
            >>> new_path = vault.move_task('EMAIL_abc123.md', 'Inbox', 'Needs_Action')
        """
        # Validate folder names
        if from_folder not in FOLDER_NAMES:
            raise VaultError(f'Invalid source folder: {from_folder!r}')
        if to_folder not in FOLDER_NAMES:
            raise VaultError(f'Invalid destination folder: {to_folder!r}')

        # Validate the transition is allowed
        allowed_transitions = VALID_TRANSITIONS.get(from_folder, [])
        if to_folder not in allowed_transitions:
            raise VaultError(
                f'Invalid transition: {from_folder} -> {to_folder} (allowed: {allowed_transitions})'
            )

        # Build source path
        source_path = self._vault_path / from_folder / filename

        # Check source file exists
        if not source_path.exists():
            raise VaultError(f'Source file does not exist: {source_path}')

        # Read file content
        try:
            content = source_path.read_text(encoding='utf-8')
        except Exception as e:
            raise VaultError(f'Failed to read source file {source_path}: {e}') from e

        # Update frontmatter status field
        try:
            updated_content = update_frontmatter(content, {'status': STATUS_MAP[to_folder]})
        except Exception as e:
            raise VaultError(f'Failed to update frontmatter for {filename}: {e}') from e

        # Build destination path
        dest_path = self._vault_path / to_folder / filename

        # Use _atomic_write to write updated content to destination
        try:
            self._atomic_write(dest_path, updated_content)
        except Exception as e:
            raise VaultError(f'Failed to write destination file {dest_path}: {e}') from e

        # Delete the source file only after successful write
        try:
            source_path.unlink()
        except Exception as e:
            raise VaultError(f'Failed to delete source file {source_path}: {e}') from e

        # Log the transition if log_writer is available
        if self._log_writer:
            try:
                self._log_writer.log_action(
                    component='vault',
                    action='move_task',
                    result='success',
                    input_data={
                        'filename': filename,
                        'from_folder': from_folder,
                        'to_folder': to_folder,
                    },
                    output_data={'new_path': str(dest_path)},
                )
            except Exception as e:
                logger.warning('Failed to log move_task action: %s', e)

        logger.info('Moved %s from %s to %s', filename, from_folder, to_folder)
        return dest_path

    def _atomic_write(self, filepath: Path, content: str) -> None:
        """Write content to a file atomically using temp file + rename.

        Writes to a temporary file in the same directory, then renames
        to the target path. This prevents partial writes from corruption.

        Args:
            filepath: Target file path.
            content: Content to write.

        Raises:
            VaultError: If the write operation fails.
        """
        tmp_fd, tmp_path_str = tempfile.mkstemp(
            dir=filepath.parent,
            suffix='.tmp',
            prefix='.vault_',
        )
        tmp_path = Path(tmp_path_str)
        try:
            tmp_path.write_text(content, encoding='utf-8')
            os.close(tmp_fd)  # Close the file descriptor
            tmp_path.replace(filepath)  # Atomic on same filesystem
        except Exception as e:
            # Clean up temp file
            tmp_path.unlink(missing_ok=True)
            raise VaultError(f'Failed to write {filepath}: {e}') from e

    def write_task_file(
        self,
        filename: str,
        content: str,
        folder: str,
    ) -> Path:
        """Write a new task file to a vault folder.

        Args:
            filename: Name for the file (e.g., 'EMAIL_abc123.md').
            content: Full Markdown content including frontmatter.
            folder: Target folder name.

        Returns:
            Path to the created file.

        Raises:
            VaultError: If the folder is invalid or write fails.

        Example:
            >>> path = vault.write_task_file('test.md', content, 'Inbox')
        """
        # Validate folder name
        if folder not in FOLDER_NAMES:
            raise VaultError(f'Invalid folder name: {folder!r}')

        # Build full path
        file_path = self._vault_path / folder / filename

        # Call _atomic_write with content
        try:
            self._atomic_write(file_path, content)
        except Exception as e:
            raise VaultError(f'Failed to write task file {file_path}: {e}') from e

        # Return the file path
        return file_path

    def read_task_file(self, filename: str, folder: str) -> str:
        """Read a task file's content from a vault folder.

        Args:
            filename: Name of the file to read.
            folder: Folder containing the file.

        Returns:
            Full file content as a string.

        Raises:
            VaultError: If the file does not exist or cannot be read.
        """
        # Validate folder name
        if folder not in FOLDER_NAMES:
            raise VaultError(f'Invalid folder name: {folder!r}')

        # Build full path
        file_path = self._vault_path / folder / filename

        # Check file exists
        if not file_path.exists():
            raise VaultError(f'File does not exist: {file_path}')

        # Read and return content with encoding='utf-8'
        try:
            content = file_path.read_text(encoding='utf-8')
        except Exception as e:
            raise VaultError(f'Failed to read task file {file_path}: {e}') from e

        return content

    def scan_folder(
        self,
        folder: str,
        sort_by_priority: bool = False,
    ) -> list[Path]:
        """List all Markdown files in a vault folder.

        Args:
            folder: Folder name to scan.
            sort_by_priority: If True, sort files by priority field
                in frontmatter (critical first, low last).
                Files with unparseable frontmatter sort last.

        Returns:
            List of Path objects for .md files in the folder.
            Returns empty list if folder is empty.

        Raises:
            VaultError: If the folder name is invalid.
        """
        # Validate folder name
        if folder not in FOLDER_NAMES:
            raise VaultError(f'Invalid folder name: {folder!r}')

        # Use folder_path.glob('*.md') to find Markdown files
        folder_path = self._vault_path / folder
        md_files: list[Path] = list(folder_path.glob('*.md'))

        if sort_by_priority:
            # Read each file's frontmatter, extract priority field, sort by priority order
            def get_priority_order(file_path: Path) -> int:
                """Extract priority order from file frontmatter for sorting."""
                try:
                    content = file_path.read_text(encoding='utf-8')
                    metadata, _ = parse_frontmatter(content)
                    priority = metadata.get('priority', 'unknown')
                    priority_order: int = _PRIORITY_SORT_ORDER.get(
                        priority, 999
                    )  # Files with missing/invalid priority sort last
                    return priority_order
                except Exception:
                    # Files with unparseable frontmatter sort last
                    return 999

            md_files.sort(key=get_priority_order)
        else:
            # Sort by filename (alphabetical)
            md_files.sort(key=lambda p: p.name)

        return md_files

    def count_files(self, folder: str) -> int:
        """Count the number of Markdown files in a vault folder.

        Args:
            folder: Folder name to count.

        Returns:
            Number of .md files in the folder.

        Raises:
            VaultError: If the folder name is invalid.
        """
        # Validate folder name
        if folder not in FOLDER_NAMES:
            raise VaultError(f'Invalid folder name: {folder!r}')

        # Count .md files using glob('*.md')
        folder_path = self._vault_path / folder
        md_files = list(folder_path.glob('*.md'))
        return len(md_files)

    def write_dashboard(self, content: str) -> Path:
        """Write or overwrite the Dashboard.md file.

        Args:
            content: Full Markdown content for the dashboard.

        Returns:
            Path to the Dashboard.md file.
        """
        # Write to vault_path / 'Dashboard.md'
        dashboard_path = self._vault_path / 'Dashboard.md'

        # Use _atomic_write() for safe writing
        self._atomic_write(dashboard_path, content)

        # Return the path
        return dashboard_path

    def write_system_health(self, content: str) -> Path:
        """Write or overwrite the SYSTEM_HEALTH.md file.

        Args:
            content: Full Markdown content for system health.

        Returns:
            Path to the SYSTEM_HEALTH.md file.
        """
        # Write to vault_path / 'SYSTEM_HEALTH.md'
        health_path = self._vault_path / 'SYSTEM_HEALTH.md'

        # Use _atomic_write() for safe writing
        self._atomic_write(health_path, content)

        # Return the path
        return health_path

    def read_company_handbook(self) -> str:
        """Read the Company Handbook configuration file.

        Returns:
            Content of Config/Company_Handbook.md, or a default message
            if the file doesn't exist.
        """
        # Try to read vault_path / 'Config' / 'Company_Handbook.md'
        handbook_path = self._vault_path / 'Config' / 'Company_Handbook.md'
        if handbook_path.exists():
            try:
                content = handbook_path.read_text(encoding='utf-8')
            except Exception:
                # If file exists but can't be read, return default message
                return '# Company Handbook\n\nNo handbook configured yet.\n'
            return content
        else:
            # If file doesn't exist, return default message
            return '# Company Handbook\n\nNo handbook configured yet.\n'

    def read_business_goals(self) -> str:
        """Read the Business Goals configuration file.

        Returns:
            Content of Config/Business_Goals.md, or a default message
            if the file doesn't exist.
        """
        # Try to read vault_path / 'Config' / 'Business_Goals.md'
        goals_path = self._vault_path / 'Config' / 'Business_Goals.md'
        if goals_path.exists():
            try:
                content = goals_path.read_text(encoding='utf-8')
            except Exception:
                # If file exists but can't be read, return default message
                return '# Business Goals\n\nNo goals configured yet.\n'
            return content
        else:
            # If file doesn't exist, return default message
            return '# Business Goals\n\nNo goals configured yet.\n'

    def read_personal_goals(self) -> str:
        """Read the Personal Goals configuration file.

        Returns:
            Content of Config/Personal_Goals.md, or a default message
            if the file doesn't exist.
        """
        # Try to read vault_path / 'Config' / 'Personal_Goals.md'
        goals_path = self._vault_path / 'Config' / 'Personal_Goals.md'
        if goals_path.exists():
            try:
                content = goals_path.read_text(encoding='utf-8')
            except Exception:
                # If file exists but can't be read, return default message
                return '# Personal Goals\n\nNo personal goals configured yet.\n'
            return content
        else:
            # If file doesn't exist, return default message
            return '# Personal Goals\n\nNo personal goals configured yet.\n'

    def ensure_config_templates(self) -> None:
        """Ensure all config template files exist.

        Creates default template files if they don't exist:
        - Config/Personal_Goals.md
        - Config/Business_Goals.md
        - Config/Company_Handbook.md

        Does NOT overwrite existing files.
        """
        config_dir = self._vault_path / 'Config'
        config_dir.mkdir(parents=True, exist_ok=True)

        templates: list[tuple[str, str]] = [
            ('Personal_Goals.md', '# Personal Goals\n\nAdd your personal goals here.\n'),
            ('Business_Goals.md', '# Business Goals\n\nAdd your business goals here.\n'),
            (
                'Company_Handbook.md',
                '# Company Handbook\n\n## Mission\n\nDescribe your company mission.\n\n## Policies\n\n- Policy 1\n- Policy 2\n',
            ),
        ]

        for filename, default_content in templates:
            filepath = config_dir / filename
            if not filepath.exists():
                try:
                    filepath.write_text(default_content, encoding='utf-8')
                    logger.info('Created config template: %s', filepath)
                except Exception as e:
                    logger.warning('Failed to create config template %s: %s', filepath, e)

    def get_handbook_mtime(self) -> float | None:
        """Get the modification time of the Company Handbook.

        Used for change detection — the orchestrator can check if the
        handbook has been edited since last read.

        Returns:
            Modification time as a float (seconds since epoch),
            or None if the file doesn't exist.
        """
        # Check if Config/Company_Handbook.md exists
        handbook_path = self._vault_path / 'Config' / 'Company_Handbook.md'
        if handbook_path.exists():
            # Return filepath.stat().st_mtime
            return handbook_path.stat().st_mtime
        else:
            # Return None if the file doesn't exist
            return None

    def claim_task(
        self,
        filename: str,
        from_folder: str,
        agent_id: str,
    ) -> Path | None:
        """Atomically claim a task by moving it to an agent's In_Progress folder.

        This is the claim-by-move mechanism: the first agent to successfully
        move the file owns it. Uses atomic write pattern (temp file + rename + delete).

        Args:
            filename: Name of the file to claim.
            from_folder: Source folder name (e.g., 'Needs_Action').
            agent_id: Agent identifier (e.g., 'cloud-01', 'local-macbook').

        Returns:
            Path to the file in the agent's In_Progress folder, or None if
            the file was already claimed by another agent.

        Raises:
            VaultError: If the folder is invalid or a file operation fails.
        """
        # Validate folder name
        if from_folder not in FOLDER_NAMES:
            raise VaultError(f'Invalid folder name: {from_folder!r}')

        # Build source path
        source_path = self._vault_path / from_folder / filename

        # Check source file exists
        if not source_path.exists():
            # File already claimed or doesn't exist
            return None

        # Build destination path in agent's In_Progress subfolder
        # Extract agent mode from agent_id (e.g., 'cloud-01' -> 'cloud')
        agent_mode = agent_id.split('-')[0] if '-' in agent_id else agent_id
        dest_folder = self._vault_path / 'In_Progress' / agent_mode
        dest_folder.mkdir(parents=True, exist_ok=True)
        dest_path = dest_folder / filename

        # Check if destination already exists (shouldn't happen, but be safe)
        if dest_path.exists():
            return None

        # Read file content
        try:
            content = source_path.read_text(encoding='utf-8')
        except Exception as e:
            raise VaultError(f'Failed to read source file {source_path}: {e}') from e

        # Update frontmatter with agent_id
        try:
            updated_content = update_frontmatter(
                content, {'status': 'in_progress', 'agent': agent_id}
            )
        except Exception as e:
            raise VaultError(f'Failed to update frontmatter for {filename}: {e}') from e

        # Use atomic write to destination
        try:
            self._atomic_write(dest_path, updated_content)
        except Exception as e:
            raise VaultError(f'Failed to write destination file {dest_path}: {e}') from e

        # Delete source file only after successful write
        try:
            source_path.unlink()
        except Exception as e:
            # Attempt to clean up destination on failure
            dest_path.unlink(missing_ok=True)
            raise VaultError(f'Failed to delete source file {source_path}: {e}') from e

        # Log the claim if log_writer is available
        if self._log_writer:
            try:
                self._log_writer.log_action(
                    component='vault',
                    action='claim_task',
                    result='success',
                    input_data={
                        'filename': filename,
                        'from_folder': from_folder,
                        'agent_id': agent_id,
                    },
                    output_data={'new_path': str(dest_path)},
                )
            except Exception as e:
                logger.warning('Failed to log claim_task action: %s', e)

        logger.info('Claimed %s for agent %s: %s → %s', filename, agent_id, from_folder, dest_path)
        return dest_path

    def find_in_progress(self, filename: str) -> tuple[Path, str] | None:
        """Find a file in any agent's In_Progress subfolder.

        Searches all In_Progress/{agent}/ subfolders for the file.

        Args:
            filename: Name of the file to find.

        Returns:
            Tuple of (Path, agent_mode) if found, None if not found.
        """
        in_progress_root = self._vault_path / 'In_Progress'

        for agent_mode in AGENT_SUBFOLDERS:
            agent_folder = in_progress_root / agent_mode
            if agent_folder.exists():
                file_path = agent_folder / filename
                if file_path.exists():
                    return (file_path, agent_mode)

        # Also check top-level In_Progress for backward compatibility
        top_level = in_progress_root / filename
        if top_level.exists():
            return (top_level, 'unknown')

        return None

    def scan_in_progress(self, agent_id: str | None = None) -> list[Path]:
        """Scan In_Progress folders for files.

        Args:
            agent_id: If provided, scan In_Progress/{agent_mode}/ AND top-level
                     In_Progress/ for backward compatibility.
                     If None, scan all agent subfolders and top-level.

        Returns:
            List of Path objects for .md files in the In_Progress folder(s).
        """
        in_progress_root = self._vault_path / 'In_Progress'
        md_files: list[Path] = []
        seen_names: set[str] = set()

        def add_file(f: Path) -> None:
            """Add file if not already seen (by name)."""
            if f.name not in seen_names:
                md_files.append(f)
                seen_names.add(f.name)

        if agent_id is not None:
            # Extract agent mode from agent_id
            agent_mode = agent_id.split('-')[0] if '-' in agent_id else agent_id
            agent_folder = in_progress_root / agent_mode
            if agent_folder.exists():
                for f in agent_folder.glob('*.md'):
                    add_file(f)
            # Also check top-level In_Progress for backward compatibility
            # (files placed there before agent subfolders were introduced)
            for f in in_progress_root.glob('*.md'):
                add_file(f)
        else:
            # Scan all agent subfolders
            for agent_mode in AGENT_SUBFOLDERS:
                agent_folder = in_progress_root / agent_mode
                if agent_folder.exists():
                    for f in agent_folder.glob('*.md'):
                        add_file(f)

            # Also check top-level In_Progress for backward compatibility
            for f in in_progress_root.glob('*.md'):
                add_file(f)

        # Sort by filename
        md_files.sort(key=lambda p: p.name)
        return md_files

    def move_to_in_progress(
        self,
        filename: str,
        from_folder: str,
        agent_id: str | None = None,
    ) -> Path:
        """Move a task file to In_Progress, optionally to an agent subfolder.

        This is an extension of move_task() that supports agent-qualified moves.

        Args:
            filename: Name of the Markdown file to move.
            from_folder: Source folder name.
            agent_id: Optional agent ID. If provided, moves to In_Progress/{agent_mode}/.

        Returns:
            Path to the file in its new location.

        Raises:
            VaultError: If the transition is not valid or file operation fails.
        """
        # If agent_id provided, use claim_task for agent-qualified move
        if agent_id is not None:
            result = self.claim_task(filename, from_folder, agent_id)
            if result is None:
                raise VaultError(f'Failed to claim {filename} from {from_folder}')
            return result

        # Otherwise, use standard move_task (backward compatibility)
        return self.move_task(filename, from_folder, 'In_Progress')
