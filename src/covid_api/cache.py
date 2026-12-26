"""Lightweight async-safe in-memory TTL cache with bounded size."""

import asyncio
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class _CacheEntry:
    value: Any
    expires_at: float


class AsyncTTLCache:
    """Bounded LRU-style TTL cache safe for concurrent asyncio tasks."""

    def __init__(
        self,
        *,
        max_size: int = 256,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_size = max(1, max_size)
        self._clock = clock
        self._entries: OrderedDict[str, _CacheEntry] = OrderedDict()
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> tuple[bool, Any]:
        """Return `(hit, value)` for `key`, evicting expired entries lazily."""
        async with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return False, None
            if entry.expires_at <= self._clock():
                del self._entries[key]
                return False, None
            self._entries.move_to_end(key)
            return True, entry.value

    async def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        """Store `value` under `key` for `ttl_seconds` seconds."""
        if ttl_seconds <= 0:
            return
        async with self._lock:
            expires_at = self._clock() + ttl_seconds
            if key in self._entries:
                self._entries.move_to_end(key)
            self._entries[key] = _CacheEntry(value=value, expires_at=expires_at)
            while len(self._entries) > self._max_size:
                self._entries.popitem(last=False)

    async def clear(self) -> None:
        async with self._lock:
            self._entries.clear()

    @property
    def size(self) -> int:
        return len(self._entries)
