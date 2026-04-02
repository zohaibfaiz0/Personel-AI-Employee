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
from typing import ParamSpec, TypeVar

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

    def decorator(func: Callable[P, T]) -> Callable[P, T]:
        """Decorator that wraps the function with retry logic."""

        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            """Wrapper function that implements retry logic with exponential backoff."""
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
    raw_delay = base_delay * (2**attempt)

    # Cap at max_delay
    capped_delay = min(raw_delay, max_delay)

    # Add jitter: multiply by random value between 0.5 and 1.5
    jitter = 0.5 + random.random()

    return capped_delay * jitter
