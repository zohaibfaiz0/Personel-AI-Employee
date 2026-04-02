# Current Task: 2.3 — Filesystem Watcher

## Objective
Build the filesystem watcher that monitors a "drop folder" for new files. When a user drops a file into the folder, the watcher detects it, copies it to `/Inbox/attachments/` for safekeeping, and creates a task file in `/Inbox` with metadata about the dropped file. The watcher uses the `watchdog` library for event-driven file detection (not polling).

This is the LAST task in Phase 2: Perception. After this, the Phase 2 Gate Checklist should be verified.

## Files to Create

### 1. Implementation File
**Path:** `src/ai_employee/watchers/filesystem_watcher.py`
**Action:** Create new file

### 2. Test File
**Path:** `tests/unit/test_filesystem_watcher.py`
**Action:** Create new file

---

## Dependencies

```python
import logging
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from watchdog.events import FileCreatedEvent, FileSystemEventHandler
from watchdog.observers import Observer

from ai_employee.exceptions import VaultError
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.security import sanitize_filename
from ai_employee.utils.vault import VaultManager
from ai_employee.watchers.base_watcher import BaseWatcher
```

**NOTE:** The `watchdog` library must be installed. It should already be in `pyproject.toml` from Task 1.1. If not, run `uv add watchdog`.

---

## Architecture Overview

```
FilesystemWatcher(BaseWatcher)
├── __init__()                — Accepts drop_folder path, creates if missing
├── run()                     — OVERRIDES BaseWatcher.run() to use watchdog Observer
├── stop()                    — OVERRIDES to also stop the Observer
├── check_for_updates()       — Returns items from internal queue (not used directly by run)
├── create_action_file()      — Creates FILE_<name>_<date>.md in /Inbox
├── _should_ignore()          — Filters hidden, temp, directory events
├── _copy_to_staging()        — Copies file to /Inbox/attachments/
├── _format_file_size()       — Formats bytes to human-readable string
└── _DropFolderHandler        — Internal FileSystemEventHandler subclass

_DropFolderHandler(FileSystemEventHandler)
├── __init__()                — Stores reference to parent watcher
└── on_created()              — Called by watchdog when file created in drop folder
```

### Key Design Decision: run() Override

Unlike GmailWatcher which uses the base class polling loop, FilesystemWatcher **overrides** `run()` entirely to use watchdog's event-driven Observer. The base class `check_for_updates()` is still implemented (returns items from an internal queue) but the main detection happens through the watchdog `on_created` callback.

**Alternative simpler approach:** Keep the base class `run()` loop but use `check_for_updates()` to drain an internal queue that the watchdog handler populates. This is cleaner and reuses more of BaseWatcher.

**We'll use the simpler approach:**
1. `run()` is NOT overridden — uses BaseWatcher's loop
2. `__init__` starts a watchdog Observer in the background
3. `on_created` callback puts detected files into a `_pending_items` queue
4. `check_for_updates()` drains and returns items from `_pending_items`
5. `stop()` is overridden to also stop the Observer

Actually, re-reading the task spec more carefully — it says "Override `run()` to use `watchdog.Observer` instead of polling". Let's follow the spec:

**Final approach:**
1. `run()` IS overridden — starts Observer, then enters a wait loop checking `_running`
2. `on_created` callback calls `create_action_file()` directly (with a brief delay for write completion)
3. `check_for_updates()` returns empty list (required by ABC but not used in overridden run)
4. `stop()` is overridden to stop Observer + set `_running = False`

---

## FilesystemWatcher Class

```python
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
```

### Constructor

```python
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
```

**Behavior:**
- Call `super().__init__(vault_manager, log_writer, check_interval, 'filesystem_watcher')`
- Resolve `drop_folder`: if None, use `Path.home() / 'AI_Employee_Drop'`
- Store as `self._drop_folder = drop_folder.resolve()`
- Create drop folder if it doesn't exist: `self._drop_folder.mkdir(parents=True, exist_ok=True)`
- Log: `'Drop folder: {self._drop_folder}'`
- Initialize `self._observer: Observer | None = None`
- Initialize `self._pending_items: list[Path] = []`

---

### Inner Class: _DropFolderHandler

```python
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

    def on_created(self, event: FileCreatedEvent) -> None:
        """Handle file creation event.

        Called by watchdog when a new file appears in the drop folder.
        Filters out ignored files and adds valid files to the
        pending items queue.

        Args:
            event: File creation event from watchdog.
        """
```

