"""Filesystem watcher for detecting dropped files.

This module implements the FilesystemWatcher, which monitors a
designated drop folder for newly created files using the watchdog
library's event-driven detection. When a file is dropped, it is
copied to /Inbox/attachments/ and a task file is created in /Inbox.

Detection Method:
    Uses watchdog.Observer for event-driven file detection.
    A brief 0.5s delay after detection ensures file writes complete.

Ignore Rules:
    - Hidden files (starting with '.')
    - Temporary files (.tmp, .swp, .part, .crdownload)
    - System files (.DS_Store, Thumbs.db)
    - Office temp files (starting with '~')

File Handling:
    - Original file is COPIED, not moved (user manages drop folder)
    - Copy placed in Inbox/attachments/ with collision handling
    - Task file created in Inbox/ with file metadata frontmatter

Usage:
    >>> watcher = FilesystemWatcher(
    ...     vault_manager=vm,
    ...     log_writer=lw,
    ...     drop_folder=Path('~/AI_Employee_Drop'),
    ... )
    >>> watcher.run()  # Blocks, watching for file drops
"""

import logging
import shutil
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from ai_employee.exceptions import VaultError
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.security import sanitize_filename
from ai_employee.utils.vault import VaultManager
from ai_employee.watchers.base_watcher import BaseWatcher

logger = logging.getLogger(__name__)


