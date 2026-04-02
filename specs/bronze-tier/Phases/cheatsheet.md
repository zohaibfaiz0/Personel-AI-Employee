
---

## CHEATSHEET.md — Create This Now

Create `docs/spec/breakdown/CHEATSHEET.md` with this content:

```markdown
# AI Employee — Coding Cheat Sheet
# ═══════════════════════════════════════════════════════════════
# THIS FILE MUST BE READ BEFORE WRITING ANY CODE
# Location: docs/spec/breakdown/CHEATSHEET.md
# ═══════════════════════════════════════════════════════════════

## Project Identity
- Python 3.13+ | UV package manager | Local-first Obsidian vault
- Reasoning Engine: Claude Code | State: Markdown files in folders
- Project Root: AI_Employee/
- Source Code: src/ai_employee/
- Tests: tests/

## CRITICAL — Read These Rules Before Every Line of Code

### Python Standards (MANDATORY)
```
QUOTES:         Single quotes ONLY ('string' not "string")
LINE LENGTH:    100 characters maximum
TYPE HINTS:     REQUIRED on ALL function parameters AND return types
DOCSTRINGS:     Google-style, REQUIRED on ALL public functions/classes
MODULE DOCS:    REQUIRED at top of every .py file
FILE OPS:       pathlib.Path ONLY (NEVER os.path)
LOGGING:        logging module ONLY (NEVER print())
FILE I/O:       ALWAYS use context managers (with statements)
ENCODING:       ALWAYS specify encoding='utf-8' on open()
EXCEPTIONS:     NEVER bare except: — ALWAYS catch specific types
DEFAULTS:       NEVER mutable default arguments (no def f(x=[]))
IMPORTS:        NEVER star imports (no from x import *)
STATE:          NEVER global mutable state
FORMATTING:     f-strings ONLY (NEVER .format() or %)
FUNCTION SIZE:  50 lines maximum (excluding docstring)
FILE SIZE:      400 lines maximum
```

### Naming Conventions (MANDATORY)
```
Files:          snake_case.py           (gmail_watcher.py)
Classes:        PascalCase              (GmailWatcher)
Functions:      snake_case              (check_for_updates)
Constants:      UPPER_SNAKE_CASE        (MAX_RETRY_ATTEMPTS)
Private:        _leading_underscore     (_processed_ids)
Test files:     test_<module>.py        (test_gmail_watcher.py)
Test functions: test_<behavior>         (test_detects_new_emails)
```

### Import Order (MANDATORY)
```python
# 1. Standard library
import logging
from datetime import datetime, timezone
from pathlib import Path

# 2. Third-party packages
import yaml
from watchdog.observers import Observer

# 3. Local imports
from ai_employee.exceptions import VaultError
from ai_employee.utils.vault import VaultManager
```

### Exception Handling Pattern (MANDATORY)
```python
# WRONG — Never do this
except:
    pass

except Exception:
    do_something()

# CORRECT — Always do this
except SpecificError as e:
    logger.error('Context: %s', e)
    raise

# When wrapping exceptions, preserve the chain
except SomeError as e:
    raise VaultError(f'Failed to parse: {e}') from e
```

### Logging Pattern (MANDATORY)
```python
# At top of every module
logger = logging.getLogger(__name__)

# Usage — NEVER use print()
logger.debug('Detailed info: %s', details)
logger.info('Normal operation: %s', info)
logger.warning('Recoverable issue: %s', issue)
logger.error('Failed operation: %s', error)
```

### File Operations Pattern (MANDATORY)
```python
# CORRECT
from pathlib import Path

filepath = Path('/some/path/file.txt')
content = filepath.read_text(encoding='utf-8')
filepath.write_text(content, encoding='utf-8')

# With context manager for complex operations
with open(filepath, 'r', encoding='utf-8') as f:
    for line in f:
        process(line)

# WRONG — Never do this
import os
content = open('file.txt').read()  # No encoding, no context manager
```

### Function Template (MANDATORY STRUCTURE)
```python
def function_name(
    param1: str,
    param2: int,
    param3: Path | None = None,
) -> ReturnType:
    """One-line summary of what the function does.

    Longer description if needed, explaining behavior,
    edge cases, or important details.

    Args:
        param1: Description of param1.
        param2: Description of param2.
        param3: Description of param3. Defaults to None.

    Returns:
        Description of return value.

    Raises:
        SpecificError: When this error condition occurs.
    """
    # Implementation here
    ...
```

### Class Template (MANDATORY STRUCTURE)
```python
class ClassName:
    """One-line summary of the class purpose.

    Longer description explaining the class's role,
    responsibilities, and usage patterns.

    Attributes:
        attr1: Description of attr1.
        attr2: Description of attr2.
    """

    def __init__(self, param1: str, param2: int) -> None:
        """Initialize ClassName.

        Args:
            param1: Description.
            param2: Description.
        """
        self._param1 = param1
        self._param2 = param2
