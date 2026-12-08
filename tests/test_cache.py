"""Fase 4 — cache TTL e rate limit per le fonti."""

import time

import pytest

from backend.app.connectors.cache import (
    SOURCE_TTLS,
    RateLimiter,
    TTLCache,
)


def test_ttl_cache_hit_miss_and_expiry():
    cache = TTLCache(ttl_seconds=0.05)
    assert cache.get("x") is None
    cache.set("x", [1, 2])
    assert cache.get("x") == [1, 2]
    time.sleep(0.06)
    assert cache.get("x") is None


def test_ttl_cache_invalidate():
    cache = TTLCache(ttl_seconds=300)
    cache.set("a", 1)
    cache.set("b", 2)
    cache.invalidate("a")
    assert cache.get("a") is None
    assert cache.get("b") == 2
    cache.invalidate()
    assert cache.get("b") is None


def test_ttl_must_be_positive():
    with pytest.raises(ValueError):
        TTLCache(ttl_seconds=0)


def test_rate_limiter_blocks_after_max_calls():
    limiter = RateLimiter(max_calls=3, window_seconds=60)
    assert [limiter.allow("ecb") for _ in range(3)] == [True, True, True]
    assert limiter.allow("ecb") is False
    assert limiter.remaining("ecb") == 0
    assert limiter.allow("other") is True  # per-key windows


def test_rate_limiter_window_recovers():
    limiter = RateLimiter(max_calls=1, window_seconds=0.05)
    assert limiter.allow("k") is True
    assert limiter.allow("k") is False
    time.sleep(0.06)
    assert limiter.allow("k") is True


def test_source_ttls_cover_all_sources():
    assert set(SOURCE_TTLS) == {"fred", "coingecko", "ecb", "gold"}
    assert SOURCE_TTLS["ecb"] >= 300  # ECB era la fonte lenta (~5,8 s)
