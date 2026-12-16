"""Small in-process fixed-window rate limiter.

Suitable for a single-process demonstration or pilot deployment. For a
multi-worker production deployment replace with a shared store such as Redis.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class SlidingWindowLimiter:
    def __init__(self, max_events: int, window_seconds: int) -> None:
        self.max_events = max_events
        self.window_seconds = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._events[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= self.max_events:
                retry = max(1, int(self.window_seconds - (now - q[0])) + 1)
                return False, retry
            q.append(now)
            # Opportunistic cleanup of stale keys to bound memory.
            if len(self._events) > 5000:
                for k in [k for k, v in self._events.items() if not v or v[-1] <= cutoff]:
                    self._events.pop(k, None)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._events.clear()
