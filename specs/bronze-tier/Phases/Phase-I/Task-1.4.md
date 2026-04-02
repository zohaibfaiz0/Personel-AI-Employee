
```markdown
# Current Task: 1.4 — Markdown Utilities

## Objective
Build the Markdown parsing and generation utility for YAML frontmatter handling. This is the serialization layer between Python data structures and vault Markdown files. Every file in the vault uses YAML frontmatter for metadata.

## Files to Create/Modify

### 1. Implementation File
**Path:** `src/ai_employee/utils/markdown.py`
**Action:** Replace the placeholder content with full implementation

### 2. Test File
**Path:** `tests/unit/test_markdown.py`
**Action:** Create new file

---

## Dependencies

```python
from typing import Any

import yaml

from ai_employee.exceptions import VaultError
```

Reference file location: `specs/bronze-tier/breakdown/refs/exceptions.py`

---

## Vault File Format Context

All vault files follow this structure:

```markdown
---
type: email
created: 2026-01-07T10:30:00Z
status: pending
priority: high
source: gmail_watcher
---

# Email Subject

Body content here...

## Suggested Actions

- [ ] Action item one
- [ ] Action item two
```

The `---` delimiters separate YAML frontmatter from the Markdown body.

---

## Functions to Implement

### 1. parse_frontmatter

```python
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
        >>> content = '---\\ntype: email\\n---\\n# Title\\nBody'
        >>> metadata, body = parse_frontmatter(content)
        >>> metadata
        {'type': 'email'}
        >>> body
        '# Title\\nBody'
    """
```

**Behavior:**
- Content must start with `---` (after optional leading whitespace/newlines)
- Find the closing `---` delimiter
- Extract YAML between the two `---` markers
- Parse with `yaml.safe_load()` — NEVER `yaml.load()`
- If no opening `---` → raise `VaultError('Missing frontmatter: no opening --- delimiter')`
- If no closing `---` → raise `VaultError('Missing frontmatter: no closing --- delimiter')`
- If YAML is malformed → raise `VaultError` wrapping the `yaml.YAMLError`
- Empty frontmatter (`---\n---`) → return `({}, body)`
- Body may contain `---` (horizontal rules) — only parse the FIRST frontmatter block
- Preserve body formatting exactly (don't strip leading/trailing whitespace from body)
- Strip the single newline immediately after closing `---` if present

---

### 2. generate_frontmatter

```python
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
        >>> content = generate_frontmatter({'type': 'email'}, '# Title\\nBody')
        >>> print(content)
        ---
        type: email
        ---
        # Title
        Body
    """
