# Current Task: 1.11 — Vault Setup Script

## Objective
Create the automated vault initialization script that sets up a complete vault with all folders and template files. Running this script once creates a fully functional vault ready for the AI Employee system. Running it again is safe — it will NOT overwrite files the user has edited.

This script is the first thing a new user runs after installing the project.

## Files to Create

### 1. Script File
**Path:** `scripts/setup_vault.py`
**Action:** Create new file

### 2. Test File
**Path:** `tests/unit/test_setup_vault.py`
**Action:** Create new file

---

## Dependencies

```python
import argparse
import logging
import os
import sys
from pathlib import Path

from ai_employee.exceptions import ConfigurationError
from ai_employee.utils.vault import VaultManager, FOLDER_NAMES
from ai_employee.utils.logging_config import setup_logging
```

Reference file locations:
- `specs/bronze-tier/breakdown/refs/exceptions.py`
- `specs/bronze-tier/breakdown/refs/vault.py`
- `specs/bronze-tier/breakdown/refs/logging_config.py`

---

## Script Overview

The setup script:
1. Parses CLI arguments or reads `VAULT_PATH` env var
2. Creates all vault folders via `VaultManager.create_structure()`
3. Creates `Inbox/attachments/` directory
4. Creates `.internal/` directory (for processed IDs, lock files)
5. Writes template files (Dashboard.md, SYSTEM_HEALTH.md, etc.)
6. Writes vault-level `.gitignore`
7. Logs every action to console

**Critical: Idempotent behavior**
- Template files are only written if they DON'T already exist
- Folders are created with `exist_ok=True`
- Running twice never destroys user edits

---

## Script Structure

```python
"""Automated vault initialization script.

Creates a complete vault structure with all required folders and
template files for the AI Employee system. This script is idempotent —
it is safe to run multiple times without overwriting existing files.

Usage:
    # Using environment variable:
    export VAULT_PATH=/path/to/vault
    uv run python scripts/setup_vault.py

    # Using command-line argument:
    uv run python scripts/setup_vault.py /path/to/vault

    # Using --vault-path flag:
    uv run python scripts/setup_vault.py --vault-path /path/to/vault
"""

import argparse
import logging
import os
import sys
from pathlib import Path

# Add project root to path so we can import ai_employee
# (needed when running as a script, not as a module)
_project_root = Path(__file__).resolve().parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root / 'src'))

from ai_employee.exceptions import ConfigurationError
from ai_employee.utils.vault import VaultManager, FOLDER_NAMES
from ai_employee.utils.logging_config import setup_logging

logger = logging.getLogger(__name__)
```

---

## Functions to Implement

### 1. get_vault_path

```python
def get_vault_path(args: argparse.Namespace) -> Path:
    """Determine the vault path from CLI args or environment variable.

    Priority:
    1. Positional CLI argument
    2. --vault-path CLI flag
    3. VAULT_PATH environment variable

    Args:
        args: Parsed command-line arguments.

    Returns:
        Resolved absolute Path to the vault directory.

    Raises:
        ConfigurationError: If no vault path is provided by any method.
    """
```

**Behavior:**
- Check `args.vault_path` (positional or flag) first
- Fall back to `os.environ.get('VAULT_PATH')`
- If neither provided, raise `ConfigurationError` with helpful message
- Return `Path(value).resolve()`

---

### 2. write_template_file

```python
def write_template_file(filepath: Path, content: str) -> bool:
    """Write a template file only if it doesn't already exist.

    This ensures idempotent behavior — running the setup script
    multiple times will not overwrite files the user has edited.

    Args:
        filepath: Path where the file should be created.
        content: Template content to write.

    Returns:
        True if the file was created, False if it already existed.
    """
```

**Behavior:**
- Check if `filepath` exists
- If exists: log at INFO `'Skipping {filepath.name} (already exists)'`, return `False`
- If not: create parent dirs, write content with `encoding='utf-8'`, log at INFO `'Created {filepath.name}'`, return `True`

---

### 3. create_dashboard_template

```python
def create_dashboard_template() -> str:
    """Generate the template content for Dashboard.md.

    Returns:
        Complete Markdown content for the dashboard template.
    """
```

**Template content:**
```markdown
# 📊 AI Employee Dashboard

> Last updated: never

## System Status

| Component | Status | Details |
|-----------|--------|---------|
| Gmail Watcher | ⚪ Not Started | - |
| File Watcher | ⚪ Not Started | - |
| Orchestrator | ⚪ Not Started | - |
| Watchdog | ⚪ Not Started | - |

## Pending Actions

| # | Task | Type | Priority | Created | Age |
|---|------|------|----------|---------|-----|
| - | No pending actions | - | - | - | - |

## Awaiting Approval

| # | Action | Risk | Expires | Task |
|---|--------|------|---------|------|
| - | No pending approvals | - | - | - |

## Recent Activity

| Time | Component | Action | Result |
|------|-----------|--------|--------|
| - | System not started | - | - |

## Quick Stats

| Metric | Count |
|--------|-------|
| Inbox | 0 |
| Needs Action | 0 |
| Pending Approval | 0 |
| In Progress | 0 |
| Done (Today) | 0 |
| Rejected (Today) | 0 |
```

