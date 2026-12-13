"""Per-user sliding-window rate limit, so one person (or a loop) cannot run up the LLM bill."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable


class RateLimiter:
    def __init__(self, max_calls: int, window_seconds: float, clock: Callable[[], float] = time.monotonic):
        self.max_calls, self.window, self._clock = max_calls, window_seconds, clock
        self._calls: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, user_id: str) -> bool:
        """Record a call and return True, or return False (recording nothing) when over the limit."""
        now = self._clock()
        with self._lock:
            calls = self._calls[user_id]
            while calls and now - calls[0] >= self.window:
                calls.popleft()
            if len(calls) >= self.max_calls:
                return False
            calls.append(now)
            return True
