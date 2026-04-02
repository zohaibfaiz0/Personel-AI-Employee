```markdown
# Current Task: 1.2 — Exception Hierarchy

## Objective
Create the project-wide exception hierarchy. All custom exceptions used throughout the AI Employee project are defined in a single file for consistency and easy importing.

## Files to Create/Modify

### 1. Implementation File
**Path:** `src/ai_employee/exceptions.py`
**Action:** Replace the placeholder content with full implementation

### 2. Test File
**Path:** `tests/unit/test_exceptions.py`
**Action:** Create new file

---

## Exception Hierarchy Design

```
AIEmployeeError (base)
├── TransientError          # Retry with backoff (network, rate limits)
├── AuthenticationError     # Credential errors, needs human intervention
├── ConfigurationError      # Missing/invalid config, fail at startup
├── VaultError              # File operations, state machine errors
├── ActionError             # Action execution failures
│   └── DryRunError         # Blocked by DRY_RUN mode
└── ReasoningError          # Claude Code specific errors
```

---

## Implementation: src/ai_employee/exceptions.py

```python
"""Exception hierarchy for the AI Employee project.

This module defines all custom exceptions used throughout the project.
All exceptions inherit from AIEmployeeError, allowing callers to catch
all project-specific exceptions with a single except clause if needed.

Exception Categories:
    - TransientError: Temporary failures that should be retried
    - AuthenticationError: Credential issues requiring human intervention
    - ConfigurationError: Setup problems preventing system startup
    - VaultError: File system and state machine errors
    - ActionError: Failures during action execution
    - ReasoningError: Claude Code related errors

Example:
    >>> from ai_employee.exceptions import VaultError
    >>> raise VaultError('File not found in vault')
    
    >>> try:
    ...     some_operation()
    ... except TransientError as e:
    ...     # Retry the operation
    ...     pass
"""
```

### Exception Classes to Implement

#### 1. AIEmployeeError (Base)
```python
class AIEmployeeError(Exception):
    """Base exception for all AI Employee errors.

    All custom exceptions in this project inherit from this class,
    allowing callers to catch all project-specific exceptions with:
    
        except AIEmployeeError as e:
            handle_any_project_error(e)
    """

    pass
```

#### 2. TransientError
```python
class TransientError(AIEmployeeError):
    """Retryable errors such as network timeouts or rate limits.

    These errors are temporary and the operation should be retried
    with exponential backoff. Examples include:
    
    - Network connection timeouts
    - API rate limit responses (HTTP 429)
    - Temporary service unavailability (HTTP 503)
    
    Example:
        >>> raise TransientError('Gmail API rate limit exceeded')
    """

    pass
```

#### 3. AuthenticationError
```python
class AuthenticationError(AIEmployeeError):
    """Credential or token errors requiring human intervention.

    These errors indicate that authentication has failed and the
    system cannot automatically recover. The affected component
    should pause and alert the user. Examples include:
    
    - Expired OAuth tokens that cannot be refreshed
    - Invalid API credentials
    - Revoked access permissions
    
    Example:
        >>> raise AuthenticationError('Gmail OAuth token expired')
    """

    pass
```

#### 4. ConfigurationError
```python
class ConfigurationError(AIEmployeeError):
    """Missing or invalid configuration preventing system startup.

    These errors should cause the system to fail loudly at startup
    rather than failing silently at runtime. Examples include:
    
    - Missing required environment variables
    - Invalid vault path
    - Malformed configuration files
    
    Example:
        >>> raise ConfigurationError('VAULT_PATH environment variable not set')
    """

    pass
```

#### 5. VaultError
```python
class VaultError(AIEmployeeError):
    """Errors related to vault file operations.

    These errors indicate problems with the Obsidian vault filesystem
    operations or state machine violations. Examples include:
    
    - File not found in expected vault folder
    - Invalid state transition (e.g., moving from Done back to Inbox)
    - Corrupted or unparseable YAML frontmatter
    - Permission denied on vault directory
    
    Example:
        >>> raise VaultError('Invalid transition: cannot move from Done to Inbox')
    """

    pass
```

#### 6. ActionError
```python
class ActionError(AIEmployeeError):
    """Errors during action execution.

    These errors occur when attempting to execute an approved action
    via MCP servers or other external integrations. Examples include:
    
    - Failed to send email
    - Payment processing error
    - External API failure during action execution
    
    Example:
        >>> raise ActionError('Failed to send email: SMTP connection refused')
    """

    pass
