# Current Task: 4.2 — Dashboard Generation

## Objective
Build a standalone DashboardGenerator class that produces a formatted `Dashboard.md` from the current vault state. The dashboard shows system status, pending actions, approval queue, recent activity, and quick stats. It is designed to be called by the orchestrator on a separate timer (every 5 minutes), but is fully independent and testable on its own. Email addresses and sensitive data are masked in the output.

## Files to Create

### 1. Implementation File
**Path:** `src/ai_employee/orchestrator/dashboard.py`
**Action:** Create new file

### 2. Test File
**Path:** `tests/unit/test_dashboard.py`
**Action:** Create new file

---

## Dependencies

```python
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_employee.exceptions import VaultError
from ai_employee.models.log_entry import LogEntry
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import parse_frontmatter
from ai_employee.utils.security import mask_sensitive_data
from ai_employee.utils.vault import FOLDER_NAMES, VaultManager
```

---

## Architecture Overview

```
DashboardGenerator
├── __init__()                    — Accepts VaultManager, LogWriter
├── generate()                    — Full pipeline: gather data → format → write
├── generate_content()            — Returns the complete Dashboard.md string
├── _get_system_status()          — Parse SYSTEM_HEALTH.md for component statuses
├── _get_pending_actions()        — Scan /Needs_Action, return summaries
├── _get_approval_queue()         — Scan /Pending_Approval, return summaries
├── _get_recent_activity()        — Read last 20 log entries
├── _get_quick_stats()            — Count files in each folder
├── _format_system_status()       — Format status section as Markdown table
├── _format_pending_actions()     — Format pending section as Markdown table
├── _format_approval_queue()      — Format approval section as Markdown table
├── _format_recent_activity()     — Format activity section as list
├── _format_quick_stats()         — Format stats section as Markdown table

Dashboard.md Layout:
    # Dashboard
    > Last updated: <timestamp>
    
    ## System Status
    | Component | Status | PID | Last Seen |
    
    ## Pending Actions (N items)
    | File | Type | Priority | Created | Subject |
    
    ## Approval Queue (N items)
    | File | Action | Risk | Expires | Description |
    
    ## Recent Activity
    - [timestamp] component: action — result
    
    ## Quick Stats
    | Folder | Count |
```

---

## DashboardGenerator Class

```python
class DashboardGenerator:
    """Generates Dashboard.md from current vault state.

    Produces a formatted Markdown dashboard showing:
    - System component statuses (from SYSTEM_HEALTH.md)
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
```

### Constructor

```python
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
```

**Behavior:**
- Store both parameters as private attributes
- Create logger: `self._logger = logging.getLogger('dashboard')`

---

### generate()

```python
def generate(self) -> None:
    """Generate and write Dashboard.md to the vault root.

    Calls generate_content() to build the dashboard string,
    then writes it to the vault root as Dashboard.md.
    Logs the generation.
    """
```

**Behavior:**
```python
self._logger.debug('Generating dashboard')
content = self.generate_content()
dashboard_path = self._vault_manager.vault_path / 'Dashboard.md'
dashboard_path.write_text(content, encoding='utf-8')
self._logger.info('Dashboard updated')
self._log_writer.log_action(
    component='dashboard',
    action='generate',
    result='success',
)
```

---

### generate_content()

```python
def generate_content(self) -> str:
    """Generate the complete Dashboard.md content string.

    Gathers data from all sources, formats each section,
    and combines into the final Markdown string. All
    sensitive data is masked.

    Returns:
        Complete Dashboard.md content as a string.
    """
```

**Behavior:**
```python
now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

# Gather data
system_status = self._get_system_status()
pending_actions = self._get_pending_actions()
approval_queue = self._get_approval_queue()
recent_activity = self._get_recent_activity()
quick_stats = self._get_quick_stats()

# Format sections
sections = [
    f'# Dashboard\n\n> Last updated: {now}\n',
    self._format_system_status(system_status),
    self._format_pending_actions(pending_actions),
    self._format_approval_queue(approval_queue),
    self._format_recent_activity(recent_activity),
    self._format_quick_stats(quick_stats),
]

content = '\n---\n\n'.join(sections)

# Mask sensitive data in final output
return mask_sensitive_data(content)
```

---

### _get_system_status()

