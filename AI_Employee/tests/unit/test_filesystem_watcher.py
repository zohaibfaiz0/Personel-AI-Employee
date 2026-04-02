"""Tests for FilesystemWatcher module."""

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.utils.logging_config import LogWriter
from ai_employee.utils.markdown import parse_frontmatter
from ai_employee.utils.vault import VaultManager
from ai_employee.watchers.filesystem_watcher import FilesystemWatcher


@pytest.fixture
def drop_folder(tmp_path: Path) -> Path:
    """Create a temporary drop folder for testing.

    Args:
        tmp_path: Pytest temporary directory.

    Returns:
        Path to the created drop folder.
    """
    folder = tmp_path / 'drop_folder'
    folder.mkdir()
    return folder


@pytest.fixture
def fs_watcher(
    vault_manager: VaultManager,
    log_writer: LogWriter,
    drop_folder: Path,
) -> FilesystemWatcher:
    """Create a FilesystemWatcher for testing.

    Args:
        vault_manager: VaultManager instance.
        log_writer: LogWriter instance.
        drop_folder: Path to the drop folder.

    Returns:
        Configured FilesystemWatcher instance.
    """
    return FilesystemWatcher(
        vault_manager=vault_manager,
        log_writer=log_writer,
        drop_folder=drop_folder,
        check_interval=1,
    )


class TestFilesystemWatcherInit:
    """Tests for FilesystemWatcher initialization."""

    def test_component_name(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        drop_folder: Path,
    ) -> None:
        """Test that component name is 'filesystem_watcher'."""
        watcher = FilesystemWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            drop_folder=drop_folder,
        )
        assert watcher._component_name == 'filesystem_watcher'

    def test_drop_folder_stored(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that drop folder path is stored and resolved."""
        assert fs_watcher._drop_folder == drop_folder.resolve()

    def test_creates_drop_folder_if_missing(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
        tmp_path: Path,
    ) -> None:
        """Test that drop folder is created if it doesn't exist."""
        nonexistent = tmp_path / 'nonexistent' / 'drop'
        assert not nonexistent.exists()

        watcher = FilesystemWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
            drop_folder=nonexistent,
        )

        assert nonexistent.exists()
        assert watcher._drop_folder == nonexistent.resolve()

    def test_default_drop_folder(
        self,
        vault_manager: VaultManager,
        log_writer: LogWriter,
    ) -> None:
        """Test default drop folder when none provided."""
        watcher = FilesystemWatcher(
            vault_manager=vault_manager,
            log_writer=log_writer,
        )

        expected = Path.home() / 'AI_Employee_Drop'
        assert watcher._drop_folder == expected.resolve()

    def test_initial_state_not_running(
        self,
        fs_watcher: FilesystemWatcher,
    ) -> None:
        """Test that watcher starts in not-running state."""
        assert not fs_watcher.is_running


