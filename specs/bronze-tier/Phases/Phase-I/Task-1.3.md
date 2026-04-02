
```markdown
# Current Task: 1.3 — Security Utilities

## Objective
Build the security utility module handling credential loading from environment variables, DRY_RUN mode enforcement, input sanitization for filenames, sensitive data masking, and vault path validation.

## Files to Create/Modify

### 1. Implementation File
**Path:** `src/ai_employee/utils/security.py`
**Action:** Replace the placeholder content with full implementation

### 2. Test File
**Path:** `tests/unit/test_security.py`
**Action:** Create new file

---

## Dependencies

```python
from ai_employee.exceptions import ConfigurationError, DryRunError
```

Reference file location: `specs/bronze-tier/breakdown/refs/exceptions.py`

---

## Functions to Implement

### 1. load_env_var

```python
def load_env_var(
    name: str,
    required: bool = True,
    default: str | None = None,
) -> str:
    """Load an environment variable with validation.

    Args:
        name: Name of the environment variable.
        required: If True, raise ConfigurationError when missing.
        default: Default value if not required and missing.

    Returns:
        The environment variable value.

    Raises:
        ConfigurationError: If required variable is missing or empty.

    Example:
        >>> vault_path = load_env_var('VAULT_PATH')
        >>> log_level = load_env_var('LOG_LEVEL', required=False, default='INFO')
    """
```

**Behavior:**
- If variable exists and is non-empty → return value
- If variable exists but is empty string → treat as missing
- If variable missing and required=True → raise `ConfigurationError`
- If variable missing and required=False → return default
- Strip whitespace from value before returning

---

### 2. is_dry_run

```python
def is_dry_run() -> bool:
    """Check if system is in DRY_RUN mode.

    DRY_RUN mode prevents any real external actions from executing.
    This is a safety mechanism for development and testing.

    Returns:
        True if DRY_RUN mode is enabled (default), False otherwise.

    Note:
        - Default is True (safe mode) if DRY_RUN env var is not set
        - Only explicitly setting DRY_RUN=false disables dry run
        - Case insensitive: 'false', 'False', 'FALSE' all disable
    """
```

**Behavior:**
- If `DRY_RUN` env var is not set → return `True` (safe default)
- If `DRY_RUN` is `'true'`, `'True'`, `'TRUE'`, `'1'`, `'yes'` → return `True`
- If `DRY_RUN` is `'false'`, `'False'`, `'FALSE'`, `'0'`, `'no'` → return `False`
- Any other value → return `True` (fail-safe)

---

### 3. require_live_mode

```python
def require_live_mode(action_description: str) -> None:
    """Assert that DRY_RUN is disabled before executing a real action.

    Call this function before any external action (sending email,
    making payment, posting to social media, etc.) to ensure the
    action is only executed when DRY_RUN mode is disabled.

    Args:
        action_description: Human-readable description of the blocked action.

    Raises:
        DryRunError: If DRY_RUN mode is enabled.

    Example:
        >>> require_live_mode('Send email to client@example.com')
        # Raises DryRunError if DRY_RUN=true
    """
```

**Behavior:**
- Call `is_dry_run()`
- If True → raise `DryRunError` with descriptive message including `action_description`
- If False → return None (allow action to proceed)

---

### 4. sanitize_filename

```python
def sanitize_filename(name: str, max_length: int = 100) -> str:
    """Sanitize a string for safe use as a filename.

    Removes or replaces characters that could cause issues in
    filenames across different operating systems or could be
    used for path traversal attacks.

    Args:
        name: The original filename or string to sanitize.
        max_length: Maximum length of the result. Defaults to 100.

    Returns:
        A safe filename string.

    Example:
        >>> sanitize_filename('My Report (2024).pdf')
        'My_Report_2024.pdf'
        >>> sanitize_filename('../../../etc/passwd')
        '______etc_passwd'
    """
```

**Behavior:**
- Replace spaces with underscores
- Replace path separators (`/`, `\\`) with underscores
- Remove parent directory references (`..` → `__`)
- Remove characters not in: `a-zA-Z0-9_.-`
- Truncate to `max_length`
- If result is empty → return `'unnamed'`
- If result starts with `.` → prepend `'file_'`
- Strip leading/trailing underscores (but keep at least one char)

---

### 5. mask_email

```python
def mask_email(email: str) -> str:
    """Mask an email address for privacy in logs and displays.

    Args:
        email: The email address to mask.

    Returns:
        Masked email with username partially hidden.

    Example:
        >>> mask_email('client@example.com')
        'c***@example.com'
        >>> mask_email('ab@example.com')
        'a***@example.com'
        >>> mask_email('a@example.com')
        '***@example.com'
    """
