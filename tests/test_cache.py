"""Unit tests for AsyncTTLCache."""

from covid_api.cache import AsyncTTLCache


class FakeClock:
    def __init__(self, start: float = 100.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


async def test_set_get_and_expire() -> None:
    clock = FakeClock()
    cache = AsyncTTLCache(max_size=10, clock=clock)

    await cache.set("k1", {"value": 1}, ttl_seconds=60)
    hit, value = await cache.get("k1")
    assert hit is True
    assert value == {"value": 1}

    clock.advance(60.0)
    hit, value = await cache.get("k1")
    assert hit is False
    assert value is None
    assert cache.size == 0


async def test_lru_eviction_when_max_size_exceeded() -> None:
    cache = AsyncTTLCache(max_size=2)

    await cache.set("a", 1, ttl_seconds=60)
    await cache.set("b", 2, ttl_seconds=60)
    await cache.get("a")  # Mark `a` as most recently used.
    await cache.set("c", 3, ttl_seconds=60)

    hit_a, _ = await cache.get("a")
    hit_b, _ = await cache.get("b")
    hit_c, _ = await cache.get("c")

    assert hit_a is True
    assert hit_b is False
    assert hit_c is True


async def test_zero_ttl_skips_caching() -> None:
    cache = AsyncTTLCache(max_size=4)
    await cache.set("skip", "value", ttl_seconds=0)
    assert await cache.get("skip") == (False, None)
    assert cache.size == 0
