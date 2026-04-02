"""Tests for vault setup script."""

import sys
from pathlib import Path

import pytest

# Import the functions from the script
# Since setup_vault.py is in scripts/, we need to handle the import
# The test can import from the module after ensuring the path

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

from ai_employee.exceptions import ConfigurationError


class TestGetVaultPath:
    """Tests for get_vault_path function."""

    def test_from_positional_arg(self) -> None:
        """Test vault path from positional CLI argument."""

        class MockArgs:
            vault_path = '/test/path'

        args = MockArgs()
        result = get_vault_path(args)
        assert result == Path('/test/path').resolve()

    def test_from_env_var(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test vault path from VAULT_PATH env var."""

        class MockArgs:
            vault_path = None

        monkeypatch.setenv('VAULT_PATH', '/test/path')
        args = MockArgs()
        result = get_vault_path(args)
        assert result == Path('/test/path').resolve()

    def test_missing_raises_configuration_error(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that missing vault path raises ConfigurationError."""

        class MockArgs:
            vault_path = None

        monkeypatch.delenv('VAULT_PATH', raising=False)
        args = MockArgs()

        with pytest.raises(ConfigurationError):
            get_vault_path(args)

    def test_returns_resolved_path(self) -> None:
        """Test that returned path is resolved to absolute."""

        class MockArgs:
            vault_path = 'relative/path'

        args = MockArgs()
        result = get_vault_path(args)
        assert result.is_absolute()


class TestWriteTemplateFile:
    """Tests for write_template_file function."""

    def test_creates_file_when_missing(self, tmp_path: Path) -> None:
        """Test that file is created when it doesn't exist."""
        filepath = tmp_path / 'test.txt'
        content = 'test content'

        result = write_template_file(filepath, content)

        assert result is True
        assert filepath.exists()
        assert filepath.read_text(encoding='utf-8') == content

    def test_returns_true_when_created(self, tmp_path: Path) -> None:
        """Test that True is returned when file is created."""
        filepath = tmp_path / 'test.txt'
        content = 'test content'

        result = write_template_file(filepath, content)

        assert result is True

    def test_skips_existing_file(self, tmp_path: Path) -> None:
        """Test that existing file is not overwritten."""
        filepath = tmp_path / 'test.txt'
        original_content = 'original content'
        filepath.write_text(original_content, encoding='utf-8')
        new_content = 'new content'

        result = write_template_file(filepath, new_content)

        assert result is False
        assert filepath.read_text(encoding='utf-8') == original_content

    def test_returns_false_when_skipped(self, tmp_path: Path) -> None:
        """Test that False is returned when file already exists."""
        filepath = tmp_path / 'test.txt'
        original_content = 'original content'
        filepath.write_text(original_content, encoding='utf-8')

        result = write_template_file(filepath, 'new content')

        assert result is False

    def test_creates_parent_directories(self, tmp_path: Path) -> None:
        """Test that parent directories are created if needed."""
        filepath = tmp_path / 'subdir' / 'deep' / 'test.txt'
        content = 'test content'

        result = write_template_file(filepath, content)

        assert result is True
        assert filepath.exists()
        assert filepath.read_text(encoding='utf-8') == content

    def test_preserves_existing_content(self, tmp_path: Path) -> None:
        """Test that existing file content is not modified."""
        filepath = tmp_path / 'test.txt'
        original_content = 'original content'
        filepath.write_text(original_content, encoding='utf-8')
        new_content = 'new content'

        write_template_file(filepath, new_content)

        assert filepath.read_text(encoding='utf-8') == original_content


class TestTemplateContent:
    """Tests for template content generation functions."""

    def test_dashboard_template_has_system_status(self) -> None:
        """Test that dashboard template includes system status section."""
        content = create_dashboard_template()
        assert 'System Status' in content
        assert 'Gmail Watcher' in content
        assert 'File Watcher' in content

    def test_dashboard_template_has_pending_actions(self) -> None:
        """Test that dashboard template includes pending actions table."""
        content = create_dashboard_template()
        assert 'Pending Actions' in content
        assert '# | Task | Type | Priority' in content

    def test_dashboard_template_has_quick_stats(self) -> None:
        """Test that dashboard template includes quick stats."""
        content = create_dashboard_template()
        assert 'Quick Stats' in content
        assert 'Inbox | 0' in content

    def test_dashboard_template_has_last_updated(self) -> None:
        """Test that dashboard has 'Last updated: never'."""
        content = create_dashboard_template()
        assert 'Last updated: never' in content

    def test_system_health_has_all_components(self) -> None:
        """Test that system health lists all 4 components."""
        content = create_system_health_template()
        assert 'Gmail Watcher' in content
        assert 'File Watcher' in content
        assert 'Orchestrator' in content
        assert 'Watchdog' in content

    def test_system_health_has_not_started_status(self) -> None:
        """Test that all components show 'Not Started'."""
        content = create_system_health_template()
        assert 'Not Started' in content
        # Check all components have 'Not Started' status
        lines = content.split('\n')
        for line in lines:
            if ('Watcher' in line or 'Orchestrator' in line or 'Watchdog' in line) and '|' in line:
                assert 'Not Started' in line

    def test_company_handbook_has_all_seven_sections(self) -> None:
        """Test that handbook has all 7 required sections."""
        content = create_company_handbook_template()
        assert '## 1.' in content
        assert '## 2.' in content
        assert '## 3.' in content
        assert '## 4.' in content
        assert '## 5.' in content
        assert '## 6.' in content
        assert '## 7.' in content

    def test_company_handbook_has_edit_comments(self) -> None:
        """Test that handbook has instructional HTML comments."""
        content = create_company_handbook_template()
        assert '<!--' in content
        assert 'Edit each section' in content or 'file configures' in content

    def test_business_goals_has_revenue_section(self) -> None:
        """Test that goals template has revenue targets."""
        content = create_business_goals_template()
        assert 'Revenue Targets' in content
        assert 'Monthly Target:' in content

    def test_business_goals_has_projects_section(self) -> None:
        """Test that goals template has active projects."""
        content = create_business_goals_template()
        assert 'Active Projects' in content
        assert 'Project 1:' in content

    def test_vault_gitignore_excludes_internal(self) -> None:
        """Test that .gitignore excludes .internal/ directory."""
        content = create_vault_gitignore()
        assert '.internal/' in content

    def test_vault_gitignore_excludes_attachments(self) -> None:
        """Test that .gitignore excludes Inbox/attachments/."""
        content = create_vault_gitignore()
        assert 'Inbox/attachments/' in content

    def test_vault_gitignore_excludes_logs(self) -> None:
        """Test that .gitignore excludes Logs/."""
        content = create_vault_gitignore()
        assert 'Logs/' in content


class TestSetupVault:
    """Tests for setup_vault orchestrator function."""

    def test_creates_all_state_folders(self, tmp_path: Path) -> None:
        """Test that all 10 state folders from FOLDER_NAMES are created."""
        from ai_employee.utils.vault import FOLDER_NAMES

        setup_vault(tmp_path)

        for folder_name in FOLDER_NAMES:
            folder_path = tmp_path / folder_name
            assert folder_path.exists()
            assert folder_path.is_dir()

    def test_creates_attachments_dir(self, tmp_path: Path) -> None:
        """Test that Inbox/attachments/ directory is created."""
        setup_vault(tmp_path)

        attachments_path = tmp_path / 'Inbox' / 'attachments'
        assert attachments_path.exists()
        assert attachments_path.is_dir()

    def test_creates_internal_dir(self, tmp_path: Path) -> None:
        """Test that .internal/ directory is created."""
        setup_vault(tmp_path)

        internal_path = tmp_path / '.internal'
        assert internal_path.exists()
        assert internal_path.is_dir()

    def test_creates_dashboard(self, tmp_path: Path) -> None:
        """Test that Dashboard.md is created with correct content."""
        setup_vault(tmp_path)

        dashboard_path = tmp_path / 'Dashboard.md'
        assert dashboard_path.exists()

        content = dashboard_path.read_text(encoding='utf-8')
        assert 'Last updated: never' in content
        assert 'System Status' in content

    def test_creates_system_health(self, tmp_path: Path) -> None:
        """Test that SYSTEM_HEALTH.md is created with correct content."""
        setup_vault(tmp_path)

        health_path = tmp_path / 'SYSTEM_HEALTH.md'
        assert health_path.exists()

        content = health_path.read_text(encoding='utf-8')
        assert 'System Health' in content
        assert 'Not Started' in content

    def test_creates_company_handbook(self, tmp_path: Path) -> None:
        """Test that Config/Company_Handbook.md is created."""
        setup_vault(tmp_path)

        handbook_path = tmp_path / 'Config' / 'Company_Handbook.md'
        assert handbook_path.exists()

        content = handbook_path.read_text(encoding='utf-8')
        assert 'Company Handbook' in content
        assert '## 1.' in content

    def test_creates_business_goals(self, tmp_path: Path) -> None:
        """Test that Config/Business_Goals.md is created."""
        setup_vault(tmp_path)

        goals_path = tmp_path / 'Config' / 'Business_Goals.md'
        assert goals_path.exists()

        content = goals_path.read_text(encoding='utf-8')
        assert 'Business Goals' in content
        assert 'Revenue Targets' in content

    def test_creates_vault_gitignore(self, tmp_path: Path) -> None:
        """Test that .gitignore is created in vault root."""
        setup_vault(tmp_path)

        gitignore_path = tmp_path / '.gitignore'
        assert gitignore_path.exists()

        content = gitignore_path.read_text(encoding='utf-8')
        assert '.internal/' in content
        assert 'Inbox/attachments/' in content

    def test_idempotent_does_not_overwrite(self, tmp_path: Path) -> None:
        """Test that running setup twice doesn't overwrite edited files."""
        # First run - creates files
        setup_vault(tmp_path)

        # Edit a file
        dashboard_path = tmp_path / 'Dashboard.md'
        edited_content = '# My Custom Dashboard\n\nEdited by user.\n'
        dashboard_path.write_text(edited_content, encoding='utf-8')

        # Run setup again
        setup_vault(tmp_path)

        # Verify the edited content is preserved
        current_content = dashboard_path.read_text(encoding='utf-8')
        assert current_content == edited_content

    def test_logs_actions(
        self,
        tmp_path: Path,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Test that setup logs every action it takes."""
        import logging

        with caplog.at_level(logging.INFO):
            setup_vault(tmp_path)

        # Check for key log messages
        log_messages = [record.message for record in caplog.records]
        assert any('Setting up vault at:' in msg for msg in log_messages)
        assert any('Created folder structure' in msg for msg in log_messages)
        assert any('Vault setup complete!' in msg for msg in log_messages)


class TestSetupVaultEdgeCases:
    """Tests for edge cases in vault setup."""

    def test_vault_path_created_if_missing(self, tmp_path: Path) -> None:
        """Test that the vault root directory is created if it doesn't exist."""
        vault_path = tmp_path / 'new_vault'

        setup_vault(vault_path)

        assert vault_path.exists()
        assert (vault_path / 'Inbox').exists()

    def test_partial_setup_can_be_completed(self, tmp_path: Path) -> None:
        """Test that a partially set up vault can be completed."""
        # Create some folders manually
        (tmp_path / 'Inbox').mkdir()
        (tmp_path / 'Config').mkdir()

        # Run setup - should complete the rest
        setup_vault(tmp_path)

        # Verify all folders exist
        from ai_employee.utils.vault import FOLDER_NAMES

        for folder_name in FOLDER_NAMES:
            folder_path = tmp_path / folder_name
            assert folder_path.exists()

        # Verify template files exist
        assert (tmp_path / 'Dashboard.md').exists()
        assert (tmp_path / 'Config' / 'Company_Handbook.md').exists()
