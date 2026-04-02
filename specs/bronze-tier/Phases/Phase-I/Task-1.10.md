# Current Task: 1.10 — Vault Manager

## Objective
Build the core Vault Manager — the most critical module in the entire system. It enforces the file-based state machine, provides atomic file operations, and manages the vault folder structure. Every file flowing through the system is moved between folders by this module, and every transition is validated against the allowed state machine rules.

The vault is an Obsidian vault (a directory of Markdown files) with specific folders representing states. Files move between folders as they progress through the processing pipeline.

## Files to Create/Modify

### 1. Implementation File
**Path:** `src/ai_employee/utils/vault.py`
**Action:** Create new file with full implementation

### 2. Test File
**Path:** `tests/unit/test_vault.py`
**Action:** Create new file

---

## Dependencies

```python
import logging
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_employee.exceptions import VaultError
from ai_employee.utils.markdown import (
    parse_frontmatter,
    generate_frontmatter,
    update_frontmatter,
)
from ai_employee.utils.logging_config import LogWriter
```

Reference file locations:
- `specs/bronze-tier/breakdown/refs/exceptions.py`
- `specs/bronze-tier/breakdown/refs/security.py`
- `specs/bronze-tier/breakdown/refs/markdown.py`
- `specs/bronze-tier/breakdown/refs/logging_config.py`
- `specs/bronze-tier/breakdown/refs/task.py`

---

## Vault Structure

The vault contains these folders representing states in the file lifecycle:

```
vault/
├── Inbox/                  # New items from watchers land here
│   └── attachments/        # File copies from filesystem watcher
├── Needs_Action/           # Items awaiting Claude analysis
├── Plans/                  # Claude-generated action plans
├── Pending_Approval/       # Items awaiting human approval
├── Approved/               # Human-approved items ready to execute
├── In_Progress/            # Currently being executed
├── Done/                   # Completed items (archive)
├── Rejected/               # Rejected or expired items
├── Logs/                   # JSONL audit logs (YYYY/MM/DD.jsonl)
├── Config/                 # Configuration files
│   ├── Company_Handbook.md
│   └── Business_Goals.md
├── Dashboard.md            # Auto-generated system dashboard
└── SYSTEM_HEALTH.md        # Component health status
```

---

## State Machine Transitions

```
Inbox → Needs_Action → Plans → Pending_Approval → Approved → In_Progress → Done
                                       ↓
                                   Rejected

Also allowed:
- Needs_Action → Rejected (e.g., spam email)
- In_Progress → Needs_Action (recovery from crash)
- Pending_Approval → Rejected (human rejection or expiry)
```

---

## Constants to Define

```python
# All state folders in the vault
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
]

# Maps folder name → frontmatter status value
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

# Allowed transitions: source_folder → [allowed_destination_folders]
VALID_TRANSITIONS: dict[str, list[str]] = {
    'Inbox': ['Needs_Action'],
    'Needs_Action': ['Plans', 'Rejected'],
    'Plans': ['Pending_Approval'],
    'Pending_Approval': ['Approved', 'Rejected'],
    'Approved': ['In_Progress'],
    'In_Progress': ['Done', 'Needs_Action'],
    # Terminal states — no further transitions
    'Done': [],
    'Rejected': [],
}
```

---

## VaultManager Class

```python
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
```

---

## Methods to Implement

### 1. __init__

```python
def __init__(self, vault_path: Path, log_writer: LogWriter | None = None) -> None:
    """Initialize the VaultManager.

    Args:
        vault_path: Path to the vault root directory. Will be resolved
            to an absolute path.
        log_writer: Optional LogWriter for audit logging. If None,
            transitions are not logged (useful for testing).
    """
```

**Behavior:**
- Store `vault_path.resolve()` as `self._vault_path`
- Store `log_writer` as `self._log_writer`
- Create a module-level `logger = logging.getLogger(__name__)` (NOT inside __init__)

