"""Shared test fixtures for the AI Employee project.

This module provides pytest fixtures available to all tests (unit and
integration). Fixtures create isolated temporary vault structures,
pre-configured components, and mock objects for testing.

Fixtures:
    sample_vault: Complete vault structure in tmp_path
    vault_manager: VaultManager instance with sample vault
    log_writer: LogWriter instance with sample vault
    vault_manager_with_logging: VaultManager with attached LogWriter
    sample_email_file: Sample email task in Needs_Action
    sample_file_task: Sample file task in Inbox
    dry_run_env: Sets DRY_RUN=true
    live_mode_env: Sets DRY_RUN=false
    mock_gmail_service: MagicMock for Gmail API
    make_task_content: Factory for creating task file content
"""

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import generate_frontmatter
from ai_employee.utils.vault import FOLDER_NAMES, VaultManager


@pytest.fixture
def sample_vault(tmp_path: Path) -> Path:
    """Create a complete vault structure with template files.

    Creates all 10 state folders, Inbox/attachments/, .internal/,
    and populates Config/ with template handbook and goals files.
    Also creates Dashboard.md and SYSTEM_HEALTH.md templates.

    Args:
        tmp_path: Pytest temporary directory.

    Returns:
        Path to the vault root directory.
    """
    vault_path = tmp_path / 'vault'
    vault_path.mkdir()

    # Create all folders from FOLDER_NAMES
    for folder_name in FOLDER_NAMES:
        (vault_path / folder_name).mkdir()

    # Create Inbox/attachments/
    (vault_path / 'Inbox' / 'attachments').mkdir()

    # Create .internal/
    (vault_path / '.internal').mkdir()

    # Write Dashboard.md
    dashboard_content = '# Dashboard\n\n> Last updated: never\n'
    (vault_path / 'Dashboard.md').write_text(dashboard_content, encoding='utf-8')

    # Write SYSTEM_HEALTH.md
    health_content = '# System Health\n\n> Last checked: never\n'
    (vault_path / 'SYSTEM_HEALTH.md').write_text(health_content, encoding='utf-8')

    # Write Config/Company_Handbook.md
    handbook_content = (
        '# Company Handbook\n\n## 1. Company Identity\n\n- **Company Name:** Test Corp\n'
    )
    config_dir = vault_path / 'Config'
    (config_dir / 'Company_Handbook.md').write_text(handbook_content, encoding='utf-8')

    # Write Config/Business_Goals.md
    goals_content = '# Business Goals\n\n## Revenue Targets\n\n- **Monthly Target:** $10000\n'
    (config_dir / 'Business_Goals.md').write_text(goals_content, encoding='utf-8')

    return vault_path


@pytest.fixture
def vault_manager(sample_vault: Path) -> VaultManager:
    """Create a VaultManager instance with a pre-built vault.

    Uses the sample_vault fixture as the vault root. No LogWriter
    is attached (to keep tests simple and fast).

    Args:
        sample_vault: Path to the vault root from sample_vault fixture.

    Returns:
        Configured VaultManager instance.
    """
    return VaultManager(vault_path=sample_vault)


@pytest.fixture
def log_writer(sample_vault: Path) -> LogWriter:
    """Create a LogWriter instance pointing at the sample vault.

    Args:
        sample_vault: Path to the vault root from sample_vault fixture.

    Returns:
        Configured LogWriter instance.
    """
    return LogWriter(vault_path=sample_vault)


@pytest.fixture
def vault_manager_with_logging(
    sample_vault: Path,
    log_writer: LogWriter,
) -> VaultManager:
    """Create a VaultManager with an attached LogWriter.

    Useful for tests that need to verify logging behavior.

    Args:
        sample_vault: Path to the vault root.
        log_writer: LogWriter instance.

    Returns:
        VaultManager with logging enabled.
    """
    return VaultManager(vault_path=sample_vault, log_writer=log_writer)