```python
def _get_system_status(self) -> list[dict[str, str]]:
    """Read component statuses from SYSTEM_HEALTH.md.

    Parses the SYSTEM_HEALTH.md file in the vault root to
    extract component status information. If the file doesn't
    exist or can't be parsed, returns default "unknown" statuses.

    Returns:
        List of dicts with keys: name, status, pid, last_seen.
    """
```

**Behavior:**
```python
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
                components.append({
                    'name': parts[0],
                    'status': parts[1],
                    'pid': parts[2],
                    'last_seen': parts[3],
                })
        elif in_table and '|' not in line:
            break

    return components if components else default_components
except Exception as e:
    self._logger.warning('Failed to parse SYSTEM_HEALTH.md: %s', e)
    return default_components
```

---

### _get_pending_actions()

```python
def _get_pending_actions(self) -> list[dict[str, str]]:
    """Scan /Needs_Action for pending task summaries.

    Returns:
        List of dicts with keys: file, type, priority, created, subject.
    """
```

**Behavior:**
```python
files = self._vault_manager.scan_folder(
    'Needs_Action', sort_by_priority=True,
)
actions: list[dict[str, str]] = []

for filepath in files:
    try:
        content = self._vault_manager.read_task_file(
            filepath.name, 'Needs_Action',
        )
        metadata, _ = parse_frontmatter(content)
        actions.append({
            'file': filepath.name,
            'type': str(metadata.get('type', 'unknown')),
            'priority': str(metadata.get('priority', 'medium')),
            'created': str(metadata.get('created', 'unknown')),
            'subject': str(metadata.get('subject', filepath.stem)),
        })
    except (VaultError, ValueError) as e:
        self._logger.warning(
            'Failed to read %s for dashboard: %s', filepath.name, e,
        )
        actions.append({
            'file': filepath.name,
            'type': 'unknown',
            'priority': 'unknown',
            'created': 'unknown',
            'subject': filepath.stem,
        })

return actions
```

---

### _get_approval_queue()

```python
def _get_approval_queue(self) -> list[dict[str, str]]:
    """Scan /Pending_Approval for approval request summaries.

    Returns:
        List of dicts with keys: file, action, risk, expires, description.
    """
```

**Behavior:**
```python
files = self._vault_manager.scan_folder('Pending_Approval')
approvals: list[dict[str, str]] = []

for filepath in files:
    try:
        content = self._vault_manager.read_task_file(
            filepath.name, 'Pending_Approval',
        )
        metadata, _ = parse_frontmatter(content)
        approvals.append({
            'file': filepath.name,
            'action': str(metadata.get('action_type', 'unknown')),
            'risk': str(metadata.get('risk_level', 'unknown')),
            'expires': str(metadata.get('expires', 'unknown')),
            'description': str(metadata.get('description', '')),
        })
    except (VaultError, ValueError) as e:
        self._logger.warning(
            'Failed to read %s for dashboard: %s', filepath.name, e,
        )
        approvals.append({
            'file': filepath.name,
            'action': 'unknown',
            'risk': 'unknown',
            'expires': 'unknown',
            'description': '',
        })

return approvals
```

---

### _get_recent_activity()

```python
def _get_recent_activity(self) -> list[dict[str, str]]:
    """Read the last 20 log entries.

    Returns:
        List of dicts with keys: timestamp, component, action, result.
    """
```

**Behavior:**
```python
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
    self._logger.warning('Failed to read recent log entries: %s', e)
    return []
```

---

### _get_quick_stats()

```python
def _get_quick_stats(self) -> dict[str, int]:
    """Count files in each vault folder.

    Returns:
        Dict mapping folder names to file counts.
    """
```

**Behavior:**
```python
stats: dict[str, int] = {}
for folder in FOLDER_NAMES:
    try:
        stats[folder] = self._vault_manager.count_files(folder)
    except VaultError:
        stats[folder] = 0

return stats
```

---

### _format_system_status()

```python
def _format_system_status(
    self, statuses: list[dict[str, str]],
) -> str:
    """Format system status as a Markdown section.

    Args:
        statuses: List of component status dicts.

    Returns:
        Formatted Markdown string for the system status section.
    """
```

