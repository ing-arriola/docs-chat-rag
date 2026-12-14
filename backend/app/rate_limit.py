"""Small in-memory sliding window limiter.

One Hugging Face Space replica is a single process, so a process-local
window is enough to blunt accidental loops and casual abuse.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(
        self,
        key: str,
        *,
        limit: int,
        window_seconds: float,
        now: float | None = None,
    ) -> bool:
        current = time.monotonic() if now is None else now
        cutoff = current - window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                return False
            bucket.append(current)
            return True


IP_LIMIT = 60
IP_WINDOW_SECONDS = 60
CHAT_LIMIT = 20
UPLOAD_LIMIT = 8

ip_limiter = SlidingWindowLimiter()
route_limiter = SlidingWindowLimiter()