```

**Behavior:**
- Use `yaml.safe_dump()` with `default_flow_style=False`, `allow_unicode=True`, `sort_keys=False`
- Format: `---\n{yaml_content}---\n{body}`
- If metadata is empty dict → still include the delimiters: `---\n---\n{body}`
- Don't add extra blank lines between frontmatter and body
- Preserve body content exactly as provided

---

### 3. update_frontmatter

```python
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
        >>> content = '---\\nstatus: pending\\n---\\nBody'
        >>> updated = update_frontmatter(content, {'status': 'done', 'completed': '2026-01-07'})
        >>> # Frontmatter now has status: done and completed: 2026-01-07
    """
```

**Behavior:**
- Parse existing content with `parse_frontmatter()`
- Merge updates into metadata dict: `metadata.update(updates)`
- Regenerate with `generate_frontmatter()`
- Body is preserved exactly
- New fields are added, existing fields are overwritten

---

### 4. validate_required_fields

```python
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
```

**Behavior:**
- Check each required field exists as a key in metadata
- Return list of field names that are missing
- Empty list means all required fields are present
- Don't check field values — only presence of keys
- `None` values count as present (the key exists)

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
- If no `@` found → return `'***'`
- If username is 0 chars (edge case `@domain.com`) → return `'***@domain'`
- If username is 1 char → return `'***@domain'`
- If username is 2+ chars → return `'first_char***@domain'`
- Domain is never masked

**Note:** This function duplicates functionality from security.py. This is intentional — the markdown module should be self-contained for its specific use case of masking emails when generating sanitized output. In production, you might import from security.py instead, but for this task, implement it here.

---

## Module Structure

```python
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

from typing import Any

import yaml

from ai_employee.exceptions import VaultError


# Constants
_FRONTMATTER_DELIMITER: str = '---'


def parse_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    ...


def generate_frontmatter(metadata: dict[str, Any], body: str) -> str:
    ...


def update_frontmatter(content: str, updates: dict[str, Any]) -> str:
    ...


def validate_required_fields(
    metadata: dict[str, Any],
    required: list[str],
) -> list[str]:
    ...


def mask_email(email: str) -> str:
    ...
```

---

## Edge Cases to Handle

### parse_frontmatter edge cases:
1. No frontmatter at all → `VaultError`
2. Opening `---` but no closing `---` → `VaultError`
3. Empty frontmatter (`---\n---\n`) → return `({}, body)`
4. Malformed YAML → `VaultError` wrapping yaml.YAMLError
5. `---` inside body content (horizontal rule) → only parse first block
6. Unicode content → preserve exactly
7. Windows line endings (`\r\n`) → handle gracefully
8. Trailing whitespace → preserve in body
9. File starts with whitespace before `---` → should still work

### generate_frontmatter edge cases:
1. Empty metadata dict → include empty frontmatter delimiters
2. Empty body string → just frontmatter with no body
3. Metadata with None values → include in YAML
4. Unicode in metadata/body → preserve with `allow_unicode=True`
5. Multiline string values in metadata → YAML handles correctly

### mask_email edge cases:
1. No `@` symbol → return `'***'`
2. Empty string → return `'***'`
3. Just `@domain.com` → return `'***@domain.com'`
4. Single char username → return `'***@domain'`

---

## Tests to Implement

### tests/unit/test_markdown.py

```python
"""Tests for markdown utilities module."""

from typing import Any

import pytest

from ai_employee.exceptions import VaultError
from ai_employee.utils.markdown import (
    generate_frontmatter,
    mask_email,
    parse_frontmatter,
    update_frontmatter,
    validate_required_fields,
)
```

### Test Classes and Methods

```python
class TestParseFrontmatter:
    """Tests for parse_frontmatter function."""

    def test_parse_valid_frontmatter(self) -> None:
        """Test parsing valid frontmatter returns dict and body."""

    def test_parse_multiple_fields(self) -> None:
        """Test parsing frontmatter with multiple fields."""

    def test_parse_missing_opening_delimiter_raises(self) -> None:
        """Test that missing opening --- raises VaultError."""

    def test_parse_missing_closing_delimiter_raises(self) -> None:
        """Test that missing closing --- raises VaultError."""

    def test_parse_empty_frontmatter(self) -> None:
        """Test that empty frontmatter returns empty dict."""

    def test_parse_malformed_yaml_raises(self) -> None:
        """Test that malformed YAML raises VaultError."""

    def test_parse_preserves_body_exactly(self) -> None:
        """Test that body content is preserved exactly."""

    def test_parse_handles_dashes_in_body(self) -> None:
        """Test that --- in body (horizontal rule) doesn't break parsing."""

    def test_parse_unicode_content(self) -> None:
        """Test that unicode content is preserved."""

    def test_parse_windows_line_endings(self) -> None:
        """Test handling of Windows \\r\\n line endings."""

    def test_parse_whitespace_before_delimiter(self) -> None:
        """Test handling of whitespace before opening ---."""

    def test_parse_nested_yaml_structures(self) -> None:
        """Test parsing nested YAML (lists, dicts)."""

    def test_parse_yaml_with_none_values(self) -> None:
        """Test parsing YAML with null/None values."""