@pytest.fixture
def sample_email_file(sample_vault: Path) -> Path:
    """Create a sample email task file in Needs_Action folder.

    Creates a realistic email task file with proper frontmatter
    that can be used in integration tests.

    Args:
        sample_vault: Path to the vault root.

    Returns:
        Path to the created email file.
    """
    metadata = {
        'type': 'email',
        'created': '2026-01-07T10:30:00Z',
        'status': 'needs_action',
        'priority': 'high',
        'source': 'gmail_watcher',
        'subject': 'Invoice Request for January',
        'message_id': 'test001',
    }
    body = (
        '# New Email: Invoice Request for January\n'
        '\n'
        '**From:** client@example.com\n'
        '**Subject:** Invoice Request for January\n'
        '**Received:** 2026-01-07T10:30:00Z\n'
        '\n'
        '## Content\n'
        '\n'
        'Please send the January invoice at your earliest convenience.\n'
        '\n'
        '## Suggested Actions\n'
        '\n'
        '- [ ] Analyze email content and intent\n'
        '- [ ] Draft appropriate response\n'
        '- [ ] Determine if any follow-up tasks are needed\n'
    )
    content = generate_frontmatter(metadata, body)

    email_path = sample_vault / 'Needs_Action' / 'EMAIL_test001.md'
    email_path.write_text(content, encoding='utf-8')

    return email_path


@pytest.fixture
def sample_file_task(sample_vault: Path) -> Path:
    """Create a sample file drop task in Inbox folder.

    Args:
        sample_vault: Path to the vault root.

    Returns:
        Path to the created file task.
    """
    metadata = {
        'type': 'file',
        'created': '2026-01-07T14:22:00Z',
        'status': 'pending',
        'priority': 'medium',
        'source': 'filesystem_watcher',
        'subject': 'New File: quarterly_report.pdf',
    }
    body = (
        '# New File: quarterly_report.pdf\n'
        '\n'
        '**File Name:** quarterly_report.pdf\n'
        '**Size:** 240.0 KB\n'
        '**Type:** PDF Document (.pdf)\n'
    )
    content = generate_frontmatter(metadata, body)

    file_path = sample_vault / 'Inbox' / 'FILE_report_20260107.md'
    file_path.write_text(content, encoding='utf-8')

    return file_path


@pytest.fixture
def dry_run_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set DRY_RUN=true in environment for the duration of the test.

    Args:
        monkeypatch: Pytest monkeypatch fixture.
    """
    monkeypatch.setenv('DRY_RUN', 'true')


@pytest.fixture
def live_mode_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set DRY_RUN=false in environment for the duration of the test.

    Args:
        monkeypatch: Pytest monkeypatch fixture.
    """
    monkeypatch.setenv('DRY_RUN', 'false')


@pytest.fixture
def mock_gmail_service() -> MagicMock:
    """Create a MagicMock for the Gmail API service object.

    Provides a pre-configured mock that mimics the structure of
    the Gmail API client for use in Gmail watcher tests.

    Returns:
        MagicMock configured as a Gmail service.
    """
    mock_service = MagicMock()
    mock_service.users().messages().list().execute.return_value = {'messages': []}
    mock_service.users().messages().get().execute.return_value = {}
    return mock_service


@pytest.fixture
def make_task_content() -> Any:
    """Provide a factory function for creating task file content.

    Returns a callable that generates Markdown content with
    valid frontmatter for testing.

    Returns:
        Callable that accepts optional overrides and returns content string.

    Example:
        >>> content = make_task_content(priority='critical', type='email')
    """

    def _make(
        task_type: str = 'email',
        status: str = 'pending',
        priority: str = 'medium',
        source: str = 'test',
        subject: str = 'Test Task',
        **extra: Any,
    ) -> str:
        metadata: dict[str, Any] = {
            'type': task_type,
            'created': '2026-01-07T10:30:00Z',
            'status': status,
            'priority': priority,
            'source': source,
            'subject': subject,
            **extra,
        }
        return generate_frontmatter(metadata, f'# {subject}\n\nTest content.\n')

    return _make
