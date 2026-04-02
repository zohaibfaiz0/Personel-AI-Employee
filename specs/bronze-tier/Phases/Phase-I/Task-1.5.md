
```markdown
# Current Task: 1.5 — Retry Decorator

## Objective
Build an exponential backoff retry decorator for handling transient errors. This decorator will be used by watchers (Gmail, filesystem) and the Claude interface to automatically retry operations that fail due to temporary issues like network timeouts, rate limits, or service unavailability.

## Files to Create/Modify

### 1. Implementation File
**Path:** `src/ai_employee/utils/retry.py`
**Action:** Replace the placeholder content with full implementation

### 2. Test File
**Path:** `tests/unit/test_retry.py`
**Action:** Create new file

---

## Dependencies

```python
import logging
import random
import time
from collections.abc import Callable
from functools import wraps
from typing import Any, ParamSpec, TypeVar

from ai_employee.exceptions import TransientError
```

Reference file location: `specs/bronze-tier/breakdown/refs/exceptions.py`

---

## Retry Strategy Context

When a watcher encounters a network timeout or rate limit (HTTP 429), it should:
1. Wait a short time
2. Retry the operation
3. If it fails again, wait longer (exponential backoff)
4. Add randomness (jitter) to prevent thundering herd
5. Give up after max attempts and raise the original exception

Example: Gmail API rate limit
- Attempt 1: fails with 429
- Wait ~1 second (with jitter)
- Attempt 2: fails with 429
- Wait ~2 seconds (with jitter)
- Attempt 3: fails with 429
- Wait ~4 seconds (with jitter)
- Attempt 4: Give up, raise the exception

---

## Function to Implement

### with_retry

```python
def with_retry(
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    retryable_exceptions: tuple[type[Exception], ...] = (TransientError,),
) -> Callable[[Callable[P, T]], Callable[P, T]]:
    """Decorator that retries a function on specified exceptions with exponential backoff.

    Implements exponential backoff with jitter to handle transient failures
    gracefully. The delay between retries doubles each time, up to max_delay,
    with random jitter to prevent thundering herd problems.

    Delay formula: min(base_delay * (2 ** attempt), max_delay) * jitter
    Where jitter is a random value between 0.5 and 1.5

    Args:
        max_attempts: Maximum number of attempts including the first try.
            Defaults to 3 (1 initial + 2 retries).
        base_delay: Initial delay in seconds before first retry.
            Defaults to 1.0 second.
        max_delay: Maximum delay cap in seconds.
            Defaults to 60.0 seconds.
        retryable_exceptions: Tuple of exception types that should trigger retry.
            Defaults to (TransientError,).

    Returns:
        Decorator function that wraps the target function with retry logic.

    Raises:
        The original exception if all retry attempts fail.
        Non-retryable exceptions are raised immediately without retry.

    Example:
        >>> @with_retry(max_attempts=3, base_delay=1.0)
        ... def fetch_data():
        ...     # May raise TransientError on timeout
        ...     return api.get_data()

        >>> @with_retry(retryable_exceptions=(TimeoutError, ConnectionError))
        ... def connect():
        ...     return socket.connect()
    """
```

**Behavior:**

1. **First attempt:** Call the function immediately
2. **On retryable exception:**
   - If attempts remaining: calculate delay, sleep, retry
   - If no attempts remaining: raise the original exception
3. **On non-retryable exception:** Raise immediately (no retry)
4. **On success:** Return the result

**Delay Calculation:**
```python
# For attempt number n (0-indexed after first try):
raw_delay = base_delay * (2 ** attempt_number)
capped_delay = min(raw_delay, max_delay)
jittered_delay = capped_delay * (0.5 + random.random())  # 0.5 to 1.5 multiplier
```

**Logging:**
- Log each retry attempt at WARNING level
- Include: function name, attempt number, max attempts, delay, exception message

**Exception Chaining:**
- When re-raising after max attempts, preserve the original exception
- The final raised exception should have full traceback

---

## Module Structure

```python
"""Retry decorator with exponential backoff for transient error handling.

This module provides a decorator for automatically retrying functions
that may fail due to transient errors such as network timeouts,
rate limits, or temporary service unavailability.

The retry strategy uses exponential backoff with jitter:
- Delay doubles after each failed attempt
- Random jitter prevents thundering herd problems
- Maximum delay cap prevents excessive waits

Example:
    >>> from ai_employee.utils.retry import with_retry
    >>> from ai_employee.exceptions import TransientError
    >>>
    >>> @with_retry(max_attempts=3, base_delay=1.0)
    ... def unreliable_operation():
    ...     # May fail transiently
    ...     return external_api.call()

Typical Usage:
    - Gmail API calls (rate limits, network issues)
    - Claude Code subprocess calls (timeouts)
    - Any external service interaction
"""

import logging
import random
import time
from collections.abc import Callable
from functools import wraps
from typing import Any, ParamSpec, TypeVar

from ai_employee.exceptions import TransientError

logger = logging.getLogger(__name__)

# Type variables for generic decorator typing
P = ParamSpec('P')
T = TypeVar('T')