```

#### 7. DryRunError (subclass of ActionError)
```python
class DryRunError(ActionError):
    """Raised when an action is blocked by DRY_RUN mode.

    This is not a true error but a safety mechanism. When DRY_RUN
    is enabled, any attempt to execute a real external action will
    raise this exception instead of performing the action.
    
    Example:
        >>> raise DryRunError('Blocked: send_email to user@example.com')
    """

    pass
```

#### 8. ReasoningError
```python
class ReasoningError(AIEmployeeError):
    """Errors related to Claude Code reasoning operations.

    These errors occur during AI reasoning tasks, such as invoking
    Claude Code or parsing its responses. Examples include:
    
    - Claude Code subprocess timeout
    - Failed to parse Claude's response format
    - Claude Code not installed or not accessible
    
    Example:
        >>> raise ReasoningError('Claude Code timed out after 300 seconds')
    """

    pass
```

---

## Implementation: tests/unit/test_exceptions.py

```python
"""Tests for the exceptions module.

Verifies that all exception classes:
- Are properly defined and importable
- Inherit from the correct parent class
- Can be instantiated with a message
- Preserve exception chaining with 'from'
"""
```

### Tests to Implement

```python
class TestExceptionHierarchy:
    """Tests for exception inheritance structure."""

    def test_all_exceptions_inherit_from_ai_employee_error(self) -> None:
        """Verify all custom exceptions inherit from AIEmployeeError."""
        # Test each exception class

    def test_dry_run_error_inherits_from_action_error(self) -> None:
        """Verify DryRunError is a subclass of ActionError."""


class TestExceptionInstantiation:
    """Tests for exception instantiation."""

    def test_ai_employee_error_with_message(self) -> None:
        """Verify AIEmployeeError can be raised with a message."""

    def test_transient_error_with_message(self) -> None:
        """Verify TransientError can be raised with a message."""

    def test_authentication_error_with_message(self) -> None:
        """Verify AuthenticationError can be raised with a message."""

    def test_configuration_error_with_message(self) -> None:
        """Verify ConfigurationError can be raised with a message."""

    def test_vault_error_with_message(self) -> None:
        """Verify VaultError can be raised with a message."""

    def test_action_error_with_message(self) -> None:
        """Verify ActionError can be raised with a message."""

    def test_dry_run_error_with_message(self) -> None:
        """Verify DryRunError can be raised with a message."""

    def test_reasoning_error_with_message(self) -> None:
        """Verify ReasoningError can be raised with a message."""


class TestExceptionChaining:
    """Tests for exception chaining (raise ... from ...)."""

    def test_vault_error_preserves_cause(self) -> None:
        """Verify exception chaining preserves __cause__."""
        # Example:
        # try:
        #     raise ValueError('original')
        # except ValueError as e:
        #     raise VaultError('wrapped') from e
        # 
        # Verify __cause__ is the original ValueError

    def test_transient_error_preserves_cause(self) -> None:
        """Verify TransientError preserves __cause__ when chained."""

    def test_reasoning_error_preserves_cause(self) -> None:
        """Verify ReasoningError preserves __cause__ when chained."""


class TestExceptionCatching:
    """Tests for catching exceptions by parent type."""

    def test_catch_all_with_ai_employee_error(self) -> None:
        """Verify all exceptions can be caught with AIEmployeeError."""
        # Raise TransientError, catch with AIEmployeeError
        # Raise VaultError, catch with AIEmployeeError
        # etc.

    def test_catch_dry_run_error_with_action_error(self) -> None:
        """Verify DryRunError can be caught with ActionError."""
```

---

## Completion Checklist

- [ ] `src/ai_employee/exceptions.py` has module-level docstring
- [ ] All 8 exception classes defined
- [ ] All exception classes have Google-style docstrings with examples
- [ ] `AIEmployeeError` is the base class
- [ ] `DryRunError` inherits from `ActionError` (not directly from `AIEmployeeError`)
- [ ] All other exceptions inherit directly from `AIEmployeeError`
- [ ] `tests/unit/test_exceptions.py` created
- [ ] Tests verify inheritance hierarchy
- [ ] Tests verify instantiation with messages
- [ ] Tests verify exception chaining (__cause__)
- [ ] Tests verify catching by parent type
- [ ] All tests pass: `uv run pytest tests/unit/test_exceptions.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/exceptions.py tests/unit/test_exceptions.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/exceptions.py`
- [ ] No print() statements
- [ ] No bare except: clauses
- [ ] Single quotes used throughout
- [ ] Git commit: `feat(exceptions): define project-wide exception hierarchy`
```

