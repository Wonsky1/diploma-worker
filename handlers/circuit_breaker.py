from collections import deque
from datetime import datetime
from typing import Optional, List, Type

from logger.logger_config import logger
from core.config import settings


class CircuitBreakerState:
    CLOSED = "CLOSED"
    OPEN = "OPEN"


class CircuitBreaker:
    def __init__(
        self,
        threshold: int = settings.CIRCUIT_BREAKER_ERRORS_THRESHOLD,
        time_window: int = settings.CIRCUIT_BREAKER_TIME_WINDOW,
        cooldown_period: int = settings.CIRCUIT_BREAKER_COOLDOWN_PERIOD,
        rate_limit_cooldown: int = settings.CIRCUIT_BREAKER_COOLDOWN_PERIOD,
        exception_types: Optional[List[Type[Exception]]] = None,
        error_patterns: Optional[List[str]] = None,
    ):
        """
        Initialize a circuit breaker.

        Args:
            threshold: Number of failures that will open the circuit
            time_window: Time window in seconds to count failures
            cooldown_period: Time in seconds the circuit stays open
            rate_limit_cooldown: Special cooldown period for rate limit errors
            exception_types: List of exception types that should trigger the circuit breaker
            error_patterns: List of string patterns to detect in error messages
        """
        self.threshold = threshold
        self.time_window = time_window
        self.cooldown_period = cooldown_period
        self.rate_limit_cooldown = rate_limit_cooldown
        self.failure_timestamps = deque(maxlen=threshold)
        self.state = CircuitBreakerState.CLOSED
        self.opened_at = None
        self.current_cooldown = cooldown_period
        self.exception_types = exception_types or []
        self.error_patterns = error_patterns or [
            "429",
            "Quota exceeded",
            "Too Many Requests",
        ]

        logger.info(
            f"Circuit breaker initialized with threshold={threshold}, "
            f"time_window={time_window}s, cooldown_period={cooldown_period}s"
        )

    def record_failure(self, error: Optional[Exception] = None) -> None:
        """
        Record a failure and check if circuit should open.

        Args:
            error: The exception that occurred
        """
        now = datetime.now()

        self.failure_timestamps.append(now)

        if len(self.failure_timestamps) >= self.threshold:
            oldest_failure = self.failure_timestamps[0]
            if (now - oldest_failure).total_seconds() <= self.time_window:
                logger.warning(
                    f"Circuit breaker threshold reached: "
                    f"{len(self.failure_timestamps)} failures in {self.time_window} seconds"
                )
                self._open_circuit(cooldown=self.cooldown_period)

    def _open_circuit(self, cooldown: int) -> None:
        """
        Open the circuit with specified cooldown period.

        Args:
            cooldown: The cooldown period in seconds
        """
        if self.state != CircuitBreakerState.OPEN:
            logger.error(
                f"Circuit breaker opened - " f"blocking requests for {cooldown} seconds"
            )
            self.state = CircuitBreakerState.OPEN
            self.opened_at = datetime.now()
            self.current_cooldown = cooldown

    def should_allow_request(self) -> bool:
        """
        Check if request should be allowed through.

        Returns:
            bool: True if the request should be allowed, False otherwise
        """
        if self.state == CircuitBreakerState.CLOSED:
            return True

        # Check if cooldown period has passed
        if (datetime.now() - self.opened_at).total_seconds() >= self.current_cooldown:
            logger.info(f"Circuit breaker cooldown period elapsed - closing circuit")
            self._close_circuit()
            return True

        return False

    def _close_circuit(self) -> None:
        """Close the circuit and reset failure tracking."""
        self.state = CircuitBreakerState.CLOSED
        self.opened_at = None
        self.failure_timestamps.clear()

    def get_state(self) -> str:
        """Get the current state of the circuit breaker."""
        return self.state