def with_retry(
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    retryable_exceptions: tuple[type[Exception], ...] = (TransientError,),
) -> Callable[[Callable[P, T]], Callable[P, T]]:
    """..."""
    
    def decorator(func: Callable[P, T]) -> Callable[P, T]:
        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            last_exception: Exception | None = None
            
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except retryable_exceptions as e:
                    last_exception = e
                    
                    if attempt + 1 >= max_attempts:
                        # No more retries, raise the exception
                        logger.error(
                            'Function %s failed after %d attempts: %s',
                            func.__name__,
                            max_attempts,
                            e,
                        )
                        raise
                    
                    # Calculate delay with exponential backoff and jitter
                    delay = _calculate_delay(attempt, base_delay, max_delay)
                    
                    logger.warning(
                        'Function %s failed (attempt %d/%d), retrying in %.2fs: %s',
                        func.__name__,
                        attempt + 1,
                        max_attempts,
                        delay,
                        e,
                    )
                    
                    time.sleep(delay)
            
            # This should never be reached, but satisfies type checker
            if last_exception is not None:
                raise last_exception
            raise RuntimeError('Retry logic error: no attempts made')
        
        return wrapper
    
    return decorator


def _calculate_delay(attempt: int, base_delay: float, max_delay: float) -> float:
    """Calculate delay with exponential backoff and jitter.

    Args:
        attempt: Zero-indexed attempt number (0 for first retry).
        base_delay: Base delay in seconds.
        max_delay: Maximum delay cap in seconds.

    Returns:
        Delay in seconds with jitter applied.
    """
    # Exponential backoff: base_delay * 2^attempt
    raw_delay = base_delay * (2 ** attempt)
    
    # Cap at max_delay
    capped_delay = min(raw_delay, max_delay)
    
    # Add jitter: multiply by random value between 0.5 and 1.5
    jitter = 0.5 + random.random()
    
    return capped_delay * jitter
```

---

## Tests to Implement

### tests/unit/test_retry.py

```python
"""Tests for retry decorator module."""

import time
from unittest.mock import MagicMock, patch

import pytest

from ai_employee.exceptions import TransientError
from ai_employee.utils.retry import with_retry, _calculate_delay
```

### Test Classes and Methods

```python
class TestWithRetrySuccess:
    """Tests for successful execution scenarios."""

    def test_succeeds_on_first_attempt(self) -> None:
        """Test that successful function returns immediately without retry."""

    def test_succeeds_on_second_attempt(self) -> None:
        """Test that function succeeds after one retry."""

    def test_succeeds_on_last_attempt(self) -> None:
        """Test that function succeeds on final allowed attempt."""

    def test_returns_correct_value(self) -> None:
        """Test that return value is preserved through retry logic."""

    def test_preserves_function_metadata(self) -> None:
        """Test that @wraps preserves function name and docstring."""


class TestWithRetryFailure:
    """Tests for failure and exception scenarios."""

    def test_raises_after_max_attempts(self) -> None:
        """Test that exception is raised after all attempts exhausted."""

    def test_raises_original_exception_type(self) -> None:
        """Test that the original exception type is preserved."""

    def test_non_retryable_exception_raises_immediately(self) -> None:
        """Test that non-retryable exceptions are not retried."""

    def test_custom_retryable_exceptions(self) -> None:
        """Test retry with custom exception types."""

    def test_multiple_retryable_exceptions(self) -> None:
        """Test retry with multiple exception types in tuple."""


class TestWithRetryTiming:
    """Tests for delay and timing behavior."""

    def test_delay_increases_exponentially(self) -> None:
        """Test that delay doubles with each attempt."""

    def test_delay_capped_at_max_delay(self) -> None:
        """Test that delay never exceeds max_delay."""

    def test_jitter_applied_to_delay(self) -> None:
        """Test that jitter randomizes the delay."""

    def test_custom_base_delay(self) -> None:
        """Test that custom base_delay is respected."""

    def test_custom_max_delay(self) -> None:
        """Test that custom max_delay caps the delay."""

    def test_no_delay_on_success(self) -> None:
        """Test that no delay occurs when function succeeds."""


class TestWithRetryLogging:
    """Tests for logging behavior."""

    def test_logs_retry_attempt(self) -> None:
        """Test that retry attempts are logged at WARNING level."""

    def test_logs_final_failure(self) -> None:
        """Test that final failure is logged at ERROR level."""

    def test_no_logging_on_success(self) -> None:
        """Test that successful calls don't produce warning/error logs."""

    def test_log_includes_function_name(self) -> None:
        """Test that log messages include the function name."""

    def test_log_includes_attempt_count(self) -> None:
        """Test that log messages include attempt number."""


class TestWithRetryConfiguration:
    """Tests for configuration parameters."""

    def test_default_max_attempts_is_three(self) -> None:
        """Test that default max_attempts is 3."""

    def test_default_base_delay_is_one(self) -> None:
        """Test that default base_delay is 1.0 second."""

    def test_default_max_delay_is_sixty(self) -> None:
        """Test that default max_delay is 60.0 seconds."""

    def test_default_retryable_is_transient_error(self) -> None:
        """Test that default retryable exception is TransientError."""

    def test_max_attempts_one_means_no_retry(self) -> None:
        """Test that max_attempts=1 means no retries."""


