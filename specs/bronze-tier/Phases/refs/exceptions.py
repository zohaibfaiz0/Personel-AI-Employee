"""Exception hierarchy for the AI Employee project."""


class AIEmployeeError(Exception):
    """Base exception for all AI Employee errors."""
    pass


class TransientError(AIEmployeeError):
    """Retryable errors such as network timeouts or rate limits."""
    pass


class AuthenticationError(AIEmployeeError):
    """Credential or token errors requiring human intervention."""
    pass


class ConfigurationError(AIEmployeeError):
    """Missing or invalid configuration preventing system startup."""
    pass


class VaultError(AIEmployeeError):
    """Errors related to vault file operations."""
    pass


class ActionError(AIEmployeeError):
    """Errors during action execution."""
    pass


class DryRunError(ActionError):
    """Raised when an action is blocked by DRY_RUN mode."""
    pass


class ReasoningError(AIEmployeeError):
    """Errors related to Claude Code reasoning operations."""
    pass