```

### Test Template (MANDATORY STRUCTURE)
```python
"""Tests for module_name module."""

import pytest
from pathlib import Path

from ai_employee.module_name import function_to_test


class TestFunctionName:
    """Tests for function_name."""

    def test_happy_path_description(self) -> None:
        """Test that function works with valid input."""
        # Arrange
        input_data = 'valid input'
        
        # Act
        result = function_to_test(input_data)
        
        # Assert
        assert result == expected_value

    def test_edge_case_description(self) -> None:
        """Test that function handles edge case correctly."""
        ...

    def test_error_case_raises_specific_error(self) -> None:
        """Test that function raises SpecificError on bad input."""
        with pytest.raises(SpecificError, match='expected message'):
            function_to_test(bad_input)
```

## Project Structure
```
src/ai_employee/
├── __init__.py              # version = "0.1.0"
├── exceptions.py            # ALL custom exceptions
├── utils/
│   ├── vault.py             # VaultManager (file state machine)
│   ├── markdown.py          # YAML frontmatter parsing
│   ├── retry.py             # Exponential backoff decorator
│   ├── security.py          # Credentials, DRY_RUN, sanitization
│   └── logging_config.py    # Console + JSONL logging
├── models/
│   ├── task.py              # Task dataclass
│   ├── approval.py          # ApprovalRequest dataclass
│   └── log_entry.py         # LogEntry dataclass
├── watchers/
│   ├── base_watcher.py      # Abstract base class
│   ├── gmail_watcher.py     # Gmail polling
│   └── filesystem_watcher.py # File drop detection
├── orchestrator/
│   ├── orchestrator.py      # Central coordinator
│   └── watchdog.py          # Process health monitor
├── reasoning/
│   ├── claude_interface.py  # Claude Code subprocess
│   └── prompt_templates.py  # Prompt templates
└── actions/
    ├── approval_handler.py  # Creates approval files
    └── action_executor.py   # Processes approved actions

tests/
├── conftest.py              # Shared fixtures
├── unit/                    # Unit tests (test_*.py)
├── integration/             # Integration tests
└── fixtures/
    └── sample_vault/        # Test vault structure
```

## Exception Hierarchy
```
AIEmployeeError (base)
├── TransientError          # Retry with backoff
├── AuthenticationError     # Alert human, pause
├── ConfigurationError      # Fail at startup
├── VaultError              # File/state issues
├── ActionError             # Action execution failures
│   └── DryRunError         # Blocked by DRY_RUN
└── ReasoningError          # Claude-specific errors
```

## Vault Folders (State Machine)
```
Inbox → Needs_Action → Plans → Pending_Approval → Approved → In_Progress → Done
                                      ↓
                                  Rejected
```

## Before Submitting Code — Verify
- [ ] All functions have type hints
- [ ] All public functions have docstrings
- [ ] Module has module-level docstring
- [ ] No print() statements
- [ ] No bare except: clauses
- [ ] Single quotes used
- [ ] pathlib.Path used (not os.path)
- [ ] logging used (not print)
- [ ] encoding='utf-8' on all open()
- [ ] Tests written for happy path + error case
```

---

## Example: What I'll Provide For Task 1.4

When you ask: *"Give me prompt for Task 1.4"*

I will respond with:

---

### PART A: File Setup Instructions

```
BEFORE RUNNING THE PROMPT:

1. Ensure this file exists (you already created it):
   → docs/spec/breakdown/CHEATSHEET.md

2. Create/update this file with content from PART B:
   → docs/spec/breakdown/CURRENT_TASK.md

3. Create/update these reference files from PART C:
   → docs/spec/breakdown/refs/exceptions.py

4. The AI MUST read these files (in order):
   → docs/spec/breakdown/CHEATSHEET.md
   → docs/spec/breakdown/CURRENT_TASK.md
   → docs/spec/breakdown/refs/exceptions.py
```

---

### PART B: CURRENT_TASK.md

