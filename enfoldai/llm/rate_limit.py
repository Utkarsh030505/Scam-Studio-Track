"""Token-bucket rate limiter to stay safely under 15 RPM."""

from __future__ import annotations

import threading
import time
from typing import Callable


class TokenBucketRateLimiter:
    """Thread-safe token bucket allowing `rpm` requests per 60 seconds."""

    def __init__(
        self,
        rpm: int = 12,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        if rpm <= 0:
            raise ValueError("rpm must be positive")
        self.capacity = float(rpm)
        self.tokens = float(rpm)
        self.refill_per_sec = float(rpm) / 60.0
        self._clock = clock
        self._sleep = sleeper
        self._last_refill = clock()
        self._lock = threading.Lock()

    def acquire(self) -> float:
        """Consume one token, sleeping if necessary. Returns seconds waited."""
        waited = 0.0
        while True:
            with self._lock:
                now = self._clock()
                elapsed = max(0.0, now - self._last_refill)
                self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_per_sec)
                self._last_refill = now
                if self.tokens >= 1.0:
                    self.tokens -= 1.0
                    return waited
                deficit = 1.0 - self.tokens
                delay = deficit / self.refill_per_sec
            self._sleep(delay)
            waited += delay