**on_created Behavior:**
1. Get the file path: `filepath = Path(event.src_path)`
2. Skip if event is for a directory: `if event.is_directory: return`
3. Check `self._watcher._should_ignore(filepath)` — skip if True
4. Log: `'Detected new file: {filepath.name}'`
5. Wait 0.5 seconds for file write to complete: `time.sleep(0.5)`
6. Verify file still exists (could have been a temp file that was deleted)
7. Append to `self._watcher._pending_items`

---

### run() — Override

```python
def run(self) -> None:
    """Start watching the drop folder for new files.

    Starts a watchdog Observer monitoring the drop folder, then
    enters a loop that periodically drains the pending items queue
    and creates action files for each detected file.

    The loop continues until stop() is called.
    """
```

**Behavior:**
```python
self._running = True
self._logger.info(
    'Starting %s (folder: %s)',
    self._component_name, self._drop_folder,
)

# Start watchdog observer
handler = self._DropFolderHandler(self)
self._observer = Observer()
self._observer.schedule(handler, str(self._drop_folder), recursive=False)
self._observer.start()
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
                    filepath.name, e,
                )
                self._log_writer.log_action(
                    component=self._component_name,
                    action='create_action_file',
                    result='failure',
                    error=str(e),
                )

        # Sleep (interruptible)
        self._sleep_interruptible(self._check_interval)
finally:
    if self._observer is not None:
        self._observer.stop()
        self._observer.join(timeout=5)
    self._logger.info('%s stopped', self._component_name)
```

---

### stop() — Override

```python
def stop(self) -> None:
    """Stop the filesystem watcher and its observer.

    Stops the watchdog observer and sets the running flag to False,
    causing the run loop to exit.
    """
```

**Behavior:**
- `self._running = False`
- If `self._observer is not None`: `self._observer.stop()`
- Log: `'Stopping filesystem_watcher...'`

---

### check_for_updates()

```python
def check_for_updates(self) -> list[Path]:
    """Return pending items from the watchdog event queue.

    This method satisfies the BaseWatcher ABC requirement.
    In the overridden run() loop, items are drained directly
    from _pending_items. This method provides the same data
    for any callers using the base class interface.

    Returns:
        List of file Paths detected since last check.
    """
```

**Behavior:**
- Copy and clear `_pending_items`
- Return the copied list

---

### create_action_file()

```python
def create_action_file(self, item: Any) -> Path:
    """Create a task file in /Inbox for a detected file.

    Copies the file to /Inbox/attachments/ and creates a Markdown
    task file with metadata about the original file.

    Args:
        item: Path to the detected file in the drop folder.

    Returns:
        Path to the created task file in /Inbox.
    """
```

