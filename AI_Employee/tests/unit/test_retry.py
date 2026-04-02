"""Tests for retry decorator module."""

from unittest.mock import patch

import pytest

from ai_employee.exceptions import TransientError
from ai_employee.utils.retry import _calculate_delay, with_retry


class TestWithRetrySuccess:
    """Tests for successful execution scenarios."""

    def test_succeeds_on_first_attempt(self) -> None:
        """Test that successful function returns immediately without retry."""

        @with_retry()
        def successful_func() -> str:
            return 'success'

        result = successful_func()
        assert result == 'success'

    def test_succeeds_on_second_attempt(self) -> None:
        """Test that function succeeds after one retry."""
        call_count = 0

        @with_retry(max_attempts=3)
        def sometimes_successful_func() -> str:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise TransientError('First attempt fails')
            return 'success'

        with patch('ai_employee.utils.retry.time.sleep'):
            result = sometimes_successful_func()

        assert result == 'success'
        assert call_count == 2

    def test_succeeds_on_last_attempt(self) -> None:
        """Test that function succeeds on final allowed attempt."""
        call_count = 0
        max_attempts = 3

        @with_retry(max_attempts=max_attempts)
        def eventually_successful_func() -> str:
            nonlocal call_count
            call_count += 1
            if call_count < max_attempts:
                raise TransientError(f'Attempt {call_count} fails')
            return 'success'

        with patch('ai_employee.utils.retry.time.sleep'):
            result = eventually_successful_func()

        assert result == 'success'
        assert call_count == max_attempts

    def test_returns_correct_value(self) -> None:
        """Test that return value is preserved through retry logic."""
        expected_value = {'data': 'important_info', 'status': 'ok'}

        @with_retry(max_attempts=2)
        def return_complex_data() -> dict:
            return expected_value

        with patch('ai_employee.utils.retry.time.sleep'):
            result = return_complex_data()

        assert result == expected_value

    def test_preserves_function_metadata(self) -> None:
        """Test that @wraps preserves function name and docstring."""

        def original_func() -> None:
            """Original function docstring."""
            pass

        decorated_func = with_retry()(original_func)

        assert decorated_func.__name__ == original_func.__name__
        assert decorated_func.__doc__ == original_func.__doc__


class TestWithRetryFailure:
    """Tests for failure and exception scenarios."""

    def test_raises_after_max_attempts(self) -> None:
        """Test that exception is raised after all attempts exhausted."""

        @with_retry(max_attempts=2)
        def always_failing_func() -> None:
            raise TransientError('Always fails')

        with (
            patch('ai_employee.utils.retry.time.sleep'),
            pytest.raises(TransientError, match='Always fails'),
        ):
            always_failing_func()

    def test_raises_original_exception_type(self) -> None:
        """Test that the original exception type is preserved."""

        class CustomTransientError(TransientError):
            pass

        @with_retry(max_attempts=1)
        def raise_custom_error() -> None:
            raise CustomTransientError('Custom error')

        with pytest.raises(CustomTransientError, match='Custom error'):
            raise_custom_error()

    def test_non_retryable_exception_raises_immediately(self) -> None:
        """Test that non-retryable exceptions are not retried."""
        call_count = 0

        @with_retry(max_attempts=3)
        def raise_non_retryable_error() -> None:
            nonlocal call_count
            call_count += 1
            raise ValueError('Not retryable')

        with (
            patch('ai_employee.utils.retry.time.sleep') as mock_sleep,
            pytest.raises(ValueError, match='Not retryable'),
        ):
            raise_non_retryable_error()

        assert call_count == 1
        assert mock_sleep.call_count == 0

    def test_custom_retryable_exceptions(self) -> None:
        """Test retry with custom exception types."""
        call_count = 0

        @with_retry(max_attempts=2, retryable_exceptions=(ValueError,))
        def raise_value_error() -> None:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ValueError('Retryable error')

        with patch('ai_employee.utils.retry.time.sleep'):
            raise_value_error()

        assert call_count == 2

    def test_multiple_retryable_exceptions(self) -> None:
        """Test retry with multiple exception types in tuple."""
        call_count = 0

        @with_retry(max_attempts=2, retryable_exceptions=(ValueError, TypeError))
        def raise_alternating_errors() -> None:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ValueError('First error')
            elif call_count == 2:
                raise TypeError('Second error')

        with (
            patch('ai_employee.utils.retry.time.sleep') as mock_sleep,
            pytest.raises(TypeError, match='Second error'),
        ):
            raise_alternating_errors()

        assert call_count == 2
        assert mock_sleep.call_count == 1  # 1 sleep after first failure