```

**Behavior:**
- Split on `@`
- If no `@` found → return `'***'` (fully masked)
- If username is 1 char → return `'***@domain'`
- If username is 2+ chars → return `'first_char***@domain'`
- Domain is never masked

---

### 6. mask_sensitive_data

```python
def mask_sensitive_data(text: str) -> str:
    """Mask emails and other sensitive data in a text string.

    Used for sanitizing log messages and display output.

    Args:
        text: The text that may contain sensitive data.

    Returns:
        Text with sensitive data masked.

    Example:
        >>> mask_sensitive_data('Email from client@example.com received')
        'Email from c***@example.com received'
    """
```

**Behavior:**
- Find all email patterns using regex: `r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'`
- Replace each with `mask_email()` result
- Return modified text

---

### 7. validate_vault_path

```python
def validate_vault_path(path: Path) -> Path:
    """Validate that the vault path exists, is a directory, and is writable.

    Args:
        path: Path to validate (can be relative or absolute).

    Returns:
        Resolved absolute path to the vault.

    Raises:
        ConfigurationError: If path doesn't exist, isn't a directory,
            or isn't writable.

    Example:
        >>> vault = validate_vault_path(Path('/Users/me/vault'))
        >>> print(vault)
        /Users/me/vault
    """
```

**Behavior:**
- Resolve to absolute path: `path.resolve()`
- Expand user home: handle `~` in path with `path.expanduser()`
- Check `path.exists()` → if not, raise `ConfigurationError`
- Check `path.is_dir()` → if not, raise `ConfigurationError`
- Check writable by attempting to access → use `os.access(path, os.W_OK)`
- Return resolved absolute path

---

## Module Structure

```python
"""Security utilities for the AI Employee project.

This module provides functions for:
- Loading and validating environment variables
- Enforcing DRY_RUN safety mode
- Sanitizing filenames to prevent path traversal
- Masking sensitive data in logs and displays
- Validating vault path configuration

All credential handling goes through this module to ensure
secrets are never logged, displayed, or written to vault files.
"""

import logging
import os
import re
from pathlib import Path

from ai_employee.exceptions import ConfigurationError, DryRunError

logger = logging.getLogger(__name__)


# Constants
_DRY_RUN_TRUE_VALUES: frozenset[str] = frozenset({'true', '1', 'yes'})
_DRY_RUN_FALSE_VALUES: frozenset[str] = frozenset({'false', '0', 'no'})
_EMAIL_PATTERN: re.Pattern[str] = re.compile(
    r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
)
_SAFE_FILENAME_CHARS: re.Pattern[str] = re.compile(r'[^a-zA-Z0-9_.\-]')


# Function implementations follow...
```

---

## Tests to Implement

### tests/unit/test_security.py

```python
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
```

### Test Classes and Methods

