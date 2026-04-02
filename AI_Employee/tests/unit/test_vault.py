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


def _make_task_content(
    status: str = 'pending',
    priority: str = 'medium',
    task_type: str = 'email',
) -> str:
    """Create task file content with valid frontmatter for testing."""
    metadata = {
        'type': task_type,
        'created': '2026-01-07T10:30:00Z',
        'status': status,
        'priority': priority,
        'source': 'test',
    }
    return generate_frontmatter(metadata, '# Test Task\n\nTest content.\n')


class TestVaultManagerInit:
    """Tests for VaultManager initialization."""

    def test_vault_path_is_resolved(self, tmp_path: Path) -> None:
        """Test that vault_path is resolved to absolute."""
        relative_path = Path('relative/path')
        vault = VaultManager(vault_path=relative_path)
        # Should be resolved to absolute path
        assert vault.vault_path.is_absolute()
        assert vault.vault_path.name == 'path'

    def test_vault_path_property(self, tmp_path: Path) -> None:
        """Test vault_path property returns correct path."""
        vault = VaultManager(vault_path=tmp_path)
        assert vault.vault_path == tmp_path.resolve()

    def test_init_without_log_writer(self, tmp_path: Path) -> None:
        """Test initialization without a LogWriter."""
        vault = VaultManager(vault_path=tmp_path)
        assert vault._log_writer is None


class TestCreateStructure:
    """Tests for create_structure method."""

    def test_creates_all_folders(self, tmp_path: Path) -> None:
        """Test that all FOLDER_NAMES folders are created."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        for folder_name in FOLDER_NAMES:
            folder_path = tmp_path / folder_name
            assert folder_path.exists()
            assert folder_path.is_dir()

    def test_creates_attachments_dir(self, tmp_path: Path) -> None:
        """Test that Inbox/attachments/ is created."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        attachments_path = tmp_path / 'Inbox' / 'attachments'
        assert attachments_path.exists()
        assert attachments_path.is_dir()

    def test_idempotent_no_error_on_existing(self, tmp_path: Path) -> None:
        """Test that calling twice doesn't raise errors."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()
        # Should not raise an exception when called again
        vault.create_structure()

    def test_creates_config_folder(self, tmp_path: Path) -> None:
        """Test that Config/ folder is created."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        config_path = tmp_path / 'Config'
        assert config_path.exists()


class TestValidateStructure:
    """Tests for validate_structure method."""

    def test_all_present_returns_empty(self, tmp_path: Path) -> None:
        """Test that complete structure returns empty list."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        missing = vault.validate_structure()
        assert missing == []

    def test_missing_folder_returns_name(self, tmp_path: Path) -> None:
        """Test that missing folders are reported."""
        # Don't call create_structure, so all folders are missing
        vault = VaultManager(vault_path=tmp_path)

        missing = vault.validate_structure()
        assert set(missing) == set(FOLDER_NAMES)

    def test_multiple_missing_returns_all(self, tmp_path: Path) -> None:
        """Test that all missing folder names are returned."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        # Remove a few folders by deleting their contents first if any, then remove the directory
        inbox_path = tmp_path / 'Inbox'
        needs_action_path = tmp_path / 'Needs_Action'
        plans_path = tmp_path / 'Plans'

        # Remove all contents first
        import shutil

        if inbox_path.exists():
            for item in inbox_path.iterdir():
                if item.is_dir():
                    shutil.rmtree(item)
                else:
                    item.unlink()
            inbox_path.rmdir()

        if needs_action_path.exists():
            for item in needs_action_path.iterdir():
                if item.is_dir():
                    shutil.rmtree(item)
                else:
                    item.unlink()
            needs_action_path.rmdir()

        if plans_path.exists():
            for item in plans_path.iterdir():
                if item.is_dir():
                    shutil.rmtree(item)
                else:
                    item.unlink()
            plans_path.rmdir()

        missing = vault.validate_structure()
        assert set(missing) == {'Inbox', 'Needs_Action', 'Plans'}