**Behavior:**
```python
lines = [
    '## System Status\n',
    '| Component | Status | PID | Last Seen |',
    '|-----------|--------|-----|-----------|',
]
for comp in statuses:
    lines.append(
        f'| {comp["name"]} | {comp["status"]} '
        f'| {comp["pid"]} | {comp["last_seen"]} |'
    )
return '\n'.join(lines) + '\n'
```

---

### _format_pending_actions()

```python
def _format_pending_actions(
    self, actions: list[dict[str, str]],
) -> str:
    """Format pending actions as a Markdown section.

    Args:
        actions: List of pending action dicts.

    Returns:
        Formatted Markdown string for the pending actions section.
    """
```

**Behavior:**
```python
count = len(actions)
lines = [
    f'## Pending Actions ({count} items)\n',
]
if not actions:
    lines.append('No pending actions.\n')
    return '\n'.join(lines)

lines.extend([
    '| File | Type | Priority | Created | Subject |',
    '|------|------|----------|---------|---------|',
])
for action in actions:
    lines.append(
        f'| {action["file"]} | {action["type"]} '
        f'| {action["priority"]} | {action["created"]} '
        f'| {action["subject"]} |'
    )
return '\n'.join(lines) + '\n'
```

---

### _format_approval_queue()

```python
def _format_approval_queue(
    self, approvals: list[dict[str, str]],
) -> str:
    """Format approval queue as a Markdown section.

    Args:
        approvals: List of approval request dicts.

    Returns:
        Formatted Markdown string for the approval queue section.
    """
```

**Behavior:**
```python
count = len(approvals)
lines = [
    f'## Approval Queue ({count} items)\n',
]
if not approvals:
    lines.append('No pending approvals.\n')
    return '\n'.join(lines)

lines.extend([
    '| File | Action | Risk | Expires | Description |',
    '|------|--------|------|---------|-------------|',
])
for approval in approvals:
    lines.append(
        f'| {approval["file"]} | {approval["action"]} '
        f'| {approval["risk"]} | {approval["expires"]} '
        f'| {approval["description"]} |'
    )
return '\n'.join(lines) + '\n'
```

---

### _format_recent_activity()

```python
def _format_recent_activity(
    self, activities: list[dict[str, str]],
) -> str:
    """Format recent activity as a Markdown section.

    Args:
        activities: List of activity dicts.

    Returns:
        Formatted Markdown string for the recent activity section.
    """
```

**Behavior:**
```python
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
        f'{activity["action"]} — {activity["result"]}'
    )
return '\n'.join(lines) + '\n'
```

---

### _format_quick_stats()

```python
def _format_quick_stats(
    self, stats: dict[str, int],
) -> str:
    """Format quick stats as a Markdown section.

    Args:
        stats: Dict mapping folder names to file counts.

    Returns:
        Formatted Markdown string for the quick stats section.
    """
```

**Behavior:**
```python
lines = [
    '## Quick Stats\n',
    '| Folder | Count |',
    '|--------|-------|',
]
for folder, count in stats.items():
    lines.append(f'| {folder} | {count} |')
return '\n'.join(lines) + '\n'
```

---

## Module Structure

```python
"""Dashboard generator for the AI Employee vault.

This module provides the DashboardGenerator class that produces
a formatted Dashboard.md from the current vault state. The
dashboard provides a real-time overview of:

- System component statuses
- Pending actions awaiting processing
- Approval requests awaiting human decision
- Recent activity log entries
- Quick stats (file counts per folder)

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
```

---

## Tests to Implement

### tests/unit/test_dashboard.py

```python
"""Tests for DashboardGenerator module."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from ai_employee.orchestrator.dashboard import DashboardGenerator
from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter, parse_frontmatter
from ai_employee.utils.vault import FOLDER_NAMES, VaultManager
```

### Test Helpers