class TestShouldIgnore:
    """Tests for _should_ignore method."""

    def test_hidden_files_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that files starting with '.' are ignored."""
        assert fs_watcher._should_ignore(Path('.hidden')) is True
        assert fs_watcher._should_ignore(Path('.config')) is True

    def test_tmp_files_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that .tmp files are ignored."""
        assert fs_watcher._should_ignore(Path('file.tmp')) is True

    def test_swp_files_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that .swp files are ignored."""
        assert fs_watcher._should_ignore(Path('vim.swp')) is True

    def test_part_files_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that .part download files are ignored."""
        assert fs_watcher._should_ignore(Path('download.part')) is True

    def test_crdownload_files_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that .crdownload files are ignored."""
        assert fs_watcher._should_ignore(Path('file.crdownload')) is True

    def test_download_files_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that .download files are ignored."""
        assert fs_watcher._should_ignore(Path('file.download')) is True

    def test_bak_files_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that .bak files are ignored."""
        assert fs_watcher._should_ignore(Path('backup.bak')) is True

    def test_ds_store_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that .DS_Store is ignored."""
        assert fs_watcher._should_ignore(Path('.DS_Store')) is True

    def test_thumbs_db_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that Thumbs.db is ignored."""
        assert fs_watcher._should_ignore(Path('Thumbs.db')) is True

    def test_desktop_ini_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that desktop.ini is ignored."""
        assert fs_watcher._should_ignore(Path('desktop.ini')) is True

    def test_tilde_prefix_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that files starting with '~' are ignored."""
        assert fs_watcher._should_ignore(Path('~$temp.doc')) is True
        assert fs_watcher._should_ignore(Path('~temp.txt')) is True

    def test_normal_pdf_not_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that a normal PDF file is NOT ignored."""
        assert fs_watcher._should_ignore(Path('report.pdf')) is False

    def test_normal_docx_not_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that a normal DOCX file is NOT ignored."""
        assert fs_watcher._should_ignore(Path('document.docx')) is False

    def test_normal_txt_not_ignored(self, fs_watcher: FilesystemWatcher) -> None:
        """Test that a normal TXT file is NOT ignored."""
        assert fs_watcher._should_ignore(Path('notes.txt')) is False


class TestCreateActionFile:
    """Tests for create_action_file method."""

    def test_writes_to_inbox(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that task file is created in Inbox folder."""
        test_file = drop_folder / 'test.pdf'
        test_file.write_bytes(b'fake pdf content')

        result = fs_watcher.create_action_file(test_file)

        assert result.exists()
        assert result.parent.name == 'Inbox'

    def test_correct_frontmatter_fields(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that frontmatter has all required fields."""
        test_file = drop_folder / 'test.pdf'
        test_file.write_bytes(b'fake pdf content')

        result = fs_watcher.create_action_file(test_file)
        metadata, _ = parse_frontmatter(result.read_text(encoding='utf-8'))

        assert metadata['type'] == 'file'
        assert 'created' in metadata
        assert 'status' in metadata
        assert 'priority' in metadata
        assert 'source' in metadata
        assert 'original_name' in metadata
        assert 'file_size_bytes' in metadata
        assert 'file_extension' in metadata

    def test_frontmatter_type_is_file(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that frontmatter type is 'file'."""
        test_file = drop_folder / 'test.pdf'
        test_file.write_bytes(b'fake pdf content')

        result = fs_watcher.create_action_file(test_file)
        metadata, _ = parse_frontmatter(result.read_text(encoding='utf-8'))

        assert metadata['type'] == 'file'

    def test_frontmatter_status_is_pending(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that frontmatter status is 'pending'."""
        test_file = drop_folder / 'test.pdf'
        test_file.write_bytes(b'fake pdf content')

        result = fs_watcher.create_action_file(test_file)
        metadata, _ = parse_frontmatter(result.read_text(encoding='utf-8'))

        assert metadata['status'] == 'pending'

    def test_frontmatter_includes_original_name(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that original filename is in frontmatter."""
        test_file = drop_folder / 'quarterly_report.pdf'
        test_file.write_bytes(b'fake pdf content')

        result = fs_watcher.create_action_file(test_file)
        metadata, _ = parse_frontmatter(result.read_text(encoding='utf-8'))

        assert metadata['original_name'] == 'quarterly_report.pdf'

    def test_frontmatter_includes_file_size(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that file size in bytes is in frontmatter."""
        test_file = drop_folder / 'test.pdf'
        test_file.write_bytes(b'fake pdf content')

        result = fs_watcher.create_action_file(test_file)
        metadata, _ = parse_frontmatter(result.read_text(encoding='utf-8'))

        assert metadata['file_size_bytes'] == 16

    def test_frontmatter_includes_extension(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that file extension is in frontmatter."""
        test_file = drop_folder / 'test.docx'
        test_file.write_bytes(b'fake docx content')

        result = fs_watcher.create_action_file(test_file)
        metadata, _ = parse_frontmatter(result.read_text(encoding='utf-8'))

        assert metadata['file_extension'] == '.docx'

    def test_sanitized_filename(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that output filename is sanitized."""
        test_file = drop_folder / 'report (2024).pdf'
        test_file.write_bytes(b'fake pdf content')

        result = fs_watcher.create_action_file(test_file)

        assert 'FILE_' in result.name
        assert result.name.endswith('.md')
        # Parentheses should be replaced with underscores
        assert 'report_2024_' in result.name

    def test_body_includes_file_metadata(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that body includes file name, size, type."""
        test_file = drop_folder / 'test.pdf'
        test_file.write_bytes(b'fake pdf content')

        result = fs_watcher.create_action_file(test_file)
        _, body = parse_frontmatter(result.read_text(encoding='utf-8'))

        assert 'test.pdf' in body
        assert '16 B' in body
        assert 'PDF Document' in body

    def test_body_includes_suggested_actions(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that body includes suggested actions section."""
        test_file = drop_folder / 'test.pdf'
        test_file.write_bytes(b'fake pdf content')

        result = fs_watcher.create_action_file(test_file)
        _, body = parse_frontmatter(result.read_text(encoding='utf-8'))

        assert '## Suggested Actions' in body
        assert '- [ ] Analyze file content' in body

    def test_filename_pattern(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that filename follows FILE_<name>_<date>.md pattern."""
        test_file = drop_folder / 'test.pdf'
        test_file.write_bytes(b'fake pdf content')

        result = fs_watcher.create_action_file(test_file)

        assert result.name.startswith('FILE_')
        assert result.name.endswith('.md')


class TestCopyToStaging:
    """Tests for _copy_to_staging method."""

    def test_copies_file(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that file is copied to Inbox/attachments/."""
        test_file = drop_folder / 'test.pdf'
        test_file.write_bytes(b'fake pdf content')

        staging_path = fs_watcher._copy_to_staging(test_file)

        assert staging_path.exists()
        assert staging_path.parent.name == 'attachments'
        assert staging_path.parent.parent.name == 'Inbox'

    def test_preserves_original(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that original file is NOT moved/deleted."""
        test_file = drop_folder / 'test.pdf'
        test_file.write_bytes(b'fake pdf content')

        fs_watcher._copy_to_staging(test_file)

        assert test_file.exists()

    def test_handles_name_collision(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
        sample_vault: Path,
    ) -> None:
        """Test that duplicate filenames get numbered suffixes."""
        test_file = drop_folder / 'test.pdf'
        test_file.write_bytes(b'fake pdf content')

        # First copy
        first_copy = fs_watcher._copy_to_staging(test_file)
        assert first_copy.name == 'test.pdf'

        # Second copy (same name)
        second_copy = fs_watcher._copy_to_staging(test_file)
        assert second_copy.name != 'test.pdf'
        assert second_copy.name == 'test_1.pdf'

    def test_copy_content_matches(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that copied file has identical content."""
        test_file = drop_folder / 'test.pdf'
        original_content = b'fake pdf content here'
        test_file.write_bytes(original_content)

        staging_path = fs_watcher._copy_to_staging(test_file)
        copied_content = staging_path.read_bytes()

        assert copied_content == original_content

    def test_handles_name_collision_multiple(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that multiple collisions are handled correctly."""
        test_file = drop_folder / 'test.pdf'
        test_file.write_bytes(b'fake pdf content')

        # First three copies
        fs_watcher._copy_to_staging(test_file)
        fs_watcher._copy_to_staging(test_file)
        third_copy = fs_watcher._copy_to_staging(test_file)

        assert third_copy.name == 'test_2.pdf'


class TestFormatFileSize:
    """Tests for _format_file_size method."""

    def test_bytes(self, fs_watcher: FilesystemWatcher) -> None:
        """Test formatting for byte-sized files."""
        assert fs_watcher._format_file_size(500) == '500 B'
        assert fs_watcher._format_file_size(1023) == '1023 B'

    def test_kilobytes(self, fs_watcher: FilesystemWatcher) -> None:
        """Test formatting for KB-sized files."""
        assert fs_watcher._format_file_size(1024) == '1.0 KB'
        assert fs_watcher._format_file_size(1536) == '1.5 KB'
        assert fs_watcher._format_file_size(1023 * 1024 - 1) == '1023.0 KB'

    def test_megabytes(self, fs_watcher: FilesystemWatcher) -> None:
        """Test formatting for MB-sized files."""
        assert fs_watcher._format_file_size(1024 * 1024) == '1.0 MB'
        assert fs_watcher._format_file_size(int(1.5 * 1024 * 1024)) == '1.5 MB'
        assert fs_watcher._format_file_size(1023 * 1024 * 1024 - 1) == '1023.0 MB'

    def test_gigabytes(self, fs_watcher: FilesystemWatcher) -> None:
        """Test formatting for GB-sized files."""
        assert fs_watcher._format_file_size(1024 * 1024 * 1024) == '1.0 GB'
        assert fs_watcher._format_file_size(int(2.5 * 1024 * 1024 * 1024)) == '2.5 GB'


class TestGetFileTypeDescription:
    """Tests for _get_file_type_description method."""

    def test_pdf(self, fs_watcher: FilesystemWatcher) -> None:
        """Test PDF description."""
        desc = fs_watcher._get_file_type_description('.pdf')
        assert 'PDF Document' in desc
        assert '.pdf' in desc

    def test_docx(self, fs_watcher: FilesystemWatcher) -> None:
        """Test DOCX description."""
        desc = fs_watcher._get_file_type_description('.docx')
        assert 'Word Document' in desc
        assert '.docx' in desc

    def test_unknown_extension(self, fs_watcher: FilesystemWatcher) -> None:
        """Test unknown extension falls back to 'File'."""
        desc = fs_watcher._get_file_type_description('.xyz')
        assert 'File' in desc
        assert '.xyz' in desc

    def test_includes_extension_in_output(
        self,
        fs_watcher: FilesystemWatcher,
    ) -> None:
        """Test that extension is included in description."""
        desc = fs_watcher._get_file_type_description('.jpg')
        assert '.jpg' in desc

    def test_case_insensitive(
        self,
        fs_watcher: FilesystemWatcher,
    ) -> None:
        """Test that extension matching is case-insensitive."""
        desc_lower = fs_watcher._get_file_type_description('.pdf')
        desc_upper = fs_watcher._get_file_type_description('.PDF')
        # Both should identify as PDF Document, but preserve case in extension
        assert 'PDF Document' in desc_lower
        assert 'PDF Document' in desc_upper
        assert desc_lower.endswith('(.pdf)')
        assert desc_upper.endswith('(.PDF)')


class TestDropFolderHandler:
    """Tests for _DropFolderHandler inner class."""

    def test_on_created_adds_to_pending(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that on_created adds file to pending items."""
        handler = FilesystemWatcher._DropFolderHandler(fs_watcher)

        test_file = drop_folder / 'test.pdf'
        test_file.write_bytes(b'content')

        event = MagicMock()
        event.src_path = str(test_file)
        event.is_directory = False

        with patch('ai_employee.watchers.filesystem_watcher.time.sleep'):
            handler.on_created(event)

        assert len(fs_watcher._pending_items) == 1
        assert fs_watcher._pending_items[0] == test_file

    def test_on_created_ignores_hidden(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that on_created ignores hidden files."""
        handler = FilesystemWatcher._DropFolderHandler(fs_watcher)

        hidden_file = drop_folder / '.hidden'
        hidden_file.write_bytes(b'content')

        event = MagicMock()
        event.src_path = str(hidden_file)
        event.is_directory = False

        with patch('ai_employee.watchers.filesystem_watcher.time.sleep'):
            handler.on_created(event)

        assert len(fs_watcher._pending_items) == 0

    def test_on_created_ignores_directories(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that on_created ignores directory events."""
        handler = FilesystemWatcher._DropFolderHandler(fs_watcher)

        test_dir = drop_folder / 'test_dir'
        test_dir.mkdir()

        event = MagicMock()
        event.src_path = str(test_dir)
        event.is_directory = True

        with patch('ai_employee.watchers.filesystem_watcher.time.sleep'):
            handler.on_created(event)

        assert len(fs_watcher._pending_items) == 0

    def test_on_created_ignores_temp_files(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that on_created ignores temp files."""
        handler = FilesystemWatcher._DropFolderHandler(fs_watcher)

        temp_file = drop_folder / 'file.tmp'
        temp_file.write_bytes(b'content')

        event = MagicMock()
        event.src_path = str(temp_file)
        event.is_directory = False

        with patch('ai_employee.watchers.filesystem_watcher.time.sleep'):
            handler.on_created(event)

        assert len(fs_watcher._pending_items) == 0

    def test_on_created_ignores_deleted_temp_files(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that on_created ignores files deleted during the delay."""
        handler = FilesystemWatcher._DropFolderHandler(fs_watcher)

        # Create a file that will be deleted during the delay
        temp_file = drop_folder / 'temp.txt'
        temp_file.write_bytes(b'content')

        event = MagicMock()
        event.src_path = str(temp_file)
        event.is_directory = False

        def delete_during_delay(*args: Any, **kwargs: Any) -> None:
            temp_file.unlink()

        with patch(
            'ai_employee.watchers.filesystem_watcher.time.sleep', side_effect=delete_during_delay
        ):
            handler.on_created(event)

        assert len(fs_watcher._pending_items) == 0


class TestFilesystemWatcherRunStop:
    """Tests for run/stop lifecycle."""

    def test_stop_sets_running_false(
        self,
        fs_watcher: FilesystemWatcher,
    ) -> None:
        """Test that stop sets _running to False."""
        fs_watcher._running = True
        assert fs_watcher.is_running

        fs_watcher.stop()
        assert not fs_watcher.is_running

    def test_check_for_updates_drains_pending(
        self,
        fs_watcher: FilesystemWatcher,
        drop_folder: Path,
    ) -> None:
        """Test that check_for_updates returns and clears pending items."""
        test_file = drop_folder / 'test.pdf'
        test_file.write_bytes(b'content')

        fs_watcher._pending_items.append(test_file)
        assert len(fs_watcher._pending_items) == 1

        result = fs_watcher.check_for_updates()

        assert len(result) == 1
        assert result[0] == test_file
        assert len(fs_watcher._pending_items) == 0

    def test_check_for_updates_empty_when_no_pending(
        self,
        fs_watcher: FilesystemWatcher,
    ) -> None:
        """Test that check_for_updates returns empty list when no items."""
        result = fs_watcher.check_for_updates()
        assert result == []