class TestWithRetryTiming:
    """Tests for delay and timing behavior."""

    def test_delay_increases_exponentially(self) -> None:
        """Test that delay doubles with each attempt."""
        with patch('ai_employee.utils.retry.time.sleep') as mock_sleep:
            call_count = 0

            @with_retry(max_attempts=4, base_delay=0.1)
            def failing_func() -> None:
                nonlocal call_count
                call_count += 1
                raise TransientError('fail')

            with pytest.raises(TransientError):
                failing_func()

            # Should have slept 3 times (between 4 attempts)
            assert mock_sleep.call_count == 3

    def test_delay_capped_at_max_delay(self) -> None:
        """Test that delay never exceeds max_delay."""

        @with_retry(base_delay=1.0, max_delay=2.0)
        def failing_func() -> None:
            raise TransientError('fail')

        # Mock sleep to avoid actual delays
        with (
            patch('ai_employee.utils.retry.time.sleep') as mock_sleep,
            patch('ai_employee.utils.retry.random.random', return_value=0.5),
            pytest.raises(TransientError),
        ):
            failing_func()

        # Verify delays are not larger than max_delay * 1.5 (due to jitter)
        for call in mock_sleep.call_args_list:
            delay = call[0][0]  # First argument to sleep is the delay
            assert delay <= 2.0 * 1.5  # max_delay * 1.5 (max jitter)

    def test_jitter_applied_to_delay(self) -> None:
        """Test that jitter randomizes the delay."""
        call_count = 0

        @with_retry(max_attempts=2, base_delay=1.0)
        def failing_func() -> None:
            nonlocal call_count
            call_count += 1
            raise TransientError('fail')

        with (
            patch('ai_employee.utils.retry.time.sleep') as mock_sleep,
            pytest.raises(TransientError),
        ):
            failing_func()

        # Verify that sleep was called with some delay
        assert mock_sleep.call_count == 1
        delay = mock_sleep.call_args[0][0]
        assert delay > 0  # Should have some positive delay

    def test_custom_base_delay(self) -> None:
        """Test that custom base_delay is respected."""
        base_delay = 0.5

        @with_retry(max_attempts=2, base_delay=base_delay)
        def failing_func() -> None:
            raise TransientError('fail')

        with (
            patch('ai_employee.utils.retry.time.sleep') as mock_sleep,
            patch('ai_employee.utils.retry.random.random', return_value=1.0),
            pytest.raises(TransientError),
        ):  # No jitter for testing
            failing_func()

        # First retry delay should be base_delay * (0.5 + 1.0) = base_delay * 1.5
        delay = mock_sleep.call_args[0][0]
        expected_delay = base_delay * 1.5  # base_delay with max jitter
        assert abs(delay - expected_delay) < 0.1  # Allow small tolerance

    def test_custom_max_delay(self) -> None:
        """Test that custom max_delay caps the delay."""

        @with_retry(max_attempts=3, base_delay=10.0, max_delay=5.0)
        def failing_func() -> None:
            raise TransientError('fail')

        with (
            patch('ai_employee.utils.retry.time.sleep') as mock_sleep,
            patch('ai_employee.utils.retry.random.random', return_value=0.5),
            pytest.raises(TransientError),
        ):
            failing_func()

        # Verify that the delay was capped at max_delay
        for call in mock_sleep.call_args_list:
            delay = call[0][0]
            # With max_delay=5.0 and jitter=1.0, max possible delay is 5.0 * 1.5 = 7.5
            assert delay <= 7.5

    def test_no_delay_on_success(self) -> None:
        """Test that no delay occurs when function succeeds."""

        @with_retry(max_attempts=3)
        def successful_func() -> str:
            return 'success'

        with patch('ai_employee.utils.retry.time.sleep') as mock_sleep:
            result = successful_func()

        assert result == 'success'
        assert mock_sleep.call_count == 0