---

### 2. vault_path (property)

```python
@property
def vault_path(self) -> Path:
    """The absolute path to the vault root directory."""
    return self._vault_path
```

---

### 3. create_structure

```python
def create_structure(self) -> None:
    """Create all vault folders if they don't exist.

    Creates the complete folder hierarchy including Config/ and
    Inbox/attachments/. This operation is idempotent — safe to call
    multiple times.

    Example:
        >>> vault.create_structure()
    """
```

**Behavior:**
- Create each folder in `FOLDER_NAMES` under `vault_path`
- Also create `Inbox/attachments/`
- Use `mkdir(parents=True, exist_ok=True)` for idempotency
- Log each folder creation at DEBUG level

---

### 4. validate_structure

```python
def validate_structure(self) -> list[str]:
    """Check that all required vault folders exist.

    Returns:
        List of missing folder names. Empty if structure is valid.

    Example:
        >>> missing = vault.validate_structure()
        >>> if missing:
        ...     print(f'Missing folders: {missing}')
    """
```

**Behavior:**
- Check each folder in `FOLDER_NAMES` exists
- Return list of folder names that are missing
- Do NOT create missing folders (that's `create_structure`'s job)

---

### 5. get_folder

```python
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
```

**Behavior:**
- Check `folder_name` is in `FOLDER_NAMES`
- If not, raise `VaultError` with descriptive message
- Return `self._vault_path / folder_name`

---

### 6. move_task

```python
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
```

**Behavior:**
1. Validate `from_folder` is a valid folder name → `VaultError` if not
2. Validate `to_folder` is a valid folder name → `VaultError` if not
3. Validate the transition is allowed (check `VALID_TRANSITIONS[from_folder]`) → `VaultError` if not
4. Build source path: `vault_path / from_folder / filename`
5. Check source file exists → `VaultError` if not
6. Read file content
7. Update frontmatter `status` field to `STATUS_MAP[to_folder]`
8. Build destination path: `vault_path / to_folder / filename`
9. Use `_atomic_write()` to write updated content to destination
10. Delete the source file
11. If `log_writer` is available, log the transition
12. Log at INFO level: `'Moved {filename} from {from_folder} to {to_folder}'`
13. Return destination path

**Error handling in move_task:**
- If `_atomic_write` fails, don't delete the source (ensure we never lose files)
- Wrap file operation errors in `VaultError`

---

### 7. _atomic_write

```python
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
```

**Behavior:**
1. Create a temp file in the SAME directory as `filepath` (important for atomic rename)
2. Write content to temp file with `encoding='utf-8'`
3. Rename temp file to target path (on same filesystem, this is atomic)
4. On any error, clean up the temp file and raise `VaultError`
5. Use `try/finally` or `try/except` to ensure temp file cleanup

**Implementation pattern:**
```python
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
```

Note: Use `import os` for `os.close()`, and `import tempfile`.

---

### 8. write_task_file

```python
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
```

**Behavior:**
- Validate folder name
- Build full path
- Call `_atomic_write()` with content
- Return the file path

---

### 9. read_task_file

```python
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
```

**Behavior:**
- Validate folder name
- Build full path
- Check file exists → `VaultError` if not
- Read and return content with `encoding='utf-8'`
- Wrap read errors in `VaultError`

---

### 10. scan_folder

```python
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
```

**Behavior:**
- Validate folder name
- Use `folder_path.glob('*.md')` to find Markdown files
- If `sort_by_priority` is False, return sorted by filename (alphabetical)
- If `sort_by_priority` is True:
  - Read each file's frontmatter
  - Extract `priority` field
  - Use `PRIORITY_SORT_ORDER` from the Task model constants (define locally or import)
  - Sort by priority order (critical=0, high=1, medium=2, low=3)
  - Files with missing/invalid priority sort last (use 999)
  - Files with unparseable frontmatter sort last
