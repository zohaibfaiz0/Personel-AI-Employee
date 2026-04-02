"""Tests for the exceptions module.

Verifies that all exception classes:
- Are properly defined and importable
- Inherit from the correct parent class
- Can be instantiated with a message
- Preserve exception chaining with 'from'
"""

from ai_employee.exceptions import (
    ActionError,
    AIEmployeeError,
    AuthenticationError,
    ConfigurationError,
    DryRunError,
    ReasoningError,
    TransientError,
    VaultError,
)


class TestExceptionHierarchy:
    """Tests for exception inheritance structure."""

    def test_all_exceptions_inherit_from_ai_employee_error(self) -> None:
        """Verify all custom exceptions inherit from AIEmployeeError."""
        assert issubclass(TransientError, AIEmployeeError)
        assert issubclass(AuthenticationError, AIEmployeeError)
        assert issubclass(ConfigurationError, AIEmployeeError)
        assert issubclass(VaultError, AIEmployeeError)
        assert issubclass(ActionError, AIEmployeeError)
        assert issubclass(ReasoningError, AIEmployeeError)

    def test_dry_run_error_inherits_from_action_error(self) -> None:
        """Verify DryRunError is a subclass of ActionError."""
        assert issubclass(DryRunError, ActionError)
        assert issubclass(DryRunError, AIEmployeeError)


class TestExceptionInstantiation:
    """Tests for exception instantiation."""

    def test_ai_employee_error_with_message(self) -> None:
        """Verify AIEmployeeError can be raised with a message."""
        exception = AIEmployeeError('Test message')
        assert str(exception) == 'Test message'

    def test_transient_error_with_message(self) -> None:
        """Verify TransientError can be raised with a message."""
        exception = TransientError('Test message')
        assert str(exception) == 'Test message'

    def test_authentication_error_with_message(self) -> None:
        """Verify AuthenticationError can be raised with a message."""
        exception = AuthenticationError('Test message')
        assert str(exception) == 'Test message'

    def test_configuration_error_with_message(self) -> None:
        """Verify ConfigurationError can be raised with a message."""
        exception = ConfigurationError('Test message')
        assert str(exception) == 'Test message'

    def test_vault_error_with_message(self) -> None:
        """Verify VaultError can be raised with a message."""
        exception = VaultError('Test message')
        assert str(exception) == 'Test message'

    def test_action_error_with_message(self) -> None:
        """Verify ActionError can be raised with a message."""
        exception = ActionError('Test message')
        assert str(exception) == 'Test message'

    def test_dry_run_error_with_message(self) -> None:
        """Verify DryRunError can be raised with a message."""
        exception = DryRunError('Test message')
        assert str(exception) == 'Test message'

    def test_reasoning_error_with_message(self) -> None:
        """Verify ReasoningError can be raised with a message."""
        exception = ReasoningError('Test message')
        assert str(exception) == 'Test message'


class TestExceptionChaining:
    """Tests for exception chaining (raise ... from ...)."""

    def test_vault_error_preserves_cause(self) -> None:
        """Verify exception chaining preserves __cause__."""
        try:
            try:
                raise ValueError('original error')
            except ValueError as e:
                raise VaultError('wrapped error') from e
        except VaultError as chained_exception:
            # Check that the original exception is preserved as the cause
            assert isinstance(chained_exception.__cause__, ValueError)
            assert str(chained_exception.__cause__) == 'original error'

    def test_transient_error_preserves_cause(self) -> None:
        """Verify TransientError preserves __cause__ when chained."""
        try:
            try:
                raise ConnectionError('original connection error')
            except ConnectionError as e:
                raise TransientError('wrapped error') from e
        except TransientError as chained_exception:
            # Check that the original exception is preserved as the cause
            assert isinstance(chained_exception.__cause__, ConnectionError)
            assert str(chained_exception.__cause__) == 'original connection error'

    def test_reasoning_error_preserves_cause(self) -> None:
        """Verify ReasoningError preserves __cause__ when chained."""
        try:
            try:
                raise RuntimeError('original runtime error')
            except RuntimeError as e:
                raise ReasoningError('wrapped error') from e
        except ReasoningError as chained_exception:
            # Check that the original exception is preserved as the cause
            assert isinstance(chained_exception.__cause__, RuntimeError)
            assert str(chained_exception.__cause__) == 'original runtime error'


class TestExceptionCatching:
    """Tests for catching exceptions by parent type."""

    def test_catch_all_with_ai_employee_error(self) -> None:
        """Verify all exceptions can be caught with AIEmployeeError."""
        # Test catching TransientError with AIEmployeeError
        try:
            raise TransientError('test')
        except AIEmployeeError:
            pass  # Should catch this

        # Test catching AuthenticationError with AIEmployeeError
        try:
            raise AuthenticationError('test')
        except AIEmployeeError:
            pass  # Should catch this

        # Test catching ConfigurationError with AIEmployeeError
        try:
            raise ConfigurationError('test')
        except AIEmployeeError:
            pass  # Should catch this

        # Test catching VaultError with AIEmployeeError
        try:
            raise VaultError('test')
        except AIEmployeeError:
            pass  # Should catch this

        # Test catching ActionError with AIEmployeeError
        try:
            raise ActionError('test')
        except AIEmployeeError:
            pass  # Should catch this

        # Test catching ReasoningError with AIEmployeeError
        try:
            raise ReasoningError('test')
        except AIEmployeeError:
            pass  # Should catch this

    def test_catch_dry_run_error_with_action_error(self) -> None:
        """Verify DryRunError can be caught with ActionError."""
        try:
            raise DryRunError('test')
        except ActionError:
            pass  # Should catch this since DryRunError inherits from ActionError
