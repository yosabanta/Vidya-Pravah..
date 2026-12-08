"""In-memory sliding-window rate limiter for auth and OTP endpoints."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from app.config import get_settings
from app.core.exceptions import RateLimitError


class SlidingWindowRateLimiter:
    """Thread-safe sliding window rate limiter keyed by client/action identifier."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, max_requests: int, window_seconds: int) -> None:
        """Record an attempt or raise RateLimitError if the window budget is exhausted."""
        settings = get_settings()
        if not settings.rate_limit_enabled:
            return

        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._events[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_requests:
                raise RateLimitError(
                    "Too many requests. Please wait before trying again."
                )
            bucket.append(now)

    def clear(self) -> None:
        """Reset all tracked windows (used in tests)."""
        with self._lock:
            self._events.clear()


rate_limiter = SlidingWindowRateLimiter()