- Return list of Paths

**Priority sort order (define as module constant):**
```python
_PRIORITY_SORT_ORDER: dict[str, int] = {
    'critical': 0,
    'high': 1,
    'medium': 2,
    'low': 3,
}
```

---

### 11. count_files

```python
def count_files(self, folder: str) -> int:
    """Count the number of Markdown files in a vault folder.

    Args:
        folder: Folder name to count.

    Returns:
        Number of .md files in the folder.

    Raises:
        VaultError: If the folder name is invalid.
    """
```

**Behavior:**
- Validate folder name
- Count `.md` files using `glob('*.md')`
- Return the count

---

### 12. write_dashboard

```python
def write_dashboard(self, content: str) -> Path:
    """Write or overwrite the Dashboard.md file.

    Args:
        content: Full Markdown content for the dashboard.

    Returns:
        Path to the Dashboard.md file.
    """
```

**Behavior:**
- Write to `vault_path / 'Dashboard.md'`
- Use `_atomic_write()` for safe writing
- Return the path

---

### 13. write_system_health

```python
def write_system_health(self, content: str) -> Path:
    """Write or overwrite the SYSTEM_HEALTH.md file.

    Args:
        content: Full Markdown content for system health.

    Returns:
        Path to the SYSTEM_HEALTH.md file.
    """
```

**Behavior:**
- Write to `vault_path / 'SYSTEM_HEALTH.md'`
- Use `_atomic_write()` for safe writing
- Return the path

---

### 14. read_company_handbook

```python
def read_company_handbook(self) -> str:
    """Read the Company Handbook configuration file.

    Returns:
        Content of Config/Company_Handbook.md, or a default message
        if the file doesn't exist.
    """
```

**Behavior:**
- Try to read `vault_path / 'Config' / 'Company_Handbook.md'`
- If file doesn't exist, return `'# Company Handbook\n\nNo handbook configured yet.\n'`
- Use `encoding='utf-8'`

---

### 15. read_business_goals

```python
def read_business_goals(self) -> str:
    """Read the Business Goals configuration file.

    Returns:
        Content of Config/Business_Goals.md, or a default message
        if the file doesn't exist.
    """
```

**Behavior:**
- Try to read `vault_path / 'Config' / 'Business_Goals.md'`
- If file doesn't exist, return `'# Business Goals\n\nNo goals configured yet.\n'`
- Use `encoding='utf-8'`

---

### 16. get_handbook_mtime

```python
def get_handbook_mtime(self) -> float | None:
    """Get the modification time of the Company Handbook.

    Used for change detection — the orchestrator can check if the
    handbook has been edited since last read.

    Returns:
        Modification time as a float (seconds since epoch),
        or None if the file doesn't exist.
    """
```

**Behavior:**
- Check if `Config/Company_Handbook.md` exists
- If yes, return `filepath.stat().st_mtime`
- If no, return `None`

---

## Module Structure

```python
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
from typing import Any

from ai_employee.exceptions import VaultError
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import (
    parse_frontmatter,
    generate_frontmatter,
    update_frontmatter,
)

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
]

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
    """Manages the vault file structure and enforces state machine transitions."""

    def __init__(self, vault_path: Path, log_writer: LogWriter | None = None) -> None:
        ...

    @property
    def vault_path(self) -> Path:
        ...

    def create_structure(self) -> None:
        ...

    def validate_structure(self) -> list[str]:
        ...

    def get_folder(self, folder_name: str) -> Path:
        ...

    def move_task(self, filename: str, from_folder: str, to_folder: str) -> Path:
        ...

    def _atomic_write(self, filepath: Path, content: str) -> None:
        ...

    def write_task_file(self, filename: str, content: str, folder: str) -> Path:
        ...

    def read_task_file(self, filename: str, folder: str) -> str:
        ...

    def scan_folder(self, folder: str, sort_by_priority: bool = False) -> list[Path]:
        ...

    def count_files(self, folder: str) -> int:
        ...

    def write_dashboard(self, content: str) -> Path:
        ...

    def write_system_health(self, content: str) -> Path:
        ...

    def read_company_handbook(self) -> str:
        ...

    def read_business_goals(self) -> str:
        ...

    def get_handbook_mtime(self) -> float | None:
        ...
```

