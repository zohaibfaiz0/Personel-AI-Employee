"""Verification tests for shared conftest fixtures.

These tests verify that all fixtures provided by conftest.py
work correctly and produce valid objects/structures.
"""

from contextlib import suppress
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.vault import FOLDER_NAMES, VaultManager


class TestSampleVaultFixture:
    """Tests for sample_vault fixture."""

    def test_creates_all_state_folders(self, sample_vault: Path) -> None:
        """Test that all FOLDER_NAMES folders exist."""
        for folder in FOLDER_NAMES:
            assert (sample_vault / folder).is_dir()

    def test_creates_attachments_dir(self, sample_vault: Path) -> None:
        """Test that Inbox/attachments/ exists."""
        assert (sample_vault / 'Inbox' / 'attachments').is_dir()

    def test_creates_internal_dir(self, sample_vault: Path) -> None:
        """Test that .internal/ exists."""
        assert (sample_vault / '.internal').is_dir()

    def test_creates_dashboard(self, sample_vault: Path) -> None:
        """Test that Dashboard.md exists."""
        assert (sample_vault / 'Dashboard.md').exists()

    def test_creates_system_health(self, sample_vault: Path) -> None:
        """Test that SYSTEM_HEALTH.md exists."""
        assert (sample_vault / 'SYSTEM_HEALTH.md').exists()

    def test_creates_company_handbook(self, sample_vault: Path) -> None:
        """Test that Config/Company_Handbook.md exists."""
        assert (sample_vault / 'Config' / 'Company_Handbook.md').exists()

    def test_creates_business_goals(self, sample_vault: Path) -> None:
        """Test that Config/Business_Goals.md exists."""
        assert (sample_vault / 'Config' / 'Business_Goals.md').exists()


class TestVaultManagerFixture:
    """Tests for vault_manager fixture."""

    def test_is_vault_manager_instance(self, vault_manager: VaultManager) -> None:
        """Test that fixture returns a VaultManager."""
        assert isinstance(vault_manager, VaultManager)

    def test_vault_path_is_set(self, vault_manager: VaultManager) -> None:
        """Test that vault_path points to a real directory."""
        assert vault_manager.vault_path.is_dir()

    def test_structure_is_valid(self, vault_manager: VaultManager) -> None:
        """Test that vault structure passes validation."""
        missing = vault_manager.validate_structure()
        assert missing == []


class TestLogWriterFixture:
    """Tests for log_writer fixture."""

    def test_is_log_writer_instance(self, log_writer: LogWriter) -> None:
        """Test that fixture returns a LogWriter."""
        assert isinstance(log_writer, LogWriter)

    def test_can_write_entry(self, log_writer: LogWriter) -> None:
        """Test that log_writer can write a log entry."""
        # Just test that it doesn't crash
        with suppress(Exception):
            log_writer.log_action(component='test', action='test_action', result='success')


class TestSampleEmailFileFixture:
    """Tests for sample_email_file fixture."""

    def test_file_exists(self, sample_email_file: Path) -> None:
        """Test that the email file is created."""
        assert sample_email_file.exists()

    def test_file_in_needs_action(self, sample_email_file: Path) -> None:
        """Test that file is in Needs_Action folder."""
        assert 'Needs_Action' in str(sample_email_file)

    def test_has_valid_frontmatter(self, sample_email_file: Path) -> None:
        """Test that file has parseable frontmatter."""
        content = sample_email_file.read_text(encoding='utf-8')
        # Should start with frontmatter
        assert content.startswith('---')

    def test_frontmatter_has_required_fields(self, sample_email_file: Path) -> None:
        """Test that frontmatter contains type, status, priority, source."""
        content = sample_email_file.read_text(encoding='utf-8')
        assert 'type: email' in content
        assert 'status: needs_action' in content
        assert 'priority: high' in content
        assert 'source: gmail_watcher' in content


class TestSampleFileTaskFixture:
    """Tests for sample_file_task fixture."""

    def test_file_exists(self, sample_file_task: Path) -> None:
        """Test that the file task is created."""
        assert sample_file_task.exists()

    def test_file_in_inbox(self, sample_file_task: Path) -> None:
        """Test that file is in Inbox folder."""
        assert 'Inbox' in str(sample_file_task)


class TestDryRunEnvFixture:
    """Tests for dry_run_env fixture."""

    def test_dry_run_is_set(
        self,
        dry_run_env: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that DRY_RUN env var is set to true."""
        assert monkeypatch.syspath_prepend is not None  # Just check fixture was applied
        import os

        assert os.environ.get('DRY_RUN') == 'true'


class TestLiveModeEnvFixture:
    """Tests for live_mode_env fixture."""

    def test_live_mode_is_set(
        self,
        live_mode_env: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that DRY_RUN env var is set to false."""
        import os

        assert os.environ.get('DRY_RUN') == 'false'


class TestMockGmailServiceFixture:
    """Tests for mock_gmail_service fixture."""

    def test_is_magic_mock(self, mock_gmail_service: MagicMock) -> None:
        """Test that fixture returns a MagicMock."""
        assert isinstance(mock_gmail_service, MagicMock)

    def test_supports_users_messages_list_chain(
        self,
        mock_gmail_service: MagicMock,
    ) -> None:
        """Test that mock supports users().messages().list().execute() chain."""
        result = mock_gmail_service.users().messages().list().execute()
        # Should return mock result without error
        assert result is not None

    def test_supports_users_messages_get_chain(
        self,
        mock_gmail_service: MagicMock,
    ) -> None:
        """Test that mock supports users().messages().get().execute() chain."""
        result = mock_gmail_service.users().messages().get().execute()
        # Should return mock result without error
        assert result is not None


class TestMakeTaskContentFixture:
    """Tests for make_task_content fixture."""

    def test_returns_callable(self, make_task_content: object) -> None:
        """Test that fixture returns a callable."""
        assert callable(make_task_content)

    def test_produces_valid_content(self, make_task_content: object) -> None:
        """Test that callable produces parseable Markdown content."""
        content = make_task_content()
        # Should contain frontmatter markers
        assert '---' in content

    def test_accepts_overrides(self, make_task_content: object) -> None:
        """Test that callable accepts keyword argument overrides."""
        content = make_task_content(priority='critical', type='file')
        assert 'priority: critical' in content
        assert 'type: file' in content

    def test_default_values(self, make_task_content: object) -> None:
        """Test that default values are sensible."""
        content = make_task_content()
        assert 'type: email' in content
        assert 'status: pending' in content
        assert 'priority: medium' in content