class TestGenerateFrontmatter:
    """Tests for generate_frontmatter function."""

    def test_generate_simple_frontmatter(self) -> None:
        """Test generating frontmatter with simple metadata."""

    def test_generate_multiple_fields(self) -> None:
        """Test generating frontmatter with multiple fields."""

    def test_generate_empty_metadata(self) -> None:
        """Test generating with empty metadata dict."""

    def test_generate_empty_body(self) -> None:
        """Test generating with empty body string."""

    def test_generate_unicode_content(self) -> None:
        """Test generating with unicode in metadata and body."""

    def test_generate_preserves_body_exactly(self) -> None:
        """Test that body content is not modified."""

    def test_generate_nested_structures(self) -> None:
        """Test generating with nested YAML structures."""

    def test_generate_none_values(self) -> None:
        """Test generating with None values in metadata."""

    def test_roundtrip_parse_generate(self) -> None:
        """Test that parse(generate(data)) returns original data."""


class TestUpdateFrontmatter:
    """Tests for update_frontmatter function."""

    def test_update_existing_field(self) -> None:
        """Test updating an existing frontmatter field."""

    def test_update_add_new_field(self) -> None:
        """Test adding a new field to frontmatter."""

    def test_update_multiple_fields(self) -> None:
        """Test updating multiple fields at once."""

    def test_update_preserves_body(self) -> None:
        """Test that body content is preserved after update."""

    def test_update_preserves_unmodified_fields(self) -> None:
        """Test that fields not in updates are preserved."""

    def test_update_invalid_frontmatter_raises(self) -> None:
        """Test that invalid frontmatter raises VaultError."""


class TestValidateRequiredFields:
    """Tests for validate_required_fields function."""

    def test_validate_all_present(self) -> None:
        """Test that empty list returned when all fields present."""

    def test_validate_one_missing(self) -> None:
        """Test that missing field name is returned."""

    def test_validate_multiple_missing(self) -> None:
        """Test that multiple missing field names are returned."""

    def test_validate_empty_metadata(self) -> None:
        """Test validation with empty metadata."""

    def test_validate_empty_required_list(self) -> None:
        """Test validation with no required fields."""

    def test_validate_none_value_counts_as_present(self) -> None:
        """Test that None values count as present (key exists)."""


class TestMaskEmail:
    """Tests for mask_email function."""

    def test_mask_standard_email(self) -> None:
        """Test masking a standard email address."""

    def test_mask_long_username(self) -> None:
        """Test masking email with long username."""

    def test_mask_two_char_username(self) -> None:
        """Test masking email with 2-character username."""

    def test_mask_one_char_username(self) -> None:
        """Test masking email with 1-character username."""

    def test_mask_no_at_sign(self) -> None:
        """Test masking string without @ symbol."""

    def test_mask_empty_string(self) -> None:
        """Test masking empty string."""

    def test_mask_empty_username(self) -> None:
        """Test masking @domain.com (empty username)."""

    def test_mask_subdomain(self) -> None:
        """Test masking email with subdomain."""
```

---

## Completion Checklist

- [ ] `src/ai_employee/utils/markdown.py` has module-level docstring
- [ ] All 5 functions implemented with full logic
- [ ] All functions have type hints (parameters + return)
- [ ] All functions have Google-style docstrings with Args, Returns, Raises, Example
- [ ] Uses `yaml.safe_load()` and `yaml.safe_dump()` ONLY (never yaml.load)
- [ ] `yaml.safe_dump()` uses `default_flow_style=False`, `allow_unicode=True`, `sort_keys=False`
- [ ] Imports from `ai_employee.exceptions` work correctly
- [ ] `tests/unit/test_markdown.py` created with module docstring
- [ ] All test classes and methods have docstrings
- [ ] At least 35 tests covering all functions and edge cases
- [ ] Roundtrip test verifies `parse(generate(data, body))` returns original
- [ ] All tests pass: `uv run pytest tests/unit/test_markdown.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/utils/markdown.py tests/unit/test_markdown.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/utils/markdown.py`
- [ ] No print() statements
- [ ] No bare except: clauses
- [ ] Single quotes used throughout
- [ ] Git commit: `feat(markdown): YAML frontmatter parsing and generation`
```