class TestCalculateDelay:
    """Tests for _calculate_delay helper function."""

    def test_first_retry_uses_base_delay(self) -> None:
        """Test that first retry (attempt=0) uses approximately base_delay."""

    def test_exponential_growth(self) -> None:
        """Test that delay grows exponentially: 1, 2, 4, 8, ..."""

    def test_respects_max_delay_cap(self) -> None:
        """Test that delay is capped at max_delay."""

    def test_jitter_range(self) -> None:
        """Test that jitter keeps delay between 0.5x and 1.5x base."""


class TestWithRetryEdgeCases:
    """Tests for edge cases and special scenarios."""

    def test_works_with_args_and_kwargs(self) -> None:
        """Test that decorated function receives args and kwargs correctly."""

    def test_works_with_method(self) -> None:
        """Test that decorator works on class methods."""

    def test_exception_in_retryable_check(self) -> None:
        """Test handling when exception doesn't match retryable types."""

    def test_zero_max_attempts_raises(self) -> None:
        """Test behavior with max_attempts=0 (should raise or handle gracefully)."""
```

---

## Important Testing Notes

### Mocking time.sleep

To avoid actual delays in tests, mock `time.sleep`:

```python
@patch('ai_employee.utils.retry.time.sleep')
def test_delay_increases_exponentially(self, mock_sleep: MagicMock) -> None:
    """Test that delay doubles with each attempt."""
    call_count = 0
    
    @with_retry(max_attempts=4, base_delay=1.0)
    def failing_func() -> None:
        nonlocal call_count
        call_count += 1
        raise TransientError('fail')
    
    with pytest.raises(TransientError):
        failing_func()
    
    # Should have slept 3 times (between 4 attempts)
    assert mock_sleep.call_count == 3
    
    # Verify delays increase (accounting for jitter)
    delays = [call.args[0] for call in mock_sleep.call_args_list]
    # First delay should be around 1.0 (0.5 to 1.5 with jitter)
    # Second delay should be around 2.0 (1.0 to 3.0 with jitter)
    # Third delay should be around 4.0 (2.0 to 6.0 with jitter)
    assert 0.4 < delays[0] < 1.6  # ~1.0 with jitter
    assert 0.8 < delays[1] < 3.2  # ~2.0 with jitter
    assert 1.6 < delays[2] < 6.4  # ~4.0 with jitter
```

### Mocking random for deterministic tests

For tests that need deterministic jitter:

```python
@patch('ai_employee.utils.retry.random.random', return_value=0.5)
@patch('ai_employee.utils.retry.time.sleep')
def test_jitter_calculation(self, mock_sleep: MagicMock, mock_random: MagicMock) -> None:
    """Test jitter with fixed random value."""
    # With random() = 0.5, jitter = 0.5 + 0.5 = 1.0 (no jitter effect)
    ...
```

### Testing logging

```python
def test_logs_retry_attempt(self, caplog: pytest.LogCaptureFixture) -> None:
    """Test that retry attempts are logged."""
    import logging
    
    caplog.set_level(logging.WARNING)
    
    call_count = 0
    
    @with_retry(max_attempts=2)
    def failing_func() -> None:
        nonlocal call_count
        call_count += 1
        raise TransientError('test error')
    
    with patch('ai_employee.utils.retry.time.sleep'):
        with pytest.raises(TransientError):
            failing_func()
    
    # Check warning log was emitted
    assert 'retrying' in caplog.text.lower()
    assert 'failing_func' in caplog.text
```

---

## Completion Checklist

- [ ] `src/ai_employee/utils/retry.py` has module-level docstring
- [ ] `with_retry` decorator implemented with full logic
- [ ] `_calculate_delay` helper function implemented
- [ ] Type hints use `ParamSpec` and `TypeVar` for proper generic typing
- [ ] All functions have Google-style docstrings with Args, Returns, Raises, Example
- [ ] Uses `@wraps(func)` to preserve function metadata
- [ ] Logging at WARNING for retries, ERROR for final failure
- [ ] Uses `logger = logging.getLogger(__name__)` (not print)
- [ ] Imports from `ai_employee.exceptions` work correctly
- [ ] Jitter implemented: `delay * (0.5 + random.random())`
- [ ] `tests/unit/test_retry.py` created with module docstring
- [ ] All test methods have docstrings
- [ ] Tests mock `time.sleep` to avoid real delays
- [ ] Tests verify exponential backoff behavior
- [ ] Tests verify jitter is applied
- [ ] Tests verify logging behavior
- [ ] Tests verify non-retryable exceptions raise immediately
- [ ] All tests pass: `uv run pytest tests/unit/test_retry.py -v`
- [ ] Linting passes: `uv run ruff check src/ai_employee/utils/retry.py tests/unit/test_retry.py`
- [ ] Type checking passes: `uv run pyright src/ai_employee/utils/retry.py`
- [ ] No print() statements
- [ ] No bare except: clauses
- [ ] Single quotes used throughout
- [ ] Git commit: `feat(retry): exponential backoff retry decorator`
```