**Behavior:**
1. Cast item to Path: `filepath = Path(item)` (in case it's not already)
2. Get file metadata:
   - `original_name = filepath.name`
   - `file_size = filepath.stat().st_size` (handle FileNotFoundError)
   - `file_extension = filepath.suffix.lower()`
3. Copy to staging: `staging_path = self._copy_to_staging(filepath)`
4. Generate filename: `date_str = datetime.now(timezone.utc).strftime('%Y%m%d')`
   - `sanitized = sanitize_filename(filepath.stem)`
   - `filename = f'FILE_{sanitized}_{date_str}.md'`
5. Build frontmatter:
   ```python
   metadata = {
       'type': 'file',
       'created': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
       'status': 'pending',
       'priority': 'medium',
       'source': 'filesystem_watcher',
       'subject': f'New File: {original_name}',
       'original_name': original_name,
       'original_path': str(filepath),
       'file_size_bytes': file_size,
       'file_extension': file_extension,
   }
   ```
6. Build body:
   ```python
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
   ```
7. Generate full content: `generate_frontmatter(metadata, body)`
8. Write file: `self._vault_manager.write_task_file(filename, content, 'Inbox')`
9. Return the file path

---

### _should_ignore()

```python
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
```

**Behavior:**
```python
name = filepath.name
suffix = filepath.suffix.lower()

# Hidden files
if name.startswith('.'):
    return True

# Office temp files
if name.startswith('~'):
    return True

# Temp file extensions
ignored_extensions = {'.tmp', '.swp', '.part', '.crdownload', '.download', '.bak'}
if suffix in ignored_extensions:
    return True

# System files
system_files = {'.ds_store', 'thumbs.db', 'desktop.ini'}
if name.lower() in system_files:
    return True

return False
```

---

### _copy_to_staging()

```python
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
```

**Behavior:**
1. Build destination: `staging_dir = self._vault_manager.vault_path / 'Inbox' / 'attachments'`
2. Ensure staging dir exists
3. Build destination path: `dest = staging_dir / filepath.name`
4. Handle name collisions:
   ```python
   if dest.exists():
       stem = filepath.stem
       suffix = filepath.suffix
       counter = 1
       while dest.exists():
           dest = staging_dir / f'{stem}_{counter}{suffix}'
           counter += 1
   ```
5. Copy: `shutil.copy2(str(filepath), str(dest))`
6. Log: `'Copied {filepath.name} to staging'`
7. Return dest path
8. Wrap errors in `VaultError`

---

### _format_file_size()

```python
def _format_file_size(self, size_bytes: int) -> str:
    """Format a file size in bytes to a human-readable string.

    Args:
        size_bytes: File size in bytes.

    Returns:
        Human-readable size string (e.g., '240.0 KB', '1.5 MB').
    """
```

**Behavior:**
```python
if size_bytes < 1024:
    return f'{size_bytes} B'
elif size_bytes < 1024 * 1024:
    return f'{size_bytes / 1024:.1f} KB'
elif size_bytes < 1024 * 1024 * 1024:
    return f'{size_bytes / (1024 * 1024):.1f} MB'
else:
    return f'{size_bytes / (1024 * 1024 * 1024):.1f} GB'
```

---

### _get_file_type_description()

```python
def _get_file_type_description(self, extension: str) -> str:
    """Get a human-readable file type description from extension.

    Args:
        extension: File extension including dot (e.g., '.pdf').

    Returns:
        Description string (e.g., 'PDF Document (.pdf)').
    """
```

**Behavior:**
```python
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
```

---

## Module Structure

```python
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

Generated File Format:
    FILE_<sanitized_name>_<YYYYMMDD>.md with frontmatter containing
    type, created, status, priority, source, original_name, file_size_bytes.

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
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from watchdog.events import FileCreatedEvent, FileSystemEventHandler
from watchdog.observers import Observer

from ai_employee.exceptions import VaultError
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.security import sanitize_filename
from ai_employee.utils.vault import VaultManager
from ai_employee.watchers.base_watcher import BaseWatcher

logger = logging.getLogger(__name__)


class FilesystemWatcher(BaseWatcher):
    """Watches a drop folder for new files and creates task files."""

    class _DropFolderHandler(FileSystemEventHandler):
        """Handles file creation events in the drop folder."""
        ...

    def __init__(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        drop_folder: Path | None = None,
        check_interval: int = 5,
    ) -> None: ...

    def run(self) -> None: ...
    def stop(self) -> None: ...
    def check_for_updates(self) -> list[Path]: ...
    def create_action_file(self, item: Any) -> Path: ...
    def _should_ignore(self, filepath: Path) -> bool: ...
    def _copy_to_staging(self, filepath: Path) -> Path: ...
    def _format_file_size(self, size_bytes: int) -> str: ...
    def _get_file_type_description(self, extension: str) -> str: ...
```

---

## Tests to Implement

### tests/unit/test_filesystem_watcher.py

```python
"""Tests for FilesystemWatcher module."""

import shutil
import time
import threading
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import parse_frontmatter
from ai_employee.utils.vault import VaultManager
from ai_employee.watchers.filesystem_watcher import FilesystemWatcher
```

### Test Fixtures

```python
@pytest.fixture
def drop_folder(tmp_path: Path) -> Path:
    """Create a temporary drop folder for testing."""
    folder = tmp_path / 'drop_folder'
    folder.mkdir()
    return folder


@pytest.fixture
def fs_watcher(
    vault_manager: VaultManager,
    log_writer: LogWriter,
    drop_folder: Path,
) -> FilesystemWatcher:
    """Create a FilesystemWatcher for testing."""
    return FilesystemWatcher(
        vault_manager=vault_manager,
        log_writer=log_writer,
        drop_folder=drop_folder,
        check_interval=1,
    )
```

### Test Classes and Methods

```python
class TestFilesystemWatcherInit:
    """Tests for FilesystemWatcher initialization."""

    def test_component_name(
        self, vault_manager: VaultManager, log_writer: LogWriter,
        drop_folder: Path,
    ) -> None:
        """Test that component name is 'filesystem_watcher'."""

    def test_drop_folder_stored(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that drop folder path is stored and resolved."""

    def test_creates_drop_folder_if_missing(
        self, vault_manager: VaultManager, log_writer: LogWriter,
        tmp_path: Path,
    ) -> None:
        """Test that drop folder is created if it doesn't exist."""

    def test_default_drop_folder(
        self, vault_manager: VaultManager, log_writer: LogWriter,
    ) -> None:
        """Test default drop folder when none provided."""

    def test_initial_state_not_running(
        self, fs_watcher: FilesystemWatcher,
    ) -> None:
        """Test that watcher starts in not-running state."""


class TestShouldIgnore:
    """Tests for _should_ignore method."""

    def test_hidden_files_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that files starting with '.' are ignored."""

    def test_tmp_files_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that .tmp files are ignored."""

    def test_swp_files_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that .swp files are ignored."""

    def test_part_files_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that .part download files are ignored."""

    def test_crdownload_files_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that .crdownload files are ignored."""

    def test_ds_store_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that .DS_Store is ignored."""

    def test_thumbs_db_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that Thumbs.db is ignored."""

    def test_tilde_prefix_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that files starting with '~' are ignored."""

    def test_normal_pdf_not_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that a normal PDF file is NOT ignored."""

    def test_normal_docx_not_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that a normal DOCX file is NOT ignored."""

    def test_normal_txt_not_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that a normal TXT file is NOT ignored."""


class TestCreateActionFile:
    """Tests for create_action_file method."""

    def test_writes_to_inbox(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that task file is created in Inbox folder."""

    def test_correct_frontmatter_fields(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that frontmatter has all required fields."""

    def test_frontmatter_type_is_file(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that frontmatter type is 'file'."""

    def test_frontmatter_includes_original_name(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that original filename is in frontmatter."""

    def test_frontmatter_includes_file_size(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that file size in bytes is in frontmatter."""

    def test_frontmatter_includes_extension(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that file extension is in frontmatter."""

    def test_sanitized_filename(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that output filename is sanitized."""

    def test_body_includes_file_metadata(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that body includes file name, size, type."""

    def test_body_includes_suggested_actions(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that body includes suggested actions section."""


class TestCopyToStaging:
    """Tests for _copy_to_staging method."""

    def test_copies_file(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that file is copied to Inbox/attachments/."""

    def test_preserves_original(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that original file is NOT moved/deleted."""

    def test_handles_name_collision(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
        sample_vault: Path,
    ) -> None:
        """Test that duplicate filenames get numbered suffixes."""

    def test_copy_content_matches(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that copied file has identical content."""


class TestFormatFileSize:
    """Tests for _format_file_size method."""

    def test_bytes(self, fs_watcher: FilesystemWatcher) -> None:
        """Test formatting for byte-sized files."""

    def test_kilobytes(self, fs_watcher: FilesystemWatcher) -> None:
        """Test formatting for KB-sized files."""

    def test_megabytes(self, fs_watcher: FilesystemWatcher) -> None:
        """Test formatting for MB-sized files."""

    def test_gigabytes(self, fs_watcher: FilesystemWatcher) -> None:
        """Test formatting for GB-sized files."""


class TestGetFileTypeDescription:
    """Tests for _get_file_type_description method."""

    def test_pdf(self, fs_watcher: FilesystemWatcher) -> None:
        """Test PDF description."""

    def test_docx(self, fs_watcher: FilesystemWatcher) -> None:
        """Test DOCX description."""

    def test_unknown_extension(self, fs_watcher: FilesystemWatcher) -> None:
        """Test unknown extension falls back to 'File'."""

    def test_includes_extension_in_output(
        self, fs_watcher: FilesystemWatcher,
    ) -> None:
        """Test that extension is included in description."""


class TestDropFolderHandler:
    """Tests for _DropFolderHandler inner class."""

    def test_on_created_adds_to_pending(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that on_created adds file to pending items."""

    def test_on_created_ignores_hidden(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that on_created ignores hidden files."""

    def test_on_created_ignores_directories(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that on_created ignores directory events."""

    def test_on_created_ignores_temp_files(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that on_created ignores temp files."""


class TestFilesystemWatcherRunStop:
    """Tests for run/stop lifecycle."""

    def test_stop_sets_running_false(
        self, fs_watcher: FilesystemWatcher,
    ) -> None:
        """Test that stop sets _running to False."""

    def test_run_and_stop(
        self, fs_watcher: FilesystemWatcher,
    ) -> None:
        """Test that run can be started and stopped via threading."""

    def test_check_for_updates_drains_pending(
        self, fs_watcher: FilesystemWatcher, drop_folder: Path,
    ) -> None:
        """Test that check_for_updates returns and clears pending items."""
```

---

## Important Test Patterns

### Creating test files in drop folder

```python
def test_writes_to_inbox(
    self, fs_watcher: FilesystemWatcher, drop_folder: Path,
) -> None:
    """Test that task file is created in Inbox folder."""
    # Create a test file in the drop folder
    test_file = drop_folder / 'quarterly_report.pdf'
    test_file.write_bytes(b'%PDF-1.4 fake pdf content')

    # Call create_action_file directly
    result = fs_watcher.create_action_file(test_file)

    assert result.exists()
    assert result.parent.name == 'Inbox'
    assert 'FILE_' in result.name
```

### Testing the handler

```python
def test_on_created_adds_to_pending(
    self, fs_watcher: FilesystemWatcher, drop_folder: Path,
) -> None:
    """Test that on_created adds file to pending items."""
    handler = FilesystemWatcher._DropFolderHandler(fs_watcher)

    # Create a real file
    test_file = drop_folder / 'test.pdf'
    test_file.write_bytes(b'content')

    # Simulate event
    event = MagicMock()
    event.src_path = str(test_file)
    event.is_directory = False

    with patch('ai_employee.watchers.filesystem_watcher.time.sleep'):
        handler.on_created(event)

    assert len(fs_watcher._pending_items) == 1
    assert fs_watcher._pending_items[0] == test_file
```

### Testing run/stop lifecycle

```python
def test_run_and_stop(self, fs_watcher: FilesystemWatcher) -> None:
    """Test that run can be started and stopped via threading."""
    thread = threading.Thread(target=fs_watcher.run, daemon=True)
    thread.start()
    time.sleep(0.5)

    assert fs_watcher.is_running

    fs_watcher.stop()
    thread.join(timeout=5)
    assert not thread.is_alive()
    assert not fs_watcher.is_running
```

---

## Completion Checklist

- [ ] `src/ai_employee/watchers/filesystem_watcher.py` has module-level docstring
- [ ] `FilesystemWatcher` extends `BaseWatcher`
- [ ] `_DropFolderHandler` inner class extends `FileSystemEventHandler`
- [ ] `__init__()` accepts drop_folder, creates if missing, initializes observer
- [ ] `run()` overrides BaseWatcher to use watchdog Observer + drain loop
- [ ] `stop()` overrides to stop Observer + set _running=False
- [ ] `check_for_updates()` drains and returns _pending_items
- [ ] `create_action_file()` copies file + creates `FILE_<name>_<date>.md` in /Inbox
- [ ] `_should_ignore()` filters hidden, temp, system, tilde files
- [ ] `_copy_to_staging()` copies to Inbox/attachments/ with collision handling
- [ ] `_format_file_size()` formats bytes → human-readable
- [ ] `_get_file_type_description()` maps extension → description
- [ ] `on_created()` handler adds files to pending after 0.5s delay
- [ ] `on_created()` skips directories and ignored files
- [ ] Original file NOT moved/deleted (only copied)
- [ ] Drop folder created on init if missing
- [ ] All methods have type hints and Google-style docstrings
- [ ] Uses `logging.getLogger(__name__)` at module level
- [ ] No print() statements
- [ ] No bare except: clauses
- [ ] `encoding='utf-8'` on file text operations
- [ ] Single quotes throughout
- [ ] `tests/unit/test_filesystem_watcher.py` has module docstring
- [ ] All test methods have docstrings and `-> None` return type
- [ ] Tests use tmp_path for all file operations
- [ ] Tests cover: init, should_ignore, create_action_file, copy_to_staging, format, handler, run/stop
- [ ] All tests pass: `uv run pytest tests/unit/test_filesystem_watcher.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/watchers/filesystem_watcher.py tests/unit/test_filesystem_watcher.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/watchers/filesystem_watcher.py`
- [ ] Git commit: `feat(watchers): filesystem watcher with event-driven detection`