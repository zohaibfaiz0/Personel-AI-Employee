

"""Security utilities for the AI Employee project.

This module provides functions for:
- Loading and validating environment variables
- Enforcing DRY_RUN safety mode
- Sanitizing filenames to prevent path traversal
- Masking sensitive data in logs and displays
- Validating vault path configuration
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


def mask_email(email: str) -> str:
    """Mask an email address for privacy in logs and displays.

    Args:
        email: The email address to mask.

    Returns:
        Masked email with username partially hidden.

    Example:
        >>> mask_email('client@example.com')
        'c***@example.com'
    """
    if '@' not in email:
        return '***'
    
    parts = email.split('@', 1)
    username = parts[0]
    domain = parts[1]
    
    if len(username) <= 1:
        return f'***@{domain}'
    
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
        return mask_email(match.group(0))
    
    return _EMAIL_PATTERN.sub(replace_email, text)


# Other functions omitted for brevity - only mask_sensitive_data is needed for this task