---

### 4. create_system_health_template

```python
def create_system_health_template() -> str:
    """Generate the template content for SYSTEM_HEALTH.md.

    Returns:
        Complete Markdown content for the system health template.
    """
```

**Template content:**
```markdown
# System Health

> Last checked: never

| Component | Status | PID | Last Seen | Restarts (10m) |
|-----------|--------|-----|-----------|----------------|
| Gmail Watcher | ⚪ Not Started | - | never | 0 |
| File Watcher | ⚪ Not Started | - | never | 0 |
| Orchestrator | ⚪ Not Started | - | never | 0 |
| Watchdog | ⚪ Not Started | - | never | 0 |

## Recent Events

- System not yet started
```

---

### 5. create_company_handbook_template

```python
def create_company_handbook_template() -> str:
    """Generate the template content for Config/Company_Handbook.md.

    The handbook contains all the sections defined in the project
    constitution, with placeholder content and instructional comments
    guiding the user on what to fill in.

    Returns:
        Complete Markdown content for the company handbook template.
    """
```

**Template content:**
```markdown
# Company Handbook

<!-- This file configures how the AI Employee understands your business. -->
<!-- Edit each section below to match your company's details. -->
<!-- The AI reads this file to make informed decisions about your tasks. -->

## 1. Company Identity

<!-- Describe your company: name, industry, size, mission. -->

- **Company Name:** [Your Company Name]
- **Industry:** [Your Industry]
- **Size:** [Number of employees]
- **Mission:** [Your mission statement]

## 2. Communication Style

<!-- How should the AI communicate on your behalf? -->

- **Tone:** Professional and friendly
- **Formality:** Semi-formal
- **Language:** English
- **Sign-off:** Best regards, [Your Name]

## 3. Key Contacts

<!-- List important contacts the AI should recognize. -->
<!-- Format: Name | Email | Role | Notes -->

| Name | Email | Role | Notes |
|------|-------|------|-------|
| [Name] | [email] | [role] | [notes] |

## 4. Business Rules

<!-- Define rules the AI must follow. -->

- Never send emails without approval
- Always CC [manager] on client communications
- Flag invoices over $[amount] as high priority

## 5. Priorities

<!-- What matters most to your business right now? -->

1. [Priority 1]
2. [Priority 2]
3. [Priority 3]

## 6. Sensitive Topics

<!-- Topics that always require human review. -->

- Financial decisions over $[amount]
- Legal matters
- HR/personnel issues
- Client complaints

## 7. Regular Tasks

<!-- Recurring tasks the AI should know about. -->

| Task | Frequency | Details |
|------|-----------|---------|
| [Task name] | [Daily/Weekly/Monthly] | [Description] |
```

---

### 6. create_business_goals_template

```python
def create_business_goals_template() -> str:
    """Generate the template content for Config/Business_Goals.md.

    Returns:
        Complete Markdown content for the business goals template.
    """
```

**Template content:**
```markdown
# Business Goals

<!-- This file helps the AI understand your current business objectives. -->
<!-- Update this regularly to keep the AI aligned with your priorities. -->

## Revenue Targets

- **Monthly Target:** $[amount]
- **Quarterly Target:** $[amount]
- **Annual Target:** $[amount]

## Key Metrics

| Metric | Current | Target | Status |
|--------|---------|--------|--------|
| [Metric 1] | [value] | [target] | [on track/behind] |
| [Metric 2] | [value] | [target] | [on track/behind] |

## Active Projects

### Project 1: [Name]

- **Status:** [In Progress / Planning / Complete]
- **Deadline:** [Date]
- **Priority:** [Critical / High / Medium / Low]
- **Description:** [Brief description]

### Project 2: [Name]

- **Status:** [In Progress / Planning / Complete]
- **Deadline:** [Date]
- **Priority:** [Critical / High / Medium / Low]
- **Description:** [Brief description]

## Quarterly Objectives

1. [Objective 1]
2. [Objective 2]
3. [Objective 3]
```

---

### 7. create_vault_gitignore

```python
def create_vault_gitignore() -> str:
    """Generate the .gitignore content for the vault directory.

    Returns:
        Content for the vault's .gitignore file.
    """
```

**Template content:**
```
# AI Employee Vault .gitignore

# Internal system files
.internal/

# Attachments (potentially large binary files)
Inbox/attachments/

# Log files (can be regenerated)
Logs/

# Session files
*.session
*.lock

# OS files
.DS_Store
Thumbs.db

# Temporary files
*.tmp
*.swp
*.bak
```

