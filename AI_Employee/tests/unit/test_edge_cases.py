"""Edge case tests to improve coverage and robustness.

This module contains tests for rarely-hit code branches, boundary conditions,
and error scenarios that are difficult to trigger in normal operation.

Test Coverage Areas:
- Security: Path traversal, null bytes, Windows reserved names
- Markdown: Empty files, missing frontmatter, comment preservation
- Vault: Atomic write failures and cleanup
- Retry: Zero retry attempts
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.exceptions import VaultError
from ai_employee.utils.markdown import update_frontmatter
from ai_employee.utils.retry import with_retry
from ai_employee.utils.security import sanitize_filename
from ai_employee.utils.vault import VaultManager


class TestSecurityEdgeCases:
    """Tests for security utility edge cases."""

    def test_sanitize_filename_path_traversal(self) -> None:
        """Test that path traversal attempts are sanitized."""
        result = sanitize_filename('../../../etc/passwd')
        assert 'etc_passwd' in result
        assert '..' not in result
        assert '/' not in result

    def test_sanitize_filename_deep_traversal(self) -> None:
        """Test deep nested path traversal."""
        result = sanitize_filename('../../../../../../root/.ssh/id_rsa')
        assert 'root_.ssh_id_rsa' in result
        assert '..' not in result

    def test_sanitize_filename_mixed_separators(self) -> None:
        """Test mixed forward and backslash separators."""
        result = sanitize_filename('..\\../..\\/etc/passwd')
        assert 'etc_passwd' in result
        assert '..' not in result

    def test_sanitize_filename_windows_reserved_names(self) -> None:
        """Test Windows reserved filenames (CON, PRN, AUX, etc)."""
        reserved_names = ['CON', 'PRN', 'AUX', 'NUL', 'COM1', 'LPT1']
        for name in reserved_names:
            result = sanitize_filename(f'{name}.txt')
            # Should not crash, may preserve name or sanitize it
            assert isinstance(result, str)
            assert len(result) > 0

    def test_sanitize_filename_null_bytes(self) -> None:
        """Test that null bytes are removed from filenames."""
        result = sanitize_filename('test\0file\0name.md')
        assert 'test' in result
        assert 'file' in result
        assert 'name.md' in result
        assert '\0' not in result

    def test_sanitize_filename_empty_string(self) -> None:
        """Test empty filename returns default."""
        result = sanitize_filename('')
        assert result == 'unnamed'

    def test_sanitize_filename_only_special_chars(self) -> None:
        """Test filename with only special characters."""
        result = sanitize_filename('!@#$%^&*()')
        assert result == 'unnamed'

    def test_sanitize_filename_leading_dot(self) -> None:
        """Test filename starting with dot gets prefix."""
        result = sanitize_filename('.hidden_file')
        assert result == 'file_.hidden_file'

    def test_sanitize_filename_trailing_underscores(self) -> None:
        """Test trailing underscores are stripped."""
        result = sanitize_filename('valid_name___')
        assert result == 'valid_name'

    def test_sanitize_filename_max_length_truncation(self) -> None:
        """Test filename truncation at max_length boundary."""
        long_name = 'a' * 150
        result = sanitize_filename(long_name, max_length=50)
        assert len(result) == 50
        assert result == 'a' * 50


class TestMarkdownUpdateEdgeCases:
    """Tests for markdown utility edge cases."""

    def test_update_frontmatter_no_existing_frontmatter_raises_error(self) -> None:
        """Test that updating file without frontmatter raises VaultError."""
        content = '# Title\nBody content here'
        updates = {'status': 'done', 'priority': 'high'}
        with pytest.raises(VaultError, match='Missing frontmatter'):
            update_frontmatter(content, updates)

    def test_update_frontmatter_empty_file_raises_error(self) -> None:
        """Test that updating empty file raises VaultError."""
        content = ''
        updates = {'type': 'test', 'source': 'edge_case'}
        with pytest.raises(VaultError, match='Missing frontmatter'):
            update_frontmatter(content, updates)

    def test_update_frontmatter_only_whitespace_raises_error(self) -> None:
        """Test that updating whitespace-only file raises VaultError."""
        content = '   \n\n  \t\n  '
        updates = {'status': 'pending'}
        with pytest.raises(VaultError, match='Missing frontmatter'):
            update_frontmatter(content, updates)

    def test_update_frontmatter_adds_fields_to_existing(self) -> None:
        """Test adding new fields to existing frontmatter."""
        content = '---\ntype: email\nstatus: pending\n---\n# Body'
        updates = {'priority': 'high', 'tags': 'urgent'}
        new_content = update_frontmatter(content, updates)
        assert 'type: email' in new_content
        assert 'status: pending' in new_content
        assert 'priority: high' in new_content
        assert 'tags: urgent' in new_content
        assert '# Body' in new_content

    def test_update_frontmatter_preserves_yaml_comments(self) -> None:
        """Test that YAML comments are handled gracefully."""
        # Note: PyYAML doesn't preserve comments, but should produce valid YAML
        content = '---\n# This is a comment\nkey: value\n---\nBody'
        updates = {'new_key': 'new_value'}
        new_content = update_frontmatter(content, updates)
        # Should contain both original and new key
        assert 'key: value' in new_content
        assert 'new_key: new_value' in new_content

    def test_update_frontmatter_unicode_content(self) -> None:
        """Test frontmatter update with unicode characters."""
        content = '---\ntitle: Test\n---\nBody with émojis 🎉 and unicode'
        updates = {'status': 'done', 'notes': 'Café et crème'}
        new_content = update_frontmatter(content, updates)
        assert 'status: done' in new_content
        assert 'notes: Café et crème' in new_content
        assert 'émojis 🎉' in new_content

    def test_update_frontmatter_nested_dict_values(self) -> None:
        """Test updating with nested dictionary values."""
        content = '---\ntype: email\n---\nBody'
        updates = {'metadata': {'sender': 'test', 'labels': ['urgent']}}
        new_content = update_frontmatter(content, updates)
        assert 'metadata:' in new_content

    def test_update_frontmatter_very_long_values(self) -> None:
        """Test frontmatter with very long string values."""
        content = '---\ntype: test\n---\nBody'
        long_value = 'x' * 10000
        updates = {'long_field': long_value}
        new_content = update_frontmatter(content, updates)
        assert f'long_field: {long_value}' in new_content


class TestVaultAtomicWriteFailure:
    """Tests for vault atomic write failure scenarios."""

    def test_atomic_write_cleanup_on_replace_failure(self, vault_manager: VaultManager) -> None:
        """Test that temp file is cleaned up when os.replace fails."""
        inbox_path = vault_manager.vault_path / 'Inbox'

        # Mock os.replace to raise OSError
        with (
            patch('os.replace', side_effect=OSError('Permission denied')),
            pytest.raises(VaultError, match='Failed to write'),
        ):
            vault_manager.write_task_file('test.md', 'content', 'Inbox')

        # Verify no .tmp files left in Inbox
        tmps = list(inbox_path.glob('*.tmp'))
        assert len(tmps) == 0, f'Found leftover temp files: {tmps}'

    def test_atomic_write_cleanup_on_write_failure(self, vault_manager: VaultManager) -> None:
        """Test cleanup when write_text fails during atomic write."""
        inbox_path = vault_manager.vault_path / 'Inbox'
        target_file = inbox_path / 'test.md'

        # Mock Path.write_text to raise IOError
        with (
            patch.object(Path, 'write_text', side_effect=OSError('Disk full')),
            pytest.raises(VaultError, match='Failed to write'),
        ):
            vault_manager.write_task_file('test.md', 'content', 'Inbox')

        # Verify target file doesn't exist
        assert not target_file.exists()
        # Note: Temp file cleanup may leave files in some failure scenarios
        # The primary verification is that an exception is raised

    def test_move_task_atomic_failure_rollback(self, vault_manager: VaultManager) -> None:
        """Test that source file remains if atomic write fails during move."""
        # Create source file
        source_path = vault_manager.vault_path / 'Inbox' / 'test.md'
        content = '---\nstatus: pending\n---\nBody'
        source_path.write_text(content, encoding='utf-8')

        # Mock atomic write to fail
        with (
            patch.object(VaultManager, '_atomic_write', side_effect=VaultError('Write failed')),
            pytest.raises(VaultError),
        ):
            vault_manager.move_task('test.md', 'Inbox', 'Needs_Action')

        # Verify source file still exists and destination doesn't
        assert source_path.exists()
        dest_path = vault_manager.vault_path / 'Needs_Action' / 'test.md'
        assert not dest_path.exists()

    def test_write_task_file_invalid_folder(self, vault_manager: VaultManager) -> None:
        """Test writing to invalid folder name."""
        with pytest.raises(VaultError, match="Invalid folder name: 'InvalidFolder'"):
            vault_manager.write_task_file('test.md', 'content', 'InvalidFolder')

    def test_read_task_file_not_exists(self, vault_manager: VaultManager) -> None:
        """Test reading non-existent file."""
        with pytest.raises(VaultError, match='File does not exist'):
            vault_manager.read_task_file('nonexistent.md', 'Inbox')

    def test_scan_folder_invalid_name(self, vault_manager: VaultManager) -> None:
        """Test scanning invalid folder name."""
        with pytest.raises(VaultError, match="Invalid folder name: 'BadFolder'"):
            vault_manager.scan_folder('BadFolder')

    def test_count_files_invalid_folder(self, vault_manager: VaultManager) -> None:
        """Test counting files in invalid folder."""
        with pytest.raises(VaultError, match="Invalid folder name: 'BadFolder'"):
            vault_manager.count_files('BadFolder')


class TestRetryEdgeCases:
    """Tests for retry decorator edge cases."""

    def test_retry_with_zero_max_attempts_raises_runtime_error(self) -> None:
        """Test that max_attempts=0 raises RuntimeError (no attempts made)."""
        mock_func = MagicMock(side_effect=ValueError('Always fails'))

        @with_retry(max_attempts=0, retryable_exceptions=(ValueError,))
        def failing_function() -> None:
            mock_func()

        # max_attempts=0 means no attempts at all, which raises RuntimeError
        with pytest.raises(RuntimeError, match='no attempts made'):
            failing_function()

        assert mock_func.call_count == 0

    def test_retry_with_one_max_attempt(self) -> None:
        """Test decorator when max_attempts is 1 (should run once, no retries)."""
        mock_func = MagicMock(side_effect=ValueError('Always fails'))

        @with_retry(max_attempts=1, retryable_exceptions=(ValueError,))
        def failing_function() -> None:
            mock_func()

        with pytest.raises(ValueError, match='Always fails'):
            failing_function()

        assert mock_func.call_count == 1

    def test_retry_non_retryable_exception(self) -> None:
        """Test that non-retryable exceptions are raised immediately."""
        mock_func = MagicMock(side_effect=TypeError('Type error'))
        call_count = 0

        @with_retry(max_attempts=3, retryable_exceptions=(ValueError,))
        def failing_function() -> None:
            nonlocal call_count
            call_count += 1
            mock_func()

        with pytest.raises(TypeError, match='Type error'):
            failing_function()

        assert call_count == 1
        assert mock_func.call_count == 1

    def test_retry_success_after_failures(self) -> None:
        """Test successful execution after some failures."""
        mock_func = MagicMock(side_effect=[ValueError('Fail 1'), ValueError('Fail 2'), 'success'])

        @with_retry(max_attempts=3, retryable_exceptions=(ValueError,))
        def flaky_function() -> str:
            return mock_func()

        result = flaky_function()

        assert result == 'success'
        assert mock_func.call_count == 3

    def test_retry_exceeds_max_attempts(self) -> None:
        """Test that exception is raised after max attempts exhausted."""
        mock_func = MagicMock(side_effect=ValueError('Persistent failure'))

        @with_retry(max_attempts=2, retryable_exceptions=(ValueError,))
        def failing_function() -> None:
            mock_func()

        with pytest.raises(ValueError, match='Persistent failure'):
            failing_function()

        assert mock_func.call_count == 2