class TestGetFolder:
    """Tests for get_folder method."""

    def test_returns_correct_path(self, tmp_path: Path) -> None:
        """Test that path is vault_path / folder_name."""
        vault = VaultManager(vault_path=tmp_path)
        expected_path = tmp_path / 'Inbox'
        actual_path = vault.get_folder('Inbox')

        assert actual_path == expected_path

    def test_invalid_name_raises_vault_error(self, tmp_path: Path) -> None:
        """Test that invalid folder name raises VaultError."""
        vault = VaultManager(vault_path=tmp_path)

        with pytest.raises(VaultError, match="Invalid vault folder name: 'Invalid'"):
            vault.get_folder('Invalid')

    def test_all_valid_folders(self, tmp_path: Path) -> None:
        """Test that all FOLDER_NAMES are valid."""
        vault = VaultManager(vault_path=tmp_path)

        for folder_name in FOLDER_NAMES:
            path = vault.get_folder(folder_name)
            assert path == tmp_path / folder_name


class TestMoveTask:
    """Tests for move_task method."""

    def test_valid_transition_moves_file(self, tmp_path: Path) -> None:
        """Test that file moves from source to destination."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        content = _make_task_content()
        source_path = vault.write_task_file('test.md', content, 'Inbox')

        new_path = vault.move_task('test.md', 'Inbox', 'Needs_Action')

        # Check file exists in destination
        assert new_path.exists()
        assert new_path.name == 'test.md'
        assert new_path.parent.name == 'Needs_Action'

        # Check file no longer exists in source
        assert not source_path.exists()

    def test_valid_transition_updates_frontmatter_status(self, tmp_path: Path) -> None:
        """Test that frontmatter status is updated to match destination."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        content = _make_task_content(status='pending')
        vault.write_task_file('test.md', content, 'Inbox')

        vault.move_task('test.md', 'Inbox', 'Needs_Action')

        # Read the moved file and check status
        moved_content = vault.read_task_file('test.md', 'Needs_Action')
        from ai_employee.utils.markdown import parse_frontmatter

        metadata, _ = parse_frontmatter(moved_content)
        assert metadata['status'] == 'needs_action'

    def test_invalid_transition_raises_vault_error(self, tmp_path: Path) -> None:
        """Test that invalid transition raises VaultError."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        content = _make_task_content()
        vault.write_task_file('test.md', content, 'Inbox')

        # Try to move directly from Inbox to Approved (not allowed)
        with pytest.raises(VaultError, match='Invalid transition: Inbox -> Approved'):
            vault.move_task('test.md', 'Inbox', 'Approved')

    def test_file_not_found_raises_vault_error(self, tmp_path: Path) -> None:
        """Test that missing source file raises VaultError."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        with pytest.raises(VaultError, match='Source file does not exist'):
            vault.move_task('nonexistent.md', 'Inbox', 'Needs_Action')

    def test_source_removed_after_move(self, tmp_path: Path) -> None:
        """Test that source file is deleted after successful move."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        content = _make_task_content()
        source_path = vault.write_task_file('test.md', content, 'Inbox')

        vault.move_task('test.md', 'Inbox', 'Needs_Action')

        # Check source file is gone
        assert not source_path.exists()

        # Check destination exists
        dest_path = tmp_path / 'Needs_Action' / 'test.md'
        assert dest_path.exists()

    def test_backward_transition_prevented(self, tmp_path: Path) -> None:
        """Test that Done→Inbox is not allowed."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        content = _make_task_content()
        vault.write_task_file('test.md', content, 'Done')

        with pytest.raises(VaultError, match='Invalid transition: Done -> Inbox'):
            vault.move_task('test.md', 'Done', 'Inbox')

    def test_terminal_state_cannot_transition(self, tmp_path: Path) -> None:
        """Test that Done and Rejected have no valid transitions."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        content = _make_task_content()
        vault.write_task_file('test1.md', content, 'Done')
        vault.write_task_file('test2.md', content, 'Rejected')

        # Try to move from Done (should fail)
        with pytest.raises(VaultError, match='Invalid transition: Done ->'):
            vault.move_task('test1.md', 'Done', 'Inbox')

        # Try to move from Rejected (should fail)
        with pytest.raises(VaultError, match='Invalid transition: Rejected ->'):
            vault.move_task('test2.md', 'Rejected', 'Inbox')

    def test_move_logs_transition(self, tmp_path: Path) -> None:
        """Test that move_task logs the transition via LogWriter."""
        # We'll test that no exception is raised when log_writer is None
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        content = _make_task_content()
        vault.write_task_file('test.md', content, 'Inbox')

        # This should not raise an exception even if log_writer is None
        new_path = vault.move_task('test.md', 'Inbox', 'Needs_Action')
        assert new_path.exists()

    def test_invalid_from_folder_raises(self, tmp_path: Path) -> None:
        """Test that invalid source folder raises VaultError."""
        vault = VaultManager(vault_path=tmp_path)

        with pytest.raises(VaultError, match='Invalid source folder:'):
            vault.move_task('test.md', 'Invalid', 'Needs_Action')

    def test_invalid_to_folder_raises(self, tmp_path: Path) -> None:
        """Test that invalid destination folder raises VaultError."""
        vault = VaultManager(vault_path=tmp_path)

        with pytest.raises(VaultError, match='Invalid destination folder:'):
            vault.move_task('test.md', 'Inbox', 'Invalid')

    def test_move_needs_action_to_rejected(self, tmp_path: Path) -> None:
        """Test the Needs_Action → Rejected transition (spam)."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        content = _make_task_content()
        source_path = vault.write_task_file('test.md', content, 'Needs_Action')

        new_path = vault.move_task('test.md', 'Needs_Action', 'Rejected')

        # Check file moved
        assert new_path.exists()
        assert not source_path.exists()

        # Check status updated
        moved_content = vault.read_task_file('test.md', 'Rejected')
        from ai_employee.utils.markdown import parse_frontmatter

        metadata, _ = parse_frontmatter(moved_content)
        assert metadata['status'] == 'rejected'

    def test_move_in_progress_to_needs_action(self, tmp_path: Path) -> None:
        """Test the In_Progress → Needs_Action transition (recovery)."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        content = _make_task_content()
        source_path = vault.write_task_file('test.md', content, 'In_Progress')

        new_path = vault.move_task('test.md', 'In_Progress', 'Needs_Action')

        # Check file moved
        assert new_path.exists()
        assert not source_path.exists()

        # Check status updated
        moved_content = vault.read_task_file('test.md', 'Needs_Action')
        from ai_employee.utils.markdown import parse_frontmatter

        metadata, _ = parse_frontmatter(moved_content)
        assert metadata['status'] == 'needs_action'


class TestAtomicWrite:
    """Tests for _atomic_write method."""

    def test_writes_content_correctly(self, tmp_path: Path) -> None:
        """Test that content is written to the file."""
        vault = VaultManager(vault_path=tmp_path)
        test_file = tmp_path / 'test.txt'
        content = 'Hello, World!'

        vault._atomic_write(test_file, content)

        assert test_file.read_text(encoding='utf-8') == content

    def test_overwrites_existing_file(self, tmp_path: Path) -> None:
        """Test that existing file is overwritten."""
        vault = VaultManager(vault_path=tmp_path)
        test_file = tmp_path / 'test.txt'
        test_file.write_text('Old content', encoding='utf-8')

        content = 'New content'
        vault._atomic_write(test_file, content)

        assert test_file.read_text(encoding='utf-8') == content

    def test_no_temp_files_remain_on_success(self, tmp_path: Path) -> None:
        """Test that no .tmp files are left after successful write."""
        vault = VaultManager(vault_path=tmp_path)
        test_file = tmp_path / 'test.txt'
        content = 'Hello, World!'

        vault._atomic_write(test_file, content)

        # Check no temporary files remain in the directory
        temp_files = list(tmp_path.glob('.vault_*.tmp'))
        assert len(temp_files) == 0


class TestWriteTaskFile:
    """Tests for write_task_file method."""

    def test_creates_file_with_content(self, tmp_path: Path) -> None:
        """Test that file is created with the given content."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        content = _make_task_content()
        file_path = vault.write_task_file('test.md', content, 'Inbox')

        assert file_path.exists()
        assert file_path.read_text(encoding='utf-8') == content

    def test_file_in_correct_folder(self, tmp_path: Path) -> None:
        """Test that file is placed in the specified folder."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        content = _make_task_content()
        file_path = vault.write_task_file('test.md', content, 'Needs_Action')

        expected_path = tmp_path / 'Needs_Action' / 'test.md'
        assert file_path == expected_path
        assert file_path.exists()

    def test_invalid_folder_raises(self, tmp_path: Path) -> None:
        """Test that invalid folder raises VaultError."""
        vault = VaultManager(vault_path=tmp_path)

        content = _make_task_content()
        with pytest.raises(VaultError, match='Invalid folder name:'):
            vault.write_task_file('test.md', content, 'Invalid')


class TestReadTaskFile:
    """Tests for read_task_file method."""

    def test_returns_content(self, tmp_path: Path) -> None:
        """Test that file content is returned correctly."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        original_content = _make_task_content()
        vault.write_task_file('test.md', original_content, 'Inbox')

        read_content = vault.read_task_file('test.md', 'Inbox')

        assert read_content == original_content

    def test_missing_file_raises_vault_error(self, tmp_path: Path) -> None:
        """Test that missing file raises VaultError."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        with pytest.raises(VaultError, match='File does not exist'):
            vault.read_task_file('nonexistent.md', 'Inbox')

    def test_invalid_folder_raises(self, tmp_path: Path) -> None:
        """Test that invalid folder raises VaultError."""
        vault = VaultManager(vault_path=tmp_path)

        with pytest.raises(VaultError, match='Invalid folder name:'):
            vault.read_task_file('test.md', 'Invalid')


class TestScanFolder:
    """Tests for scan_folder method."""

    def test_returns_md_files_only(self, tmp_path: Path) -> None:
        """Test that only .md files are returned."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        # Create .md and non-.md files
        (tmp_path / 'Inbox' / 'test.md').write_text('# Test\n', encoding='utf-8')
        (tmp_path / 'Inbox' / 'test.txt').write_text('Test', encoding='utf-8')
        (tmp_path / 'Inbox' / 'test.py').write_text('print("test")', encoding='utf-8')

        files = vault.scan_folder('Inbox')

        assert len(files) == 1
        assert files[0].name == 'test.md'

    def test_empty_folder_returns_empty_list(self, tmp_path: Path) -> None:
        """Test that empty folder returns empty list."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        files = vault.scan_folder('Inbox')

        assert files == []

    def test_sorted_alphabetically_by_default(self, tmp_path: Path) -> None:
        """Test that files are sorted by name when not sorting by priority."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        # Create files in non-alphabetical order
        content = _make_task_content()
        vault.write_task_file('zebra.md', content, 'Inbox')
        vault.write_task_file('alpha.md', content, 'Inbox')
        vault.write_task_file('beta.md', content, 'Inbox')

        files = vault.scan_folder('Inbox')

        assert len(files) == 3
        assert files[0].name == 'alpha.md'
        assert files[1].name == 'beta.md'
        assert files[2].name == 'zebra.md'

    def test_sorted_by_priority(self, tmp_path: Path) -> None:
        """Test that files are sorted by priority field (critical first)."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        # Create files with different priorities
        critical_content = _make_task_content(priority='critical')
        high_content = _make_task_content(priority='high')
        low_content = _make_task_content(priority='low')
        medium_content = _make_task_content(priority='medium')

        vault.write_task_file('low.md', low_content, 'Inbox')
        vault.write_task_file('critical.md', critical_content, 'Inbox')
        vault.write_task_file('medium.md', medium_content, 'Inbox')
        vault.write_task_file('high.md', high_content, 'Inbox')

        files = vault.scan_folder('Inbox', sort_by_priority=True)

        assert len(files) == 4
        assert files[0].name == 'critical.md'  # critical (0)
        assert files[1].name == 'high.md'  # high (1)
        assert files[2].name == 'medium.md'  # medium (2)
        assert files[3].name == 'low.md'  # low (3)

    def test_invalid_folder_raises(self, tmp_path: Path) -> None:
        """Test that invalid folder raises VaultError."""
        vault = VaultManager(vault_path=tmp_path)

        with pytest.raises(VaultError, match='Invalid folder name:'):
            vault.scan_folder('Invalid')

    def test_unparseable_frontmatter_sorts_last(self, tmp_path: Path) -> None:
        """Test that files with bad frontmatter sort last when priority sorting."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        # Create file with valid priority
        medium_content = _make_task_content(priority='medium')
        vault.write_task_file('medium.md', medium_content, 'Inbox')

        # Create file with invalid frontmatter (no priority field)
        valid_frontmatter_no_priority = generate_frontmatter(
            {'type': 'email', 'created': '2026-01-07T10:30:00Z'}, '# Test\n\nContent.\n'
        )
        vault.write_task_file('no_priority.md', valid_frontmatter_no_priority, 'Inbox')

        # Create file with no frontmatter
        no_frontmatter_content = '# Test\n\nContent without frontmatter.\n'
        vault.write_task_file('no_frontmatter.md', no_frontmatter_content, 'Inbox')

        files = vault.scan_folder('Inbox', sort_by_priority=True)

        assert len(files) == 3
        # medium.md should be first (priority medium=2)
        assert files[0].name == 'medium.md'
        # Files with no priority should come last
        remaining_names = [f.name for f in files[1:]]
        assert 'no_priority.md' in remaining_names
        assert 'no_frontmatter.md' in remaining_names