```markdown
# Current Task: 1.4 — Markdown Utilities

## File to Create
Path: src/ai_employee/utils/markdown.py
Test: tests/unit/test_markdown.py

## Dependencies to Import
```python
from typing import Any
import yaml
from ai_employee.exceptions import VaultError
```

## Functions to Implement

### 1. parse_frontmatter
```python
def parse_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter and body from a Markdown string.

    Args:
        content: Full Markdown file content with --- delimited frontmatter.

    Returns:
        Tuple of (frontmatter_dict, body_string).

    Raises:
        VaultError: If frontmatter is missing or YAML is malformed.
    """
```
- Use yaml.safe_load() ONLY (never yaml.load)
- Handle: no delimiters → VaultError
- Handle: no closing --- → VaultError
- Handle: empty frontmatter (---\n---) → return ({}, body)
- Handle: malformed YAML → VaultError wrapping yaml.YAMLError
- Handle: --- inside body → only parse first block
- Preserve body formatting exactly (no stripping)

### 2. generate_frontmatter
```python
def generate_frontmatter(metadata: dict[str, Any], body: str) -> str:
    """Generate complete Markdown string with YAML frontmatter.

    Args:
        metadata: Dict of frontmatter key-value pairs.
        body: Markdown body content.

    Returns:
        Complete Markdown string with --- delimited frontmatter.
    """
```
- Use yaml.safe_dump() with default_flow_style=False

### 3. update_frontmatter
```python
def update_frontmatter(content: str, updates: dict[str, Any]) -> str:
    """Update specific frontmatter fields without touching the body.

    Args:
        content: Existing Markdown file content.
        updates: Dict of fields to update/add.

    Returns:
        Updated Markdown string.
    """
```
- Parse → merge updates into metadata → regenerate

### 4. validate_required_fields
```python
def validate_required_fields(
    metadata: dict[str, Any],
    required: list[str],
) -> list[str]:
    """Check that all required fields exist in frontmatter.

    Returns:
        List of missing field names (empty if all present).
    """
```

### 5. mask_email
```python
def mask_email(email: str) -> str:
    """Mask email address for privacy.
    
    Example: client@example.com → c***@example.com
    """
```
- Handle short usernames (1-2 chars)
- Handle invalid format (no @) → return masked anyway

## Tests to Write (in tests/unit/test_markdown.py)
```
test_parse_frontmatter_valid_content_returns_dict_and_body
test_parse_frontmatter_missing_opening_delimiter_raises_vault_error
test_parse_frontmatter_missing_closing_delimiter_raises_vault_error
test_parse_frontmatter_empty_frontmatter_returns_empty_dict
test_parse_frontmatter_malformed_yaml_raises_vault_error
test_parse_frontmatter_preserves_body_formatting_exactly
test_parse_frontmatter_handles_dashes_in_body
test_parse_frontmatter_unicode_content
test_generate_frontmatter_produces_valid_yaml_with_delimiters
test_generate_frontmatter_roundtrip_parse_generate_match
test_update_frontmatter_changes_specified_fields_only
test_update_frontmatter_adds_new_fields
test_update_frontmatter_preserves_body_exactly
test_validate_required_fields_all_present_returns_empty_list
test_validate_required_fields_missing_returns_missing_names
test_mask_email_standard_address
test_mask_email_short_username
```

## Completion Checklist
- [ ] Module docstring at top of markdown.py
- [ ] All 5 functions implemented
- [ ] All functions have type hints
- [ ] All functions have Google-style docstrings
- [ ] All 17 tests written and passing
- [ ] No print() statements
- [ ] No bare except:
- [ ] Uses yaml.safe_load/safe_dump only
- [ ] Single quotes used throughout
```

---

### PART C: Reference Code

**File: `docs/spec/breakdown/refs/exceptions.py`**

```python
"""Exception hierarchy for the AI Employee project."""


class AIEmployeeError(Exception):
    """Base exception for all AI Employee errors."""

    pass


class TransientError(AIEmployeeError):
    """Retryable errors: network timeout, rate limit, temporary unavailability."""

    pass


class AuthenticationError(AIEmployeeError):
    """Credential or token errors requiring human intervention."""

    pass


class ConfigurationError(AIEmployeeError):
    """Missing or invalid configuration preventing system startup."""

    pass


class VaultError(AIEmployeeError):
    """Errors related to vault file operations.

    Includes: file not found, permission denied, corrupted frontmatter,
    invalid state transition.
    """

    pass


class ActionError(AIEmployeeError):
    """Errors during action execution."""

    pass


class DryRunError(ActionError):
    """Raised when an action is blocked by DRY_RUN mode."""

    pass


class ReasoningError(AIEmployeeError):
    """Errors related to Claude Code reasoning."""

    pass
```

---

### PART D: The Prompt

```
You are implementing a Python module for the AI Employee project.

MANDATORY: Before writing ANY code, you MUST read these files in order:
1. docs/spec/breakdown/CHEATSHEET.md — Contains ALL coding rules you must follow
2. docs/spec/breakdown/CURRENT_TASK.md — Contains the exact specification for this task
3. docs/spec/breakdown/refs/exceptions.py — Contains the exception classes to import

After reading those files, implement:
1. The module: src/ai_employee/utils/markdown.py
2. The tests: tests/unit/test_markdown.py

CRITICAL RULES (from CHEATSHEET.md):
- Single quotes only
- Type hints on ALL functions
- Google-style docstrings on ALL functions
- Module docstring at file top
- Never use print(), use logging
- Never use bare except:
- Use pathlib.Path, not os.path
- Use yaml.safe_load/safe_dump ONLY

The implementation must pass:
- uv run ruff check src/ai_employee/utils/markdown.py
- uv run pyright src/ai_employee/utils/markdown.py  
- uv run pytest tests/unit/test_markdown.py -v

Read the files now and implement the task.
```

---