---

## Tests to Implement

### tests/unit/test_vault.py

```python
"""Tests for VaultManager module."""

from pathlib import Path

import pytest

from ai_employee.exceptions import VaultError
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import (
    FOLDER_NAMES,
    STATUS_MAP,
    VALID_TRANSITIONS,
    VaultManager,
)
```

### Test Classes and Methods

```python
class TestVaultManagerInit:
    """Tests for VaultManager initialization."""

    def test_vault_path_is_resolved(self, tmp_path: Path) -> None:
        """Test that vault_path is resolved to absolute."""

    def test_vault_path_property(self, tmp_path: Path) -> None:
        """Test vault_path property returns correct path."""

    def test_init_without_log_writer(self, tmp_path: Path) -> None:
        """Test initialization without a LogWriter."""


class TestCreateStructure:
    """Tests for create_structure method."""

    def test_creates_all_folders(self, tmp_path: Path) -> None:
        """Test that all FOLDER_NAMES folders are created."""

    def test_creates_attachments_dir(self, tmp_path: Path) -> None:
        """Test that Inbox/attachments/ is created."""

    def test_idempotent_no_error_on_existing(self, tmp_path: Path) -> None:
        """Test that calling twice doesn't raise errors."""

    def test_creates_config_folder(self, tmp_path: Path) -> None:
        """Test that Config/ folder is created."""


class TestValidateStructure:
    """Tests for validate_structure method."""

    def test_all_present_returns_empty(self, tmp_path: Path) -> None:
        """Test that complete structure returns empty list."""

    def test_missing_folder_returns_name(self, tmp_path: Path) -> None:
        """Test that missing folders are reported."""

    def test_multiple_missing_returns_all(self, tmp_path: Path) -> None:
        """Test that all missing folder names are returned."""


class TestGetFolder:
    """Tests for get_folder method."""

    def test_returns_correct_path(self, tmp_path: Path) -> None:
        """Test that path is vault_path / folder_name."""

    def test_invalid_name_raises_vault_error(self, tmp_path: Path) -> None:
        """Test that invalid folder name raises VaultError."""

    def test_all_valid_folders(self, tmp_path: Path) -> None:
        """Test that all FOLDER_NAMES are valid."""


class TestMoveTask:
    """Tests for move_task method."""

    def test_valid_transition_moves_file(self, tmp_path: Path) -> None:
        """Test that file moves from source to destination."""

    def test_valid_transition_updates_frontmatter_status(self, tmp_path: Path) -> None:
        """Test that frontmatter status is updated to match destination."""

    def test_invalid_transition_raises_vault_error(self, tmp_path: Path) -> None:
        """Test that invalid transition raises VaultError."""

    def test_file_not_found_raises_vault_error(self, tmp_path: Path) -> None:
        """Test that missing source file raises VaultError."""

    def test_source_removed_after_move(self, tmp_path: Path) -> None:
        """Test that source file is deleted after successful move."""

    def test_backward_transition_prevented(self, tmp_path: Path) -> None:
        """Test that Done→Inbox is not allowed."""

    def test_terminal_state_cannot_transition(self, tmp_path: Path) -> None:
        """Test that Done and Rejected have no valid transitions."""

    def test_move_logs_transition(self, tmp_path: Path) -> None:
        """Test that move_task logs the transition via LogWriter."""

    def test_invalid_from_folder_raises(self, tmp_path: Path) -> None:
        """Test that invalid source folder raises VaultError."""

    def test_invalid_to_folder_raises(self, tmp_path: Path) -> None:
        """Test that invalid destination folder raises VaultError."""

    def test_move_needs_action_to_rejected(self, tmp_path: Path) -> None:
        """Test the Needs_Action → Rejected transition (spam)."""

    def test_move_in_progress_to_needs_action(self, tmp_path: Path) -> None:
        """Test the In_Progress → Needs_Action transition (recovery)."""


class TestAtomicWrite:
    """Tests for _atomic_write method."""

    def test_writes_content_correctly(self, tmp_path: Path) -> None:
        """Test that content is written to the file."""

    def test_overwrites_existing_file(self, tmp_path: Path) -> None:
        """Test that existing file is overwritten."""

    def test_no_temp_files_remain_on_success(self, tmp_path: Path) -> None:
        """Test that no .tmp files are left after successful write."""


class TestWriteTaskFile:
    """Tests for write_task_file method."""

    def test_creates_file_with_content(self, tmp_path: Path) -> None:
        """Test that file is created with the given content."""

    def test_file_in_correct_folder(self, tmp_path: Path) -> None:
        """Test that file is placed in the specified folder."""

    def test_invalid_folder_raises(self, tmp_path: Path) -> None:
        """Test that invalid folder raises VaultError."""


class TestReadTaskFile:
    """Tests for read_task_file method."""

    def test_returns_content(self, tmp_path: Path) -> None:
        """Test that file content is returned correctly."""

    def test_missing_file_raises_vault_error(self, tmp_path: Path) -> None:
        """Test that missing file raises VaultError."""

    def test_invalid_folder_raises(self, tmp_path: Path) -> None:
        """Test that invalid folder raises VaultError."""


class TestScanFolder:
    """Tests for scan_folder method."""

    def test_returns_md_files_only(self, tmp_path: Path) -> None:
        """Test that only .md files are returned."""

    def test_empty_folder_returns_empty_list(self, tmp_path: Path) -> None:
        """Test that empty folder returns empty list."""

    def test_sorted_alphabetically_by_default(self, tmp_path: Path) -> None:
        """Test that files are sorted by name when not sorting by priority."""

    def test_sorted_by_priority(self, tmp_path: Path) -> None:
        """Test that files are sorted by priority field (critical first)."""

    def test_invalid_folder_raises(self, tmp_path: Path) -> None:
        """Test that invalid folder raises VaultError."""

    def test_unparseable_frontmatter_sorts_last(self, tmp_path: Path) -> None:
        """Test that files with bad frontmatter sort last when priority sorting."""


class TestCountFiles:
    """Tests for count_files method."""

    def test_correct_count(self, tmp_path: Path) -> None:
        """Test that count matches number of .md files."""

    def test_empty_folder_returns_zero(self, tmp_path: Path) -> None:
        """Test that empty folder returns 0."""

    def test_ignores_non_md_files(self, tmp_path: Path) -> None:
        """Test that non-.md files are not counted."""


class TestWriteDashboard:
    """Tests for write_dashboard method."""

    def test_creates_dashboard_file(self, tmp_path: Path) -> None:
        """Test that Dashboard.md is created."""

    def test_overwrites_existing(self, tmp_path: Path) -> None:
        """Test that existing Dashboard.md is overwritten."""

    def test_returns_path(self, tmp_path: Path) -> None:
        """Test that the path to Dashboard.md is returned."""


class TestWriteSystemHealth:
    """Tests for write_system_health method."""

    def test_creates_system_health_file(self, tmp_path: Path) -> None:
        """Test that SYSTEM_HEALTH.md is created."""

    def test_overwrites_existing(self, tmp_path: Path) -> None:
        """Test that existing file is overwritten."""


class TestReadCompanyHandbook:
    """Tests for read_company_handbook method."""

    def test_returns_content(self, tmp_path: Path) -> None:
        """Test that handbook content is returned."""

    def test_missing_returns_default(self, tmp_path: Path) -> None:
        """Test that missing file returns default message."""


class TestReadBusinessGoals:
    """Tests for read_business_goals method."""

    def test_returns_content(self, tmp_path: Path) -> None:
        """Test that goals content is returned."""

    def test_missing_returns_default(self, tmp_path: Path) -> None:
        """Test that missing file returns default message."""


class TestGetHandbookMtime:
    """Tests for get_handbook_mtime method."""

    def test_returns_float(self, tmp_path: Path) -> None:
        """Test that mtime is returned as a float."""

    def test_missing_returns_none(self, tmp_path: Path) -> None:
        """Test that missing file returns None."""


class TestConstants:
    """Tests for module-level constants."""

    def test_folder_names_has_ten_entries(self) -> None:
        """Test FOLDER_NAMES has all 10 folders."""

    def test_status_map_covers_state_folders(self) -> None:
        """Test STATUS_MAP covers all state folders (not Logs/Config)."""

    def test_valid_transitions_covers_all_state_folders(self) -> None:
        """Test VALID_TRANSITIONS has entries for all state folders."""

    def test_terminal_states_have_no_transitions(self) -> None:
        """Test that Done and Rejected have empty transition lists."""
```

