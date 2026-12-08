"""Cache con TTL e rate limit per le fonti — AURELIUS CAPITAL (Fase 4).

Problem it solves (MANIFEST, problemi aperti): ``GET /sources`` used
to re-run 4 live fetches on every call — ECB alone took ~5.8 s.
``TTLCache`` keeps a measured source matrix for ``ttl_seconds``
(default 300 s) and ``RateLimiter`` caps calls per source per window.

No invented data: a cache hit returns a previously *measured*
matrix (with its original ``last_valid_at``); a miss re-fetches.
"""

from __future__ import annotations

import time
from collections import deque


class TTLCache:
    """Tiny in-memory TTL cache (key -> (value, expires_at_monotonic))."""

    def __init__(self, ttl_seconds: float = 300.0) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        self.ttl_seconds = ttl_seconds
        self._store: dict[str, tuple[object, float]] = {}

    def get(self, key: str) -> object | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if time.monotonic() >= expires_at:
            del self._store[key]
            return None
        return value

    def set(self, key: str, value: object) -> None:
        self._store[key] = (value, time.monotonic() + self.ttl_seconds)

    def invalidate(self, key: str | None = None) -> None:
        if key is None:
            self._store.clear()
        else:
            self._store.pop(key, None)


class RateLimiter:
    """Fixed-window rate limiter: at most ``max_calls`` per window.

    ``allow(key)`` returns True and records the call, or False when
    the window is exhausted (the caller must then report the source
    as rate-limited / unavailable, never invent a value).
    """

    def __init__(self, max_calls: int = 10, window_seconds: float = 60.0) -> None:
        if max_calls <= 0 or window_seconds <= 0:
            raise ValueError("max_calls and window_seconds must be positive")
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self._calls: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        window = self._calls.setdefault(key, deque())
        while window and window[0] <= now - self.window_seconds:
            window.popleft()
        if len(window) >= self.max_calls:
            return False
        window.append(now)
        return True

    def remaining(self, key: str) -> int:
        now = time.monotonic()
        window = self._calls.get(key, deque())
        live = [t for t in window if t > now - self.window_seconds]
        return max(0, self.max_calls - len(live))


# Default TTLs per source (seconds). ECB is the slow one (~5.8 s
# measured): 600 s. CoinGecko/Gold are fast: 120 s. FRED: 600 s.
SOURCE_TTLS: dict[str, float] = {
    "fred": 600.0,
    "coingecko": 120.0,
    "ecb": 600.0,
    "gold": 120.0,
}

DEFAULT_TTL_SECONDS = 300.0