---

### 8. setup_vault (main orchestrator function)

```python
def setup_vault(vault_path: Path) -> None:
    """Set up a complete vault structure with all template files.

    Creates all folders, internal directories, template files, and
    the vault .gitignore. This function is idempotent — safe to run
    multiple times.

    Args:
        vault_path: Absolute path to the vault root directory.
    """
```

**Behavior:**
1. Log `'Setting up vault at: {vault_path}'`
2. Create `VaultManager` instance (no log_writer needed for setup)
3. Call `vault_manager.create_structure()` — creates all state folders
4. Create `vault_path / 'Inbox' / 'attachments'` (should already exist from create_structure, but ensure)
5. Create `vault_path / '.internal'` directory
6. Log `'Created folder structure'`
7. Write template files (each with `write_template_file`):
   - `vault_path / 'Dashboard.md'` ← `create_dashboard_template()`
   - `vault_path / 'SYSTEM_HEALTH.md'` ← `create_system_health_template()`
   - `vault_path / 'Config' / 'Company_Handbook.md'` ← `create_company_handbook_template()`
   - `vault_path / 'Config' / 'Business_Goals.md'` ← `create_business_goals_template()`
8. Write `.gitignore` with `write_template_file`:
   - `vault_path / '.gitignore'` ← `create_vault_gitignore()`
9. Log `'Vault setup complete!'`
10. Log summary of what was created vs skipped

---

### 9. main

```python
def main() -> None:
    """Entry point for the vault setup script.

    Parses arguments, configures logging, and runs vault setup.
    Exits with code 0 on success, 1 on error.
    """
```

**Behavior:**
1. Create `argparse.ArgumentParser` with:
   - `description='Set up the AI Employee vault structure'`
   - Positional arg `vault_path` (optional/nargs='?') — path to vault
   - Flag `--vault-path` as alternative
2. Parse args
3. Call `setup_logging()` (console only, no vault_path since vault may not exist yet)
4. Try:
   - `vault_path = get_vault_path(args)`
   - `setup_vault(vault_path)`
5. Except `ConfigurationError` as e:
   - Log error message
   - `sys.exit(1)`
6. Except `Exception` as e:
   - Log error message
   - `sys.exit(1)`

**At bottom of file:**
```python
if __name__ == '__main__':
    main()
```

---

## Tests to Implement

### tests/unit/test_setup_vault.py

```python
"""Tests for vault setup script."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from ai_employee.exceptions import ConfigurationError

# Import the functions from the script
# Since setup_vault.py is in scripts/, we need to handle the import
# The test can import from the module after ensuring the path
import sys

_scripts_dir = Path(__file__).resolve().parent.parent.parent / 'scripts'
if str(_scripts_dir) not in sys.path:
    sys.path.insert(0, str(_scripts_dir))

from setup_vault import (
    create_business_goals_template,
    create_company_handbook_template,
    create_dashboard_template,
    create_system_health_template,
    create_vault_gitignore,
    get_vault_path,
    setup_vault,
    write_template_file,
)
```

**NOTE ON IMPORTS:** The test file imports directly from `setup_vault` module. The script must be importable. The `sys.path` manipulation in the test file handles this. Alternatively, the AI may choose a cleaner import approach — the key requirement is that the tests can import and test all functions from the script.

### Test Classes and Methods

