"""Exception hierarchy for the AI Employee project.

This module defines all custom exceptions used throughout the project.
All exceptions inherit from AIEmployeeError, allowing callers to catch
all project-specific exceptions with a single except clause if needed.

Exception Categories:
    - TransientError: Temporary failures that should be retried
    - AuthenticationError: Credential issues requiring human intervention
    - ConfigurationError: Setup problems preventing system startup
    - VaultError: File system and state machine errors
    - ActionError: Action execution failures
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


class AIEmployeeError(Exception):
    """Base exception for all AI Employee errors.

    All custom exceptions in this project inherit from this class,
    allowing callers to catch all project-specific exceptions with:

        except AIEmployeeError as e:
            handle_any_project_error(e)
    """

    pass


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


class DryRunError(ActionError):
    """Raised when an action is blocked by DRY_RUN mode.

    This is not a true error but a safety mechanism. When DRY_RUN
    is enabled, any attempt to execute a real external action will
    raise this exception instead of performing the action.

    Example:
        >>> raise DryRunError('Blocked: send_email to user@example.com')
    """

    pass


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