```python
def _create_task_in_folder(
    vault_manager: VaultManager,
    folder: str,
    filename: str,
    task_type: str = 'email',
    priority: str = 'medium',
    subject: str = 'Test task',
    from_address: str = 'user@example.com',
) -> Path:
    """Create a task file in a specific folder."""
    metadata: dict[str, Any] = {
        'type': task_type,
        'created': '2026-01-07T10:30:00Z',
        'status': 'needs_action',
        'priority': priority,
        'source': 'test',
        'subject': subject,
        'from': from_address,
    }
    body = f'# {subject}\n\nContent from {from_address}.\n'
    content = generate_frontmatter(metadata, body)
    return vault_manager.write_task_file(filename, content, folder)


def _create_approval_in_folder(
    vault_manager: VaultManager,
    filename: str,
    action_type: str = 'send_email',
    risk_level: str = 'medium',
    description: str = 'Test approval',
    expires: str | None = None,
) -> Path:
    """Create an approval file in Pending_Approval."""
    if expires is None:
        expires = (
            datetime.now(timezone.utc) + timedelta(hours=24)
        ).strftime('%Y-%m-%dT%H:%M:%SZ')
    metadata: dict[str, Any] = {
        'action_type': action_type,
        'request_id': f'APPROVAL_{action_type}_test',
        'created': '2026-01-07T10:35:00Z',
        'expires': expires,
        'status': 'pending',
        'risk_level': risk_level,
        'description': description,
        'task_file': 'EMAIL_test.md',
    }
    body = '# Approval\n\nTest.\n'
    content = generate_frontmatter(metadata, body)
    return vault_manager.write_task_file(
        filename, content, 'Pending_Approval',
    )


def _create_system_health(vault_path: Path) -> None:
    """Create a SYSTEM_HEALTH.md file in vault root."""
    content = (
        '# System Health\n'
        '\n'
        '> Last checked: 2026-01-07T10:30:00Z\n'
        '\n'
        '| Component | Status | PID | Last Seen |\n'
        '|-----------|--------|-----|----------|\n'
        '| Gmail Watcher | 🟢 Running | 12345 | 2026-01-07T10:30:00Z |\n'
        '| File Watcher | 🟢 Running | 12346 | 2026-01-07T10:29:55Z |\n'
        '| Orchestrator | 🟡 Degraded | 12347 | 2026-01-07T10:28:00Z |\n'
    )
    (vault_path / 'SYSTEM_HEALTH.md').write_text(content, encoding='utf-8')
```

### Test Fixtures

```python
@pytest.fixture
def dashboard_generator(
    vault_manager: VaultManager,
    log_writer: LogWriter,
) -> DashboardGenerator:
    """Create a DashboardGenerator for testing."""
    return DashboardGenerator(
        vault_manager=vault_manager,
        log_writer=log_writer,
    )
```

### Test Classes and Methods