```python
class TestGetVaultPath:
    """Tests for get_vault_path function."""

    def test_from_positional_arg(self) -> None:
        """Test vault path from positional CLI argument."""

    def test_from_env_var(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test vault path from VAULT_PATH env var."""

    def test_missing_raises_configuration_error(
        self, monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that missing vault path raises ConfigurationError."""

    def test_returns_resolved_path(self) -> None:
        """Test that returned path is resolved to absolute."""


class TestWriteTemplateFile:
    """Tests for write_template_file function."""

    def test_creates_file_when_missing(self, tmp_path: Path) -> None:
        """Test that file is created when it doesn't exist."""

    def test_returns_true_when_created(self, tmp_path: Path) -> None:
        """Test that True is returned when file is created."""

    def test_skips_existing_file(self, tmp_path: Path) -> None:
        """Test that existing file is not overwritten."""

    def test_returns_false_when_skipped(self, tmp_path: Path) -> None:
        """Test that False is returned when file already exists."""

    def test_creates_parent_directories(self, tmp_path: Path) -> None:
        """Test that parent directories are created if needed."""

    def test_preserves_existing_content(self, tmp_path: Path) -> None:
        """Test that existing file content is not modified."""


class TestTemplateContent:
    """Tests for template content generation functions."""

    def test_dashboard_template_has_system_status(self) -> None:
        """Test that dashboard template includes system status section."""

    def test_dashboard_template_has_pending_actions(self) -> None:
        """Test that dashboard template includes pending actions table."""

    def test_dashboard_template_has_quick_stats(self) -> None:
        """Test that dashboard template includes quick stats."""

    def test_dashboard_template_has_last_updated(self) -> None:
        """Test that dashboard has 'Last updated: never'."""

    def test_system_health_has_all_components(self) -> None:
        """Test that system health lists all 4 components."""

    def test_system_health_has_not_started_status(self) -> None:
        """Test that all components show 'Not Started'."""

    def test_company_handbook_has_all_seven_sections(self) -> None:
        """Test that handbook has all 7 required sections."""

    def test_company_handbook_has_edit_comments(self) -> None:
        """Test that handbook has instructional HTML comments."""

    def test_business_goals_has_revenue_section(self) -> None:
        """Test that goals template has revenue targets."""

    def test_business_goals_has_projects_section(self) -> None:
        """Test that goals template has active projects."""

    def test_vault_gitignore_excludes_internal(self) -> None:
        """Test that .gitignore excludes .internal/ directory."""

    def test_vault_gitignore_excludes_attachments(self) -> None:
        """Test that .gitignore excludes Inbox/attachments/."""

    def test_vault_gitignore_excludes_logs(self) -> None:
        """Test that .gitignore excludes Logs/."""


class TestSetupVault:
    """Tests for setup_vault orchestrator function."""

    def test_creates_all_state_folders(self, tmp_path: Path) -> None:
        """Test that all 10 state folders from FOLDER_NAMES are created."""

    def test_creates_attachments_dir(self, tmp_path: Path) -> None:
        """Test that Inbox/attachments/ directory is created."""

    def test_creates_internal_dir(self, tmp_path: Path) -> None:
        """Test that .internal/ directory is created."""

    def test_creates_dashboard(self, tmp_path: Path) -> None:
        """Test that Dashboard.md is created with correct content."""

    def test_creates_system_health(self, tmp_path: Path) -> None:
        """Test that SYSTEM_HEALTH.md is created with correct content."""

    def test_creates_company_handbook(self, tmp_path: Path) -> None:
        """Test that Config/Company_Handbook.md is created."""

    def test_creates_business_goals(self, tmp_path: Path) -> None:
        """Test that Config/Business_Goals.md is created."""

    def test_creates_vault_gitignore(self, tmp_path: Path) -> None:
        """Test that .gitignore is created in vault root."""

    def test_idempotent_does_not_overwrite(self, tmp_path: Path) -> None:
        """Test that running setup twice doesn't overwrite edited files."""

    def test_logs_actions(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Test that setup logs every action it takes."""


class TestSetupVaultEdgeCases:
    """Tests for edge cases in vault setup."""

    def test_vault_path_created_if_missing(self, tmp_path: Path) -> None:
        """Test that the vault root directory is created if it doesn't exist."""

    def test_partial_setup_can_be_completed(self, tmp_path: Path) -> None:
        """Test that a partially set up vault can be completed."""
```

---

## Completion Checklist

- [ ] `scripts/setup_vault.py` has module-level docstring
- [ ] Script is executable and importable
- [ ] `get_vault_path()` reads from CLI args → env var → raises error
- [ ] `write_template_file()` is idempotent (skips existing files)
- [ ] `create_dashboard_template()` returns valid Dashboard.md content
- [ ] `create_system_health_template()` returns valid SYSTEM_HEALTH.md content
- [ ] `create_company_handbook_template()` returns content with all 7 sections + HTML comments
- [ ] `create_business_goals_template()` returns content with revenue/metrics/projects
- [ ] `create_vault_gitignore()` returns .gitignore excluding .internal/, attachments/, Logs/
- [ ] `setup_vault()` creates all folders + templates + .internal/ + .gitignore
- [ ] `setup_vault()` is idempotent — does NOT overwrite existing files
- [ ] `main()` handles errors with proper exit codes
- [ ] `if __name__ == '__main__': main()` at bottom
- [ ] All functions have type hints and Google-style docstrings
- [ ] Uses `logging.getLogger(__name__)` (not print)
- [ ] No `print()` statements
- [ ] No bare `except:` clauses
- [ ] `encoding='utf-8'` on all file operations
- [ ] Single quotes used throughout
- [ ] `tests/unit/test_setup_vault.py` created with module docstring
- [ ] All test methods have docstrings and `-> None` return type
- [ ] Idempotency tested: running twice doesn't overwrite
- [ ] All tests pass: `uv run pytest tests/unit/test_setup_vault.py -v`
- [ ] Linting passes: `uv run ruff check scripts/setup_vault.py tests/unit/test_setup_vault.py`
- [ ] Type checking passes: `uv run pyright scripts/setup_vault.py`
- [ ] Git commit: `feat(setup): automated vault initialization script`