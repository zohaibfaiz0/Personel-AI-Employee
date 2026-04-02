"""Markdown utilities for parsing and generating YAML frontmatter.

This module handles the serialization layer between Python data structures
and vault Markdown files. All vault files use YAML frontmatter for metadata,
delimited by --- markers.

File Format:
    ---
    key: value
    another_key: another_value
    ---
    # Markdown Body
    Content here...

Functions:
    parse_frontmatter: Extract metadata dict and body from Markdown
    generate_frontmatter: Create Markdown string from metadata and body
    update_frontmatter: Modify frontmatter fields without changing body
    validate_required_fields: Check for required metadata fields
    mask_email: Mask email addresses for privacy

Note:
    Always use yaml.safe_load() and yaml.safe_dump() — never yaml.load()
    which can execute arbitrary code.
"""

from typing import Any, cast

import yaml

from ai_employee.exceptions import VaultError

# Constants
_FRONTMATTER_DELIMITER: str = '---'


def parse_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter and body from a Markdown string.

    Splits a Markdown file into its YAML frontmatter metadata and
    the remaining body content. The frontmatter must be delimited
    by --- at the start of the file.

    Args:
        content: Full Markdown file content with --- delimited frontmatter.

    Returns:
        Tuple of (frontmatter_dict, body_string).
        - frontmatter_dict: Parsed YAML as a dictionary
        - body_string: Everything after the closing ---

    Raises:
        VaultError: If frontmatter delimiters are missing or YAML is malformed.

    Example:
        >>> content = '---\ntype: email\n---\n# Title\nBody'
        >>> metadata, body = parse_frontmatter(content)
        >>> metadata
        {'type': 'email'}
        >>> body
        '# Title\nBody'
    """
    lines = content.splitlines(keepends=True)

    # Check if content starts with --- after optional leading whitespace/newlines
    start_idx = 0
    while start_idx < len(lines) and lines[start_idx].strip() == '':
        start_idx += 1

    if start_idx >= len(lines) or not lines[start_idx].strip() == _FRONTMATTER_DELIMITER:
        raise VaultError('Missing frontmatter: no opening --- delimiter')

    # Look for the closing --- delimiter
    end_idx = start_idx + 1
    while end_idx < len(lines):
        if lines[end_idx].strip() == _FRONTMATTER_DELIMITER:
            break
        end_idx += 1

    if end_idx >= len(lines):
        raise VaultError('Missing frontmatter: no closing --- delimiter')

    # Extract YAML content (between the delimiters)
    yaml_lines = lines[start_idx + 1 : end_idx]
    yaml_content = ''.join(yaml_lines)

    # Extract body (everything after the closing delimiter)
    body_lines = lines[end_idx + 1 :]
    body_content = ''.join(body_lines)

    # Parse the YAML
    try:
        if not yaml_content.strip():
            # Empty frontmatter, return empty dict
            metadata: dict[str, Any] = {}
        else:
            parsed_data = yaml.safe_load(yaml_content)
            if not isinstance(parsed_data, dict):
                raise VaultError(f'Expected dict for frontmatter, got {type(parsed_data).__name__}')
            metadata: dict[str, Any] = cast(
                'dict[str, Any]', parsed_data
            )  # Cast to properly typed dict
    except yaml.YAMLError as e:
        raise VaultError(f'Invalid YAML in frontmatter: {e}') from e

    return metadata, body_content


def generate_frontmatter(metadata: dict[str, Any], body: str) -> str:
    """Generate a complete Markdown string with YAML frontmatter.

    Combines a metadata dictionary and body content into a properly
    formatted Markdown file with YAML frontmatter.

    Args:
        metadata: Dict of frontmatter key-value pairs.
        body: Markdown body content.

    Returns:
        Complete Markdown string with --- delimited frontmatter.

    Example:
        >>> content = generate_frontmatter({'type': 'email'}, '# Title\nBody')
        >>> print(content)
        ---
        type: email
        ---
        # Title
        Body
    """
    if not metadata:
        # If metadata is empty, just output the delimiters with no content between
        return f'{_FRONTMATTER_DELIMITER}\n{_FRONTMATTER_DELIMITER}\n{body}'

    yaml_content = yaml.safe_dump(
        metadata, default_flow_style=False, allow_unicode=True, sort_keys=False
    )

    # Format: ---\n{yaml_content}---\n{body}
    result = f'{_FRONTMATTER_DELIMITER}\n{yaml_content}{_FRONTMATTER_DELIMITER}\n{body}'
    return result


def update_frontmatter(content: str, updates: dict[str, Any]) -> str:
    """Update specific frontmatter fields without touching the body.

    Parses existing content, merges updates into the frontmatter,
    and regenerates the complete Markdown string.

    Args:
        content: Existing Markdown file content.
        updates: Dict of fields to update or add.

    Returns:
        Updated Markdown string with modified frontmatter.

    Raises:
        VaultError: If the content has invalid frontmatter.

    Example:
        >>> content = '---\nstatus: pending\n---\nBody'
        >>> updated = update_frontmatter(content, {'status': 'done', 'completed': '2026-01-07'})
        >>> # Frontmatter now has status: done and completed: 2026-01-07
    """
    metadata, body = parse_frontmatter(content)
    metadata.update(updates)
    return generate_frontmatter(metadata, body)


def validate_required_fields(
    metadata: dict[str, Any],
    required: list[str],
) -> list[str]:
    """Check that all required fields exist in frontmatter metadata.

    Args:
        metadata: Parsed frontmatter dictionary.
        required: List of required field names.

    Returns:
        List of missing field names. Empty list if all present.

    Example:
        >>> metadata = {'type': 'email', 'status': 'pending'}
        >>> validate_required_fields(metadata, ['type', 'status', 'priority'])
        ['priority']
        >>> validate_required_fields(metadata, ['type', 'status'])
        []
    """
    missing_fields: list[str] = []
    for field in required:
        if field not in metadata:
            missing_fields.append(field)
    return missing_fields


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

    # Find the last @ symbol to handle cases like user+tag@example.com
    at_index = email.rfind('@')
    username = email[:at_index]
    domain = email[at_index:]

    if len(username) <= 1:
        return f'***{domain}'
    else:
        return f'{username[0]}***{domain}'