class FilesystemWatcher(BaseWatcher):
    """Watches a drop folder for new files and creates task files.

    Monitors a designated "drop folder" for newly created files using
    the watchdog library's event-driven detection. When a file is
    dropped into the folder, it is:

    1. Checked against ignore rules (hidden files, temp files, directories)
    2. Copied to /Inbox/attachments/ for safekeeping
    3. A task file is created in /Inbox with metadata about the file

    The original file in the drop folder is NOT moved or deleted —
    only copied. The user manages the drop folder contents themselves.

    The watcher uses a brief delay (0.5s) after file detection to
    ensure the file write is complete before copying.

    Attributes:
        _drop_folder: Path to the monitored drop folder.
        _observer: Watchdog Observer instance.
        _pending_items: Thread-safe list of detected file paths.

    Example:
        >>> watcher = FilesystemWatcher(
        ...     vault_manager=vm,
        ...     log_writer=lw,
        ...     drop_folder=Path('~/AI_Employee_Drop'),
        ... )
        >>> watcher.run()  # Blocks, watching for file events
    """

    class _DropFolderHandler(FileSystemEventHandler):
        """Handles file creation events in the drop folder.

        When a new file is created in the monitored folder, it is
        added to the parent watcher's pending items queue after
        passing ignore filters.

        Attributes:
            _watcher: Reference to the parent FilesystemWatcher.
        """

        def __init__(self, watcher: 'FilesystemWatcher') -> None:
            """Initialize the handler.

            Args:
                watcher: Parent FilesystemWatcher instance.
            """
            super().__init__()
            self._watcher = watcher

        def on_created(self, event: FileSystemEvent) -> None:  # type: ignore[override]
            """Handle file creation event.

            Called by watchdog when a new file appears in the drop folder.
            Filters out ignored files and adds valid files to the
            pending items queue.

            Args:
                event: File creation event from watchdog.
            """
            filepath = Path(event.src_path)  # type: ignore[attr-defined]

            # Skip directories
            if event.is_directory:
                return

            # Check ignore rules
            if self._watcher._should_ignore(filepath):
                return

            self._watcher._logger.info('Detected new file: %s', filepath.name)  # type: ignore[attr-defined]

            # Wait for file write to complete
            time.sleep(0.5)

            # Verify file still exists (could have been a temp file)
            if not filepath.exists():
                self._watcher._logger.debug(  # type: ignore[attr-defined]
                    'File no longer exists (was temp): %s',
                    filepath.name,
                )
                return

            # Add to pending items
            self._watcher._pending_items.append(filepath)

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        drop_folder: Path | None = None,
        check_interval: int = 5,
    ) -> None:
        """Initialize the FilesystemWatcher.

        Args:
            vault_manager: VaultManager instance for file operations.
            log_writer: LogWriter instance for audit logging.
            drop_folder: Path to the folder to monitor. If None,
                defaults to ~/AI_Employee_Drop. Created if missing.
            check_interval: Seconds between queue drain checks.
                Defaults to 5 (shorter than Gmail since events are queued).
        """
        super().__init__(vault_manager, log_writer, check_interval, 'filesystem_watcher')

        # Resolve drop folder path
        if drop_folder is None:
            drop_folder = Path.home() / 'AI_Employee_Drop'
        self._drop_folder = drop_folder.resolve()

        # Create drop folder if it doesn't exist
        self._drop_folder.mkdir(parents=True, exist_ok=True)
        self._logger.info('Drop folder: %s', self._drop_folder)

        # Initialize observer and pending items
        self._observer: Observer | None = None  # type: ignore[assignment]
        self._pending_items: list[Path] = []

    def run(self) -> None:
        """Start watching the drop folder for new files.

        Starts a watchdog Observer monitoring the drop folder, then
        enters a loop that periodically drains the pending items queue
        and creates action files for each detected file.

        The loop continues until stop() is called.
        """
        self._running = True
        self._logger.info(
            'Starting %s (folder: %s)',
            self._component_name,
            self._drop_folder,
        )

        # Start watchdog observer
        handler = self._DropFolderHandler(self)
        self._observer = Observer()
        self._observer.schedule(handler, str(self._drop_folder), recursive=False)  # type: ignore[arg-type]
        self._observer.start()  # type: ignore[union-attr]
        self._logger.info('Watchdog observer started')

        try:
            while self._running:
                # Drain pending items
                items_to_process = list(self._pending_items)
                self._pending_items.clear()

                for filepath in items_to_process:
                    try:
                        action_file = self.create_action_file(filepath)
                        self._logger.info('Created action file: %s', action_file.name)
                        self._log_writer.log_action(
                            component=self._component_name,
                            action='create_action_file',
                            result='success',
                            output_data={'file': str(action_file.name)},
                        )
                    except Exception as e:
                        self._logger.error(
                            'Failed to create action file for %s: %s',
                            filepath.name,
                            e,
                        )
                        self._log_writer.log_action(
                            component=self._component_name,
                            action='create_action_file',
                            result='failure',
                            error=str(e),
                        )

                # Sleep (interruptible)
                if self._running:
                    self._sleep_interruptible(self._check_interval)
        finally:
            if self._observer is not None:
                self._observer.stop()
                self._observer.join(timeout=5)
            self._logger.info('%s stopped', self._component_name)

    def stop(self) -> None:
        """Stop the filesystem watcher and its observer.

        Stops the watchdog observer and sets the running flag to False,
        causing the run loop to exit.
        """
        self._running = False
        self._logger.info('Stopping filesystem_watcher...')
        if self._observer is not None:
            self._observer.stop()

    def check_for_updates(self) -> list[Path]:
        """Return pending items from the watchdog event queue.

        This method satisfies the BaseWatcher ABC requirement.
        In the overridden run() loop, items are drained directly
        from _pending_items. This method provides the same data
        for any callers using the base class interface.

        Returns:
            List of file Paths detected since last check.
        """
        items = list(self._pending_items)
        self._pending_items.clear()
        return items

    def create_action_file(self, item: Any) -> Path:
        """Create a task file in /Inbox for a detected file.

        Copies the file to /Inbox/attachments/ and creates a Markdown
        task file with metadata about the original file.

        Args:
            item: Path to the detected file in the drop folder.

        Returns:
            Path to the created task file in /Inbox.
        """
        filepath = Path(item)

        # Get file metadata
        original_name = filepath.name
        try:
            file_size = filepath.stat().st_size
        except FileNotFoundError:
            file_size = 0
        file_extension = filepath.suffix.lower()

        # Copy to staging
        self._copy_to_staging(filepath)

        # Generate filename
        date_str = datetime.now(UTC).strftime('%Y%m%d')
        sanitized = sanitize_filename(filepath.stem)
        filename = f'FILE_{sanitized}_{date_str}.md'

        # Determine domain based on heuristic
        domain = self._determine_domain(filepath)

        # Build frontmatter
        metadata = {
            'type': 'file',
            'created': datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'status': 'pending',
            'priority': 'medium',
            'source': 'filesystem_watcher',
            'subject': f'New File: {original_name}',
            'original_name': original_name,
            'original_path': str(filepath),
            'file_size_bytes': file_size,
            'file_extension': file_extension,
            'domain': domain,
        }

        # Build body
        size_str = self._format_file_size(file_size)
        file_type_desc = self._get_file_type_description(file_extension)
        body = (
            f'# New File: {original_name}\n'
            '\n'
            f'**File Name:** {original_name}\n'
            f'**Size:** {size_str}\n'
            f'**Type:** {file_type_desc}\n'
            f'**Dropped At:** {metadata["created"]}\n'
            '\n'
            '## File Copy\n'
            '\n'
            f'A copy has been saved to: `Inbox/attachments/{original_name}`\n'
            '\n'
            '## Suggested Actions\n'
            '\n'
            '- [ ] Analyze file content and purpose\n'
            '- [ ] Determine if any processing is needed\n'
            '- [ ] Categorize and file appropriately\n'
        )

        # Generate and write content
        content = generate_frontmatter(metadata, body)
        return self._vault_manager.write_task_file(filename, content, 'Inbox')

    def _should_ignore(self, filepath: Path) -> bool:
        """Check if a file should be ignored.

        Ignores:
        - Hidden files (starting with '.')
        - Temporary files (.tmp, .swp, .part, .crdownload, .download)
        - System files (.DS_Store, Thumbs.db, desktop.ini)
        - Files starting with '~' (Office temp files)

        Args:
            filepath: Path to the file to check.

        Returns:
            True if the file should be ignored, False otherwise.
        """
        name = filepath.name
        suffix = filepath.suffix.lower()

        # Hidden files
        if name.startswith('.'):
            return True

        # Office temp files
        if name.startswith('~'):
            return True

        # Temp file extensions
        ignored_extensions = {
            '.tmp',
            '.swp',
            '.part',
            '.crdownload',
            '.download',
            '.bak',
        }
        if suffix in ignored_extensions:
            return True

        # System files
        system_files = {'.ds_store', 'thumbs.db', 'desktop.ini'}
        return name.lower() in system_files

    def _copy_to_staging(self, filepath: Path) -> Path:
        """Copy a file to the Inbox/attachments/ staging area.

        Copies the file without moving the original. If a file with
        the same name already exists in staging, appends a number.

        Args:
            filepath: Path to the source file.

        Returns:
            Path to the copied file in staging.

        Raises:
            VaultError: If the copy operation fails.
        """
        try:
            staging_dir = self._vault_manager.vault_path / 'Inbox' / 'attachments'
            staging_dir.mkdir(parents=True, exist_ok=True)

            dest = staging_dir / filepath.name

            # Handle name collisions
            if dest.exists():
                stem = filepath.stem
                suffix = filepath.suffix
                counter = 1
                while dest.exists():
                    dest = staging_dir / f'{stem}_{counter}{suffix}'
                    counter += 1

            # Copy file
            shutil.copy2(str(filepath), str(dest))
            self._logger.info(
                'Copied %s to staging',
                filepath.name,
            )

            return dest
        except Exception as e:
            raise VaultError(f'Failed to copy file to staging: {e}') from e

    def _format_file_size(self, size_bytes: int) -> str:
        """Format a file size in bytes to a human-readable string.

        Args:
            size_bytes: File size in bytes.

        Returns:
            Human-readable size string (e.g., '240.0 KB', '1.5 MB').
        """
        if size_bytes < 1024:
            return f'{size_bytes} B'
        elif size_bytes < 1024 * 1024:
            return f'{size_bytes / 1024:.1f} KB'
        elif size_bytes < 1024 * 1024 * 1024:
            return f'{size_bytes / (1024 * 1024):.1f} MB'
        else:
            return f'{size_bytes / (1024 * 1024 * 1024):.1f} GB'

    def _get_file_type_description(self, extension: str) -> str:
        """Get a human-readable file type description from extension.

        Args:
            extension: File extension including dot (e.g., '.pdf').

        Returns:
            Description string (e.g., 'PDF Document (.pdf)').
        """
        type_map = {
            '.pdf': 'PDF Document',
            '.doc': 'Word Document',
            '.docx': 'Word Document',
            '.xls': 'Excel Spreadsheet',
            '.xlsx': 'Excel Spreadsheet',
            '.csv': 'CSV File',
            '.txt': 'Text File',
            '.md': 'Markdown File',
            '.png': 'PNG Image',
            '.jpg': 'JPEG Image',
            '.jpeg': 'JPEG Image',
            '.gif': 'GIF Image',
            '.zip': 'ZIP Archive',
            '.json': 'JSON File',
            '.xml': 'XML File',
            '.html': 'HTML File',
        }
        desc = type_map.get(extension.lower(), 'File')
        return f'{desc} ({extension})'

    def _determine_domain(self, filepath: Path) -> str:
        """Determine the domain for a file based on heuristic.

        Checks if the filename or drop folder path contains 'personal'
        to classify as personal domain. Otherwise defaults to business.

        Args:
            filepath: Path to the file being processed.

        Returns:
            'personal' or 'business'.
        """
        # Check filename for 'personal'
        filename_lower = filepath.name.lower()
        if 'personal' in filename_lower:
            return 'personal'

        # Check drop folder path for 'personal'
        drop_folder_str = str(self._drop_folder).lower()
        if 'personal' in drop_folder_str:
            return 'personal'

        # Default to business
        return 'business'
