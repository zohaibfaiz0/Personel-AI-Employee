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
_EMAIL_PATTERN: re.Pattern[str] = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
_SAFE_FILENAME_CHARS: re.Pattern[str] = re.compile(r'[^a-zA-Z0-9_.\\-]')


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
    value = os.environ.get(name)

    if value is not None:
        value = value.strip()
        if value:  # Non-empty string
            return value
        # Empty string, treat as missing
        if required:
            raise ConfigurationError(f'Environment variable {name} is set but empty')
        return default if default is not None else ''

    # Variable is not set
    if required:
        raise ConfigurationError(f'Required environment variable {name} is not set')
    return default if default is not None else ''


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
    dry_run_value = os.environ.get('DRY_RUN', '').strip().lower()

    if not dry_run_value:
        # DRY_RUN not set, default to True (safe mode)
        return True

    # If value is in the false values set, return False, else default to True (fail-safe)
    return dry_run_value not in _DRY_RUN_FALSE_VALUES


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
    if is_dry_run():
        raise DryRunError(f'Blocked by DRY_RUN mode: {action_description}')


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
    if not name:
        return 'unnamed'

    # Replace spaces with underscores
    name = name.replace(' ', '_')

    # Replace path separators with underscores
    name = name.replace('/', '_').replace('\\', '_')

    # Replace sequences of dots to prevent path traversal
    name = name.replace('..', '__')

    # Remove characters not in: a-zA-Z0-9_.-
    name = _SAFE_FILENAME_CHARS.sub('', name)

    # Truncate to max_length
    name = name[:max_length]

    # If result is empty, return 'unnamed'
    if not name:
        return 'unnamed'

    # If result starts with ., prepend 'file_'
    if name.startswith('.'):
        name = 'file_' + name

    # Strip trailing underscores only (keep leading underscores from path traversal)
    name = name.rstrip('_')
    if not name:
        name = '_'

    return name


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
    if '@' not in email:
        return '***'

    username, domain = email.rsplit('@', 1)

    if len(username) <= 1:
        return f'***@{domain}'
    else:
        return f'{username[0]}***@{domain}'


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

    def replace_email(match: re.Match[str]) -> str:
        """Replace matched email with masked version."""
        email = match.group(0)
        return mask_email(email)

    return _EMAIL_PATTERN.sub(replace_email, text)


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
    # Expand user home and resolve to absolute path
    expanded_path = path.expanduser()
    resolved_path = expanded_path.resolve()

    # Check if path exists
    if not resolved_path.exists():
        raise ConfigurationError(f'Vault path does not exist: {resolved_path}')

    # Check if path is a directory
    if not resolved_path.is_dir():
        raise ConfigurationError(f'Vault path is not a directory: {resolved_path}')

    # Check if path is writable
    if not os.access(resolved_path, os.W_OK):
        raise ConfigurationError(f'Vault path is not writable: {resolved_path}')

    return resolved_path