```python
class TestLoadEnvVar:
    """Tests for load_env_var function."""

    def test_load_env_var_present(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test loading an existing environment variable."""

    def test_load_env_var_present_with_whitespace(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that whitespace is stripped from values."""

    def test_load_env_var_missing_required_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that missing required variable raises ConfigurationError."""

    def test_load_env_var_empty_required_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that empty string is treated as missing for required vars."""

    def test_load_env_var_missing_optional_returns_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that missing optional variable returns default."""

    def test_load_env_var_present_ignores_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that present variable ignores default value."""


class TestIsDryRun:
    """Tests for is_dry_run function."""

    def test_is_dry_run_default_true_when_unset(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that DRY_RUN defaults to True when not set."""

    def test_is_dry_run_true_when_set_true(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test DRY_RUN=true returns True."""

    def test_is_dry_run_true_when_set_one(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test DRY_RUN=1 returns True."""

    def test_is_dry_run_true_when_set_yes(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test DRY_RUN=yes returns True."""

    def test_is_dry_run_false_when_set_false(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test DRY_RUN=false returns False."""

    def test_is_dry_run_false_when_set_zero(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test DRY_RUN=0 returns False."""

    def test_is_dry_run_false_when_set_no(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test DRY_RUN=no returns False."""

    def test_is_dry_run_case_insensitive(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that DRY_RUN comparison is case insensitive."""

    def test_is_dry_run_invalid_value_defaults_true(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that invalid values default to True (fail-safe)."""


class TestRequireLiveMode:
    """Tests for require_live_mode function."""

    def test_require_live_mode_raises_in_dry_run(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that DryRunError is raised when DRY_RUN=true."""

    def test_require_live_mode_passes_in_live_mode(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that no error is raised when DRY_RUN=false."""

    def test_require_live_mode_includes_action_in_message(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that the action description is included in error message."""


class TestSanitizeFilename:
    """Tests for sanitize_filename function."""

    def test_sanitize_filename_removes_special_chars(self) -> None:
        """Test removal of special characters."""

    def test_sanitize_filename_replaces_spaces(self) -> None:
        """Test that spaces are replaced with underscores."""

    def test_sanitize_filename_replaces_slashes(self) -> None:
        """Test that path separators are replaced."""

    def test_sanitize_filename_prevents_path_traversal(self) -> None:
        """Test that .. sequences are neutralized."""

    def test_sanitize_filename_truncates_long_names(self) -> None:
        """Test truncation to max_length."""

    def test_sanitize_filename_custom_max_length(self) -> None:
        """Test custom max_length parameter."""

    def test_sanitize_filename_empty_string_returns_unnamed(self) -> None:
        """Test that empty input returns 'unnamed'."""

    def test_sanitize_filename_only_special_chars_returns_unnamed(self) -> None:
        """Test that all-special-char input returns 'unnamed'."""

    def test_sanitize_filename_dot_prefix_handled(self) -> None:
        """Test that leading dots are handled."""

    def test_sanitize_filename_preserves_extension(self) -> None:
        """Test that file extensions are preserved."""


class TestMaskEmail:
    """Tests for mask_email function."""

    def test_mask_email_standard_address(self) -> None:
        """Test masking a standard email address."""

    def test_mask_email_short_username_two_chars(self) -> None:
        """Test masking with 2-character username."""

    def test_mask_email_short_username_one_char(self) -> None:
        """Test masking with 1-character username."""

    def test_mask_email_no_at_sign(self) -> None:
        """Test handling of invalid email without @."""

    def test_mask_email_long_username(self) -> None:
        """Test masking with long username."""

    def test_mask_email_subdomain(self) -> None:
        """Test masking email with subdomain."""


class TestMaskSensitiveData:
    """Tests for mask_sensitive_data function."""

    def test_mask_sensitive_data_single_email(self) -> None:
        """Test masking a single email in text."""

    def test_mask_sensitive_data_multiple_emails(self) -> None:
        """Test masking multiple emails in text."""

    def test_mask_sensitive_data_no_sensitive_data(self) -> None:
        """Test text without sensitive data is unchanged."""

    def test_mask_sensitive_data_preserves_surrounding_text(self) -> None:
        """Test that non-email text is preserved."""

    def test_mask_sensitive_data_empty_string(self) -> None:
        """Test that empty string returns empty string."""


class TestValidateVaultPath:
    """Tests for validate_vault_path function."""

    def test_validate_vault_path_valid_directory(self, tmp_path: Path) -> None:
        """Test validation of a valid directory path."""

    def test_validate_vault_path_returns_absolute(self, tmp_path: Path) -> None:
        """Test that returned path is absolute."""

    def test_validate_vault_path_nonexistent_raises(self) -> None:
        """Test that nonexistent path raises ConfigurationError."""

    def test_validate_vault_path_file_not_dir_raises(self, tmp_path: Path) -> None:
        """Test that file path (not directory) raises ConfigurationError."""

    def test_validate_vault_path_expands_user(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that ~ is expanded to user home directory."""

    def test_validate_vault_path_resolves_relative(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that relative paths are resolved to absolute."""
```

---

## Completion Checklist

- [ ] `src/ai_employee/utils/security.py` has module-level docstring
- [ ] All 7 functions implemented with full logic
- [ ] All functions have type hints (parameters + return)
- [ ] All functions have Google-style docstrings with Args, Returns, Raises, Example
- [ ] Uses `logger = logging.getLogger(__name__)` (not print)
- [ ] Imports from `ai_employee.exceptions` work correctly
- [ ] Constants defined at module level (frozen sets for DRY_RUN values, compiled regex)
- [ ] `tests/unit/test_security.py` created with module docstring
- [ ] All test classes and methods have docstrings
- [ ] Tests use `monkeypatch` for environment variable tests
- [ ] Tests use `tmp_path` for filesystem tests
- [ ] All tests pass: `uv run pytest tests/unit/test_security.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/utils/security.py tests/unit/test_security.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/utils/security.py`
- [ ] No print() statements
- [ ] No bare except: clauses
- [ ] Single quotes used throughout
- [ ] Git commit: `feat(security): credential loading, DRY_RUN, input sanitization`
```