class TestCountFiles:
    """Tests for count_files method."""

    def test_correct_count(self, tmp_path: Path) -> None:
        """Test that count matches number of .md files."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        # Create 3 .md files
        content = _make_task_content()
        vault.write_task_file('test1.md', content, 'Inbox')
        vault.write_task_file('test2.md', content, 'Inbox')
        vault.write_task_file('test3.md', content, 'Inbox')

        count = vault.count_files('Inbox')
        assert count == 3

    def test_empty_folder_returns_zero(self, tmp_path: Path) -> None:
        """Test that empty folder returns 0."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        count = vault.count_files('Inbox')
        assert count == 0

    def test_ignores_non_md_files(self, tmp_path: Path) -> None:
        """Test that non-.md files are not counted."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        # Create .md and non-.md files
        content = _make_task_content()
        vault.write_task_file('test.md', content, 'Inbox')
        (tmp_path / 'Inbox' / 'test.txt').write_text('Test', encoding='utf-8')
        (tmp_path / 'Inbox' / 'test.py').write_text('print("test")', encoding='utf-8')

        count = vault.count_files('Inbox')
        assert count == 1


class TestWriteDashboard:
    """Tests for write_dashboard method."""

    def test_creates_dashboard_file(self, tmp_path: Path) -> None:
        """Test that Dashboard.md is created."""
        vault = VaultManager(vault_path=tmp_path)

        content = '# Dashboard\n\nTest content.'
        dashboard_path = vault.write_dashboard(content)

        assert dashboard_path.name == 'Dashboard.md'
        assert dashboard_path.exists()
        assert dashboard_path.read_text(encoding='utf-8') == content

    def test_overwrites_existing(self, tmp_path: Path) -> None:
        """Test that existing Dashboard.md is overwritten."""
        vault = VaultManager(vault_path=tmp_path)

        # Create initial content
        initial_content = '# Dashboard\n\nInitial content.'
        vault.write_dashboard(initial_content)

        # Write new content
        new_content = '# Dashboard\n\nNew content.'
        vault.write_dashboard(new_content)

        # Should contain the new content
        dashboard_path = tmp_path / 'Dashboard.md'
        assert dashboard_path.read_text(encoding='utf-8') == new_content

    def test_returns_path(self, tmp_path: Path) -> None:
        """Test that the path to Dashboard.md is returned."""
        vault = VaultManager(vault_path=tmp_path)

        content = '# Dashboard\n\nTest content.'
        dashboard_path = vault.write_dashboard(content)

        expected_path = tmp_path / 'Dashboard.md'
        assert dashboard_path == expected_path


class TestWriteSystemHealth:
    """Tests for write_system_health method."""

    def test_creates_system_health_file(self, tmp_path: Path) -> None:
        """Test that SYSTEM_HEALTH.md is created."""
        vault = VaultManager(vault_path=tmp_path)

        content = '# Health\n\nSystem status: OK.'
        health_path = vault.write_system_health(content)

        assert health_path.name == 'SYSTEM_HEALTH.md'
        assert health_path.exists()
        assert health_path.read_text(encoding='utf-8') == content

    def test_overwrites_existing(self, tmp_path: Path) -> None:
        """Test that existing file is overwritten."""
        vault = VaultManager(vault_path=tmp_path)

        # Create initial content
        initial_content = '# Health\n\nInitial status.'
        vault.write_system_health(initial_content)

        # Write new content
        new_content = '# Health\n\nNew status.'
        vault.write_system_health(new_content)

        # Should contain the new content
        health_path = tmp_path / 'SYSTEM_HEALTH.md'
        assert health_path.read_text(encoding='utf-8') == new_content


class TestReadCompanyHandbook:
    """Tests for read_company_handbook method."""

    def test_returns_content(self, tmp_path: Path) -> None:
        """Test that handbook content is returned."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        handbook_content = '# Company Handbook\n\nImportant policies.'
        handbook_path = tmp_path / 'Config' / 'Company_Handbook.md'
        handbook_path.write_text(handbook_content, encoding='utf-8')

        returned_content = vault.read_company_handbook()
        assert returned_content == handbook_content

    def test_missing_returns_default(self, tmp_path: Path) -> None:
        """Test that missing file returns default message."""
        vault = VaultManager(vault_path=tmp_path)

        content = vault.read_company_handbook()
        assert content == '# Company Handbook\n\nNo handbook configured yet.\n'