```python
class TestDashboardGeneratorInit:
    """Tests for DashboardGenerator initialization."""

    def test_stores_vault_manager(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that vault_manager is stored."""

    def test_stores_log_writer(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that log_writer is stored."""


class TestGenerate:
    """Tests for generate method — writes Dashboard.md."""

    def test_creates_dashboard_file(
        self, dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that Dashboard.md is created in vault root."""

    def test_overwrites_existing_dashboard(
        self, dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that existing Dashboard.md is overwritten."""

    def test_logs_generation(
        self, dashboard_generator: DashboardGenerator,
        log_writer: LogWriter,
    ) -> None:
        """Test that dashboard generation is logged."""


class TestGenerateContent:
    """Tests for generate_content method — full content string."""

    def test_includes_header(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that content starts with # Dashboard."""

    def test_includes_last_updated(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that Last updated timestamp is present."""

    def test_includes_system_status_section(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that System Status section is present."""

    def test_includes_pending_actions_section(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that Pending Actions section is present."""

    def test_includes_approval_queue_section(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that Approval Queue section is present."""

    def test_includes_recent_activity_section(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that Recent Activity section is present."""

    def test_includes_quick_stats_section(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that Quick Stats section is present."""

    def test_masks_email_addresses(
        self, dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that email addresses are masked in output."""

    def test_valid_markdown(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that output is valid Markdown."""


class TestGetSystemStatus:
    """Tests for _get_system_status method."""

    def test_parses_system_health_file(
        self, dashboard_generator: DashboardGenerator,
        sample_vault: Path,
    ) -> None:
        """Test that SYSTEM_HEALTH.md is parsed correctly."""

    def test_returns_defaults_when_missing(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that defaults are returned when file missing."""

    def test_returns_correct_component_count(
        self, dashboard_generator: DashboardGenerator,
        sample_vault: Path,
    ) -> None:
        """Test that all components are returned."""


class TestGetPendingActions:
    """Tests for _get_pending_actions method."""

    def test_returns_pending_items(
        self, dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that pending action items are returned."""

    def test_empty_folder_returns_empty_list(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that empty Needs_Action returns empty list."""

    def test_reads_frontmatter_fields(
        self, dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that type, priority, subject are extracted."""


class TestGetApprovalQueue:
    """Tests for _get_approval_queue method."""

    def test_returns_approval_items(
        self, dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that approval items are returned."""

    def test_empty_folder_returns_empty_list(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that empty Pending_Approval returns empty list."""

    def test_reads_approval_fields(
        self, dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that action_type, risk, expires are extracted."""


class TestGetRecentActivity:
    """Tests for _get_recent_activity method."""

    def test_returns_log_entries(
        self, dashboard_generator: DashboardGenerator,
        log_writer: LogWriter,
    ) -> None:
        """Test that recent log entries are returned."""

    def test_empty_logs_returns_empty(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that empty logs return empty list."""


class TestGetQuickStats:
    """Tests for _get_quick_stats method."""

    def test_returns_counts_for_all_folders(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that counts are returned for all folders."""

    def test_accurate_counts(
        self, dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that file counts match actual files."""


class TestFormatSections:
    """Tests for _format_* methods."""

    def test_format_system_status_table(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test system status table formatting."""

    def test_format_pending_actions_table(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test pending actions table formatting."""

    def test_format_pending_actions_empty(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test empty pending actions message."""

    def test_format_approval_queue_table(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test approval queue table formatting."""

    def test_format_approval_queue_empty(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test empty approval queue message."""

    def test_format_recent_activity_list(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test recent activity list formatting."""

    def test_format_recent_activity_empty(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test empty recent activity message."""

    def test_format_quick_stats_table(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test quick stats table formatting."""

    def test_format_includes_correct_headers(
        self, dashboard_generator: DashboardGenerator,
    ) -> None:
        """Test that tables have correct column headers."""


class TestDashboardPerformance:
    """Tests for dashboard generation performance."""

    def test_generation_under_5_seconds(
        self, dashboard_generator: DashboardGenerator,
        vault_manager: VaultManager,
    ) -> None:
        """Test that dashboard generation completes quickly with many files."""
```

---

## Completion Checklist

- [ ] `src/ai_employee/orchestrator/dashboard.py` has module-level docstring
- [ ] `DashboardGenerator.__init__()` accepts vault_manager and log_writer
- [ ] `generate()` writes Dashboard.md to vault root
- [ ] `generate()` logs the generation via log_writer
- [ ] `generate_content()` returns complete dashboard string
- [ ] `generate_content()` includes Last updated timestamp
- [ ] `generate_content()` calls mask_sensitive_data() on final output
- [ ] `_get_system_status()` parses SYSTEM_HEALTH.md table
- [ ] `_get_system_status()` returns defaults when file missing
- [ ] `_get_pending_actions()` scans /Needs_Action and reads frontmatter
- [ ] `_get_approval_queue()` scans /Pending_Approval and reads frontmatter
- [ ] `_get_recent_activity()` reads last 20 log entries via LogWriter
- [ ] `_get_quick_stats()` counts files in all FOLDER_NAMES
- [ ] `_format_system_status()` produces valid Markdown table
- [ ] `_format_pending_actions()` handles empty case with message
- [ ] `_format_approval_queue()` handles empty case with message
- [ ] `_format_recent_activity()` handles empty case with message
- [ ] `_format_quick_stats()` produces valid Markdown table
- [ ] All methods have type hints and Google-style docstrings
- [ ] Uses `logging.getLogger('dashboard')`
- [ ] No print() statements
- [ ] No bare except: (uses specific exceptions + one broad Exception for SYSTEM_HEALTH parsing)
- [ ] Single quotes throughout
- [ ] Tests: 10 classes with 30+ test methods, all with docstrings and -> None
- [ ] Tests use conftest fixtures: sample_vault, vault_manager, log_writer
- [ ] All tests pass: `python -m pytest tests/unit/test_dashboard.py -v`
- [ ] Linting passes: `python -m ruff check src/ai_employee/orchestrator/dashboard.py tests/unit/test_dashboard.py`
- [ ] Type checking passes: `python -m pyright src/ai_employee/orchestrator/dashboard.py`
- [ ] Git commit: `feat(orchestrator): auto-generated Dashboard.md from vault state`