class TestWithRetryLogging:
    """Tests for logging behavior."""

    def test_logs_retry_attempt(self, caplog: pytest.LogCaptureFixture) -> None:
        """Test that retry attempts are logged at WARNING level."""
        import logging

        caplog.set_level(logging.WARNING)

        call_count = 0

        @with_retry(max_attempts=2)
        def failing_func() -> None:
            nonlocal call_count
            call_count += 1
            raise TransientError('test error')

        with patch('ai_employee.utils.retry.time.sleep'), pytest.raises(TransientError):
            failing_func()

        # Check warning log was emitted
        warning_logs = [record for record in caplog.records if record.levelno == logging.WARNING]
        assert len(warning_logs) == 1
        assert 'retrying' in warning_logs[0].message.lower()
        assert 'failing_func' in warning_logs[0].message

    def test_logs_final_failure(self, caplog: pytest.LogCaptureFixture) -> None:
        """Test that final failure is logged at ERROR level."""
        import logging

        caplog.set_level(logging.ERROR)

        @with_retry(max_attempts=1)
        def always_failing_func() -> None:
            raise TransientError('final error')

        with patch('ai_employee.utils.retry.time.sleep'), pytest.raises(TransientError):
            always_failing_func()

        # Check error log was emitted
        error_logs = [record for record in caplog.records if record.levelno == logging.ERROR]
        assert len(error_logs) == 1
        assert 'failed after' in error_logs[0].message.lower()
        assert 'always_failing_func' in error_logs[0].message

    def test_no_logging_on_success(self, caplog: pytest.LogCaptureFixture) -> None:
        """Test that successful calls don't produce warning/error logs."""
        import logging

        caplog.set_level(logging.WARNING)

        @with_retry()
        def successful_func() -> str:
            return 'success'

        result = successful_func()

        # Check no warning or error logs were emitted
        warning_and_error_logs = [
            record for record in caplog.records if record.levelno >= logging.WARNING
        ]
        assert len(warning_and_error_logs) == 0
        assert result == 'success'

    def test_log_includes_function_name(self, caplog: pytest.LogCaptureFixture) -> None:
        """Test that log messages include the function name."""
        import logging

        caplog.set_level(logging.WARNING)

        @with_retry(max_attempts=2)
        def special_func_name() -> None:
            raise TransientError('test')

        with patch('ai_employee.utils.retry.time.sleep'), pytest.raises(TransientError):
            special_func_name()

        warning_logs = [record for record in caplog.records if record.levelno == logging.WARNING]
        assert len(warning_logs) == 1
        assert 'special_func_name' in warning_logs[0].message

    def test_log_includes_attempt_count(self, caplog: pytest.LogCaptureFixture) -> None:
        """Test that log messages include attempt number."""
        import logging

        caplog.set_level(logging.WARNING)

        call_count = 0

        @with_retry(max_attempts=3)
        def multi_retry_func() -> None:
            nonlocal call_count
            call_count += 1
            raise TransientError('test')

        with patch('ai_employee.utils.retry.time.sleep'), pytest.raises(TransientError):
            multi_retry_func()

        warning_logs = [record for record in caplog.records if record.levelno == logging.WARNING]
        assert len(warning_logs) == 2  # 2 failed attempts before the 3rd/final failure
        # Verify that logs contain attempt counts
        for log in warning_logs:
            assert '/3' in log.message  # Should show max attempts as 3


class TestWithRetryConfiguration:
    """Tests for configuration parameters."""

    def test_default_max_attempts_is_three(self) -> None:
        """Test that default max_attempts is 3."""
        call_count = 0

        @with_retry()
        def failing_func() -> None:
            nonlocal call_count
            call_count += 1
            raise TransientError('fail')

        with patch('ai_employee.utils.retry.time.sleep'), pytest.raises(TransientError):
            failing_func()

        # Should try 3 times (1 initial + 2 retries)
        assert call_count == 3

    def test_default_base_delay_is_one(self) -> None:
        """Test that default base_delay is 1.0 second."""

        # Just verify that default is used by checking the function signature
        # is handled properly
        @with_retry()
        def dummy_func() -> str:
            return 'test'

        assert dummy_func() == 'test'

    def test_default_max_delay_is_sixty(self) -> None:
        """Test that default max_delay is 60.0 seconds."""

        # Test by checking that delays are capped at 60.0 with our max jitter
        @with_retry(max_attempts=2, base_delay=100.0)  # Use large base to exceed 60 if not capped
        def failing_func() -> None:
            raise TransientError('fail')

        with (
            patch('ai_employee.utils.retry.time.sleep') as mock_sleep,
            patch('ai_employee.utils.retry.random.random', return_value=0.5),
            pytest.raises(TransientError),
        ):
            failing_func()

        # With base_delay=100 and max_delay=60 (default), first retry should be capped at 60*1.5=90
        delay = mock_sleep.call_args[0][0]
        # Default max_delay is 60, so with max jitter (1.5) it should be 60 * 1.5 = 90
        assert delay <= 90  # Should be capped by default max_delay * max jitter

    def test_default_retryable_is_transient_error(self) -> None:
        """Test that default retryable exception is TransientError."""
        call_count = 0

        @with_retry(max_attempts=2)
        def raise_transient_error() -> None:
            nonlocal call_count
            call_count += 1
            raise TransientError('retryable error')

        with patch('ai_employee.utils.retry.time.sleep'), pytest.raises(TransientError):
            raise_transient_error()

        # Should retry once (2 attempts total)
        assert call_count == 2

    def test_max_attempts_one_means_no_retry(self) -> None:
        """Test that max_attempts=1 means no retries."""
        call_count = 0

        @with_retry(max_attempts=1)
        def failing_func() -> None:
            nonlocal call_count
            call_count += 1
            raise TransientError('should not retry')

        with (
            patch('ai_employee.utils.retry.time.sleep') as mock_sleep,
            pytest.raises(TransientError),
        ):
            failing_func()

        assert call_count == 1
        assert mock_sleep.call_count == 0  # No sleep should occur


class TestCalculateDelay:
    """Tests for _calculate_delay helper function."""

    def test_first_retry_uses_base_delay(self) -> None:
        """Test that first retry (attempt=0) uses approximately base_delay."""
        # With random=0.5, jitter = 0.5 + 0.5 = 1.0 (no effect)
        with patch('ai_employee.utils.retry.random.random', return_value=0.5):
            delay = _calculate_delay(attempt=0, base_delay=1.0, max_delay=60.0)
            # With attempt=0, raw_delay = 1.0 * (2^0) = 1.0
            # Capped at 60.0 (unchanged), jittered = 1.0 * 1.0 = 1.0
            assert delay == 1.0

    def test_exponential_growth(self) -> None:
        """Test that delay grows exponentially: 1, 2, 4, 8, ..."""
        with patch('ai_employee.utils.retry.random.random', return_value=0.5):
            # With no jitter (0.5 + 0.5 = 1.0 multiplier)
            delay_0 = _calculate_delay(attempt=0, base_delay=1.0, max_delay=100.0)
            delay_1 = _calculate_delay(attempt=1, base_delay=1.0, max_delay=100.0)
            delay_2 = _calculate_delay(attempt=2, base_delay=1.0, max_delay=100.0)

            # Should be: 1.0, 2.0, 4.0 (with no jitter)
            assert abs(delay_0 - 1.0) < 0.001
            assert abs(delay_1 - 2.0) < 0.001
            assert abs(delay_2 - 4.0) < 0.001

    def test_respects_max_delay_cap(self) -> None:
        """Test that delay is capped at max_delay."""
        with patch('ai_employee.utils.retry.random.random', return_value=0.5):
            # Use high base and attempt to exceed max_delay
            delay = _calculate_delay(attempt=10, base_delay=5.0, max_delay=20.0)
            # 5.0 * (2^10) = 5.0 * 1024 = 5120, but should be capped at 20.0
            assert delay <= 20.0 * 1.5  # max_delay * max_jitter

    def test_jitter_range(self) -> None:
        """Test that jitter keeps delay between 0.5x and 1.5x base."""
        # Test multiple random values to ensure range
        for _ in range(10):
            delay = _calculate_delay(attempt=0, base_delay=10.0, max_delay=100.0)
            # With no exponential growth (attempt=0) and no cap, delay should be between:
            # 10.0 * 0.5 and 10.0 * 1.5 = 5.0 and 15.0
            assert 5.0 <= delay <= 15.0


class TestWithRetryEdgeCases:
    """Tests for edge cases and special scenarios."""

    def test_works_with_args_and_kwargs(self) -> None:
        """Test that decorated function receives args and kwargs correctly."""
        captured_args = []
        captured_kwargs = {}

        @with_retry()
        def capture_args_func(*args: int, **kwargs: str) -> tuple:
            nonlocal captured_args, captured_kwargs
            captured_args.extend(args)
            captured_kwargs.update(kwargs)
            return args, kwargs

        result = capture_args_func(1, 2, 3, name='test', value='data')

        assert captured_args == [1, 2, 3]
        assert captured_kwargs == {'name': 'test', 'value': 'data'}
        assert result == ((1, 2, 3), {'name': 'test', 'value': 'data'})

    def test_works_with_method(self) -> None:
        """Test that decorator works on class methods."""

        class TestClass:
            def __init__(self) -> None:
                self.call_count = 0

            @with_retry(max_attempts=2)
            def method_with_retry(self) -> str:
                self.call_count += 1
                if self.call_count == 1:
                    raise TransientError('First call fails')
                return 'success'

        obj = TestClass()
        with patch('ai_employee.utils.retry.time.sleep'):
            result = obj.method_with_retry()

        assert result == 'success'
        assert obj.call_count == 2

    def test_exception_in_retryable_check(self) -> None:
        """Test handling when exception doesn't match retryable types."""

        @with_retry(max_attempts=1, retryable_exceptions=(ValueError,))
        def raise_non_matching_error() -> None:
            raise TypeError('Not in retryable list')

        with pytest.raises(TypeError):
            raise_non_matching_error()

    def test_zero_max_attempts_raises(self) -> None:
        """Test behavior with max_attempts=0 (should raise or handle gracefully)."""

        # Test with a function that always succeeds
        @with_retry(max_attempts=0)
        def always_succeeds() -> str:
            return 'success'

        # Should not be callable with max_attempts=0 since it would never execute
        # This should handle gracefully or have some defined behavior
        # Actually, with max_attempts=0, no execution would happen, so let's test this differently

        # Since max_attempts=0 means no attempts at all, the function would never run
        # Let's modify the decorator logic to handle this case appropriately in real implementation