---

## Test Helper: Creating Task Files for Tests

Many tests need to create task files with valid frontmatter. Use this helper pattern in tests:

```python
def _make_task_content(
    status: str = 'pending',
    priority: str = 'medium',
    task_type: str = 'email',
) -> str:
    """Create task file content with valid frontmatter for testing."""
    from ai_employee.utils.markdown import generate_frontmatter
    metadata = {
        'type': task_type,
        'created': '2026-01-07T10:30:00Z',
        'status': status,
        'priority': priority,
        'source': 'test',
    }
    return generate_frontmatter(metadata, '# Test Task\n\nTest content.\n')
```

Place this as a module-level helper in the test file or as a fixture.

---

## Completion Checklist

- [ ] `src/ai_employee/utils/vault.py` has module-level docstring
- [ ] Module constants defined: `FOLDER_NAMES`, `STATUS_MAP`, `VALID_TRANSITIONS`, `_PRIORITY_SORT_ORDER`
- [ ] `VaultManager.__init__()` takes vault_path and optional log_writer
- [ ] `vault_path` property returns resolved absolute path
- [ ] `create_structure()` creates all folders idempotently
- [ ] `validate_structure()` returns list of missing folder names
- [ ] `get_folder()` returns path or raises VaultError
- [ ] `move_task()` validates transition, updates frontmatter status, atomic move, logs
- [ ] `move_task()` raises VaultError on invalid transition / missing file
- [ ] `_atomic_write()` uses temp file + rename pattern
- [ ] `_atomic_write()` cleans up temp file on failure
- [ ] `write_task_file()` writes file to specified folder
- [ ] `read_task_file()` reads file or raises VaultError
- [ ] `scan_folder()` returns .md files, optionally sorted by priority
- [ ] `count_files()` returns count of .md files
- [ ] `write_dashboard()` writes/overwrites Dashboard.md
- [ ] `write_system_health()` writes/overwrites SYSTEM_HEALTH.md
- [ ] `read_company_handbook()` returns content or default
- [ ] `read_business_goals()` returns content or default
- [ ] `get_handbook_mtime()` returns float or None
- [ ] All methods have type hints and Google-style docstrings
- [ ] Uses `logging.getLogger(__name__)` at module level
- [ ] No `print()` statements
- [ ] No bare `except:` clauses
- [ ] `encoding='utf-8'` on all file operations
- [ ] Single quotes used throughout
- [ ] Tests use `tmp_path` for all file operations
- [ ] All tests pass: `uv run pytest tests/unit/test_vault.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/utils/vault.py tests/unit/test_vault.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/utils/vault.py`
- [ ] Git commit: `feat(vault): VaultManager with state machine enforcement`