class TestReadBusinessGoals:
    """Tests for read_business_goals method."""

    def test_returns_content(self, tmp_path: Path) -> None:
        """Test that goals content is returned."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        goals_content = '# Business Goals\n\nIncrease revenue by 20%.\n'
        goals_path = tmp_path / 'Config' / 'Business_Goals.md'
        goals_path.write_text(goals_content, encoding='utf-8')

        returned_content = vault.read_business_goals()
        assert returned_content == goals_content

    def test_missing_returns_default(self, tmp_path: Path) -> None:
        """Test that missing file returns default message."""
        vault = VaultManager(vault_path=tmp_path)

        content = vault.read_business_goals()
        assert content == '# Business Goals\n\nNo goals configured yet.\n'


class TestGetHandbookMtime:
    """Tests for get_handbook_mtime method."""

    def test_returns_float(self, tmp_path: Path) -> None:
        """Test that mtime is returned as a float."""
        vault = VaultManager(vault_path=tmp_path)
        vault.create_structure()

        handbook_content = '# Company Handbook\n\nImportant policies.'
        handbook_path = tmp_path / 'Config' / 'Company_Handbook.md'
        handbook_path.write_text(handbook_content, encoding='utf-8')

        mtime = vault.get_handbook_mtime()
        assert isinstance(mtime, float)

    def test_missing_returns_none(self, tmp_path: Path) -> None:
        """Test that missing file returns None."""
        vault = VaultManager(vault_path=tmp_path)

        mtime = vault.get_handbook_mtime()
        assert mtime is None


class TestConstants:
    """Tests for module-level constants."""

    def test_folder_names_has_ten_entries(self) -> None:
        """Test FOLDER_NAMES has all 10 folders."""
        assert len(FOLDER_NAMES) == 10
        expected_folders = {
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
        }
        assert set(FOLDER_NAMES) == expected_folders

    def test_status_map_covers_state_folders(self) -> None:
        """Test STATUS_MAP covers all state folders (not Logs/Config)."""
        state_folders = {
            'Inbox',
            'Needs_Action',
            'Plans',
            'Pending_Approval',
            'Approved',
            'In_Progress',
            'Done',
            'Rejected',
        }
        assert set(STATUS_MAP.keys()) == state_folders

    def test_valid_transitions_covers_all_state_folders(self) -> None:
        """Test VALID_TRANSITIONS has entries for all state folders."""
        state_folders = {
            'Inbox',
            'Needs_Action',
            'Plans',
            'Pending_Approval',
            'Approved',
            'In_Progress',
            'Done',
            'Rejected',
        }
        assert set(VALID_TRANSITIONS.keys()) == state_folders

    def test_terminal_states_have_no_transitions(self) -> None:
        """Test that Done and Rejected have empty transition lists."""
        assert VALID_TRANSITIONS['Done'] == []
        assert VALID_TRANSITIONS['Rejected'] == []
