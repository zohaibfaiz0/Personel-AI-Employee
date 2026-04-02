"""Tests for security utilities module."""

import os
from pathlib import Path

import pytest

from ai_employee.exceptions import ConfigurationError, DryRunError
from ai_employee.utils.security import (
    is_dry_run,
    load_env_var,
    mask_email,
    mask_sensitive_data,
    require_live_mode,
    sanitize_filename,
    validate_vault_path,
)


class TestLoadEnvVar:
    """Tests for load_env_var function."""

    def test_load_env_var_present(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test loading an existing environment variable."""
        monkeypatch.setenv('TEST_VAR', 'test_value')
        result = load_env_var('TEST_VAR')
        assert result == 'test_value'

    def test_load_env_var_present_with_whitespace(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that whitespace is stripped from values."""
        monkeypatch.setenv('TEST_VAR', '  test_value  ')
        result = load_env_var('TEST_VAR')
        assert result == 'test_value'

    def test_load_env_var_missing_required_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that missing required variable raises ConfigurationError."""
        monkeypatch.delenv('TEST_VAR', raising=False)
        with pytest.raises(
            ConfigurationError, match=r'Required environment variable TEST_VAR is not set'
        ):
            load_env_var('TEST_VAR')

    def test_load_env_var_empty_required_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that empty string is treated as missing for required vars."""
        monkeypatch.setenv('TEST_VAR', '')
        with pytest.raises(
            ConfigurationError, match=r'Environment variable TEST_VAR is set but empty'
        ):
            load_env_var('TEST_VAR')

    def test_load_env_var_missing_optional_returns_default(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Test that missing optional variable returns default."""
        monkeypatch.delenv('TEST_VAR', raising=False)
        result = load_env_var('TEST_VAR', required=False, default='default_value')
        assert result == 'default_value'

    def test_load_env_var_present_ignores_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that present variable ignores default value."""
        monkeypatch.setenv('TEST_VAR', 'actual_value')
        result = load_env_var('TEST_VAR', required=False, default='default_value')
        assert result == 'actual_value'


class TestIsDryRun:
    """Tests for is_dry_run function."""

    def test_is_dry_run_default_true_when_unset(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that DRY_RUN defaults to True when not set."""
        monkeypatch.delenv('DRY_RUN', raising=False)
        assert is_dry_run() is True

    def test_is_dry_run_true_when_set_true(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test DRY_RUN=true returns True."""
        monkeypatch.setenv('DRY_RUN', 'true')
        assert is_dry_run() is True

    def test_is_dry_run_true_when_set_one(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test DRY_RUN=1 returns True."""
        monkeypatch.setenv('DRY_RUN', '1')
        assert is_dry_run() is True

    def test_is_dry_run_true_when_set_yes(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test DRY_RUN=yes returns True."""
        monkeypatch.setenv('DRY_RUN', 'yes')
        assert is_dry_run() is True

    def test_is_dry_run_false_when_set_false(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test DRY_RUN=false returns False."""
        monkeypatch.setenv('DRY_RUN', 'false')
        assert is_dry_run() is False

    def test_is_dry_run_false_when_set_zero(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test DRY_RUN=0 returns False."""
        monkeypatch.setenv('DRY_RUN', '0')
        assert is_dry_run() is False

    def test_is_dry_run_false_when_set_no(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test DRY_RUN=no returns False."""
        monkeypatch.setenv('DRY_RUN', 'no')
        assert is_dry_run() is False

    def test_is_dry_run_case_insensitive(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that DRY_RUN comparison is case insensitive."""
        monkeypatch.setenv('DRY_RUN', 'True')
        assert is_dry_run() is True

        monkeypatch.setenv('DRY_RUN', 'FALSE')
        assert is_dry_run() is False

    def test_is_dry_run_invalid_value_defaults_true(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that invalid values default to True (fail-safe)."""
        monkeypatch.setenv('DRY_RUN', 'invalid')
        assert is_dry_run() is True


class TestRequireLiveMode:
    """Tests for require_live_mode function."""

    def test_require_live_mode_raises_in_dry_run(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that DryRunError is raised when DRY_RUN=true."""
        monkeypatch.setenv('DRY_RUN', 'true')
        with pytest.raises(DryRunError, match=r'Blocked by DRY_RUN mode: test action'):
            require_live_mode('test action')

    def test_require_live_mode_passes_in_live_mode(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that no error is raised when DRY_RUN=false."""
        monkeypatch.setenv('DRY_RUN', 'false')
        # Should not raise any exception
        require_live_mode('test action')

    def test_require_live_mode_includes_action_in_message(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Test that the action description is included in error message."""
        monkeypatch.setenv('DRY_RUN', 'true')
        with pytest.raises(
            DryRunError, match=r'Blocked by DRY_RUN mode: send email to user@example\.com'
        ):
            require_live_mode('send email to user@example.com')


class TestSanitizeFilename:
    """Tests for sanitize_filename function."""

    def test_sanitize_filename_removes_special_chars(self) -> None:
        """Test removal of special characters."""
        result = sanitize_filename('file<with>special?chars*.txt')
        assert result == 'filewithspecialchars.txt'

    def test_sanitize_filename_replaces_spaces(self) -> None:
        """Test that spaces are replaced with underscores."""
        result = sanitize_filename('My Report.pdf')
        assert result == 'My_Report.pdf'

    def test_sanitize_filename_replaces_slashes(self) -> None:
        """Test that path separators are replaced."""
        result = sanitize_filename('folder/subfolder/file.txt')
        assert result == 'folder_subfolder_file.txt'

    def test_sanitize_filename_prevents_path_traversal(self) -> None:
        """Test that .. sequences are neutralized."""
        result = sanitize_filename('../../etc/passwd')
        assert result == '______etc_passwd'

    def test_sanitize_filename_truncates_long_names(self) -> None:
        """Test truncation to max_length."""
        long_name = 'a' * 150 + '.txt'
        result = sanitize_filename(long_name)
        assert len(result) <= 100  # Default max_length

    def test_sanitize_filename_custom_max_length(self) -> None:
        """Test custom max_length parameter."""
        long_name = 'a' * 50 + '.txt'
        result = sanitize_filename(long_name, max_length=20)
        assert len(result) <= 20

    def test_sanitize_filename_empty_string_returns_unnamed(self) -> None:
        """Test that empty input returns 'unnamed'."""
        result = sanitize_filename('')
        assert result == 'unnamed'

    def test_sanitize_filename_only_special_chars_returns_unnamed(self) -> None:
        """Test that all-special-char input returns 'unnamed'."""
        result = sanitize_filename('<>{}[]')
        assert result == 'unnamed'

    def test_sanitize_filename_dot_prefix_handled(self) -> None:
        """Test that leading dots are handled."""
        result = sanitize_filename('.hidden_file')
        assert result == 'file_.hidden_file'

    def test_sanitize_filename_preserves_extension(self) -> None:
        """Test that file extensions are preserved."""
        result = sanitize_filename('document.pdf')
        assert result == 'document.pdf'


class TestMaskEmail:
    """Tests for mask_email function."""

    def test_mask_email_standard_address(self) -> None:
        """Test masking a standard email address."""
        result = mask_email('client@example.com')
        assert result == 'c***@example.com'

    def test_mask_email_short_username_two_chars(self) -> None:
        """Test masking with 2-character username."""
        result = mask_email('ab@example.com')
        assert result == 'a***@example.com'

    def test_mask_email_short_username_one_char(self) -> None:
        """Test masking with 1-character username."""
        result = mask_email('a@example.com')
        assert result == '***@example.com'

    def test_mask_email_no_at_sign(self) -> None:
        """Test handling of invalid email without @."""
        result = mask_email('invalid-email')
        assert result == '***'

    def test_mask_email_long_username(self) -> None:
        """Test masking with long username."""
        result = mask_email('verylongusername@example.com')
        assert result == 'v***@example.com'

    def test_mask_email_subdomain(self) -> None:
        """Test masking email with subdomain."""
        result = mask_email('user@mail.example.com')
        assert result == 'u***@mail.example.com'


class TestMaskSensitiveData:
    """Tests for mask_sensitive_data function."""

    def test_mask_sensitive_data_single_email(self) -> None:
        """Test masking a single email in text."""
        text = 'Please contact user@example.com for more information.'
        result = mask_sensitive_data(text)
        assert result == 'Please contact u***@example.com for more information.'

    def test_mask_sensitive_data_multiple_emails(self) -> None:
        """Test masking multiple emails in text."""
        text = 'Contact admin@site.com or user@example.org for help.'
        result = mask_sensitive_data(text)
        assert result == 'Contact a***@site.com or u***@example.org for help.'

    def test_mask_sensitive_data_no_sensitive_data(self) -> None:
        """Test text without sensitive data is unchanged."""
        text = 'This text contains no emails.'
        result = mask_sensitive_data(text)
        assert result == 'This text contains no emails.'

    def test_mask_sensitive_data_preserves_surrounding_text(self) -> None:
        """Test that non-email text is preserved."""
        text = 'Email: user@domain.co.uk was found in the document.'
        result = mask_sensitive_data(text)
        assert result == 'Email: u***@domain.co.uk was found in the document.'

    def test_mask_sensitive_data_empty_string(self) -> None:
        """Test that empty string returns empty string."""
        result = mask_sensitive_data('')
        assert result == ''


class TestValidateVaultPath:
    """Tests for validate_vault_path function."""

    def test_validate_vault_path_valid_directory(self, tmp_path: Path) -> None:
        """Test validation of a valid directory path."""
        result = validate_vault_path(tmp_path)
        assert result == tmp_path.resolve()

    def test_validate_vault_path_returns_absolute(self, tmp_path: Path) -> None:
        """Test that returned path is absolute."""
        result = validate_vault_path(tmp_path)
        assert result.is_absolute()

    def test_validate_vault_path_nonexistent_raises(self) -> None:
        """Test that nonexistent path raises ConfigurationError."""
        nonexistent_path = Path('/nonexistent/path/that/should/not/exist')
        with pytest.raises(ConfigurationError, match=r'Vault path does not exist'):
            validate_vault_path(nonexistent_path)

    def test_validate_vault_path_file_not_dir_raises(self, tmp_path: Path) -> None:
        """Test that file path (not directory) raises ConfigurationError."""
        file_path = tmp_path / 'not_a_directory.txt'
        file_path.write_text('test')
        with pytest.raises(ConfigurationError, match=r'Vault path is not a directory'):
            validate_vault_path(file_path)

    def test_validate_vault_path_resolves_relative(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Test that relative paths are resolved to absolute."""
        # Change working directory to tmp_path for this test
        original_cwd = os.getcwd()
        monkeypatch.chdir(str(tmp_path))
        try:
            # Create a subdirectory
            sub_dir = tmp_path / 'subdir'
            sub_dir.mkdir()

            # Use relative path
            relative_path = Path('subdir')
            result = validate_vault_path(relative_path)

            # Result should be absolute and match the actual path
            expected = (tmp_path / 'subdir').resolve()
            assert result == expected
        finally:
            monkeypatch.chdir(original_cwd)
