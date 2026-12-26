"""Async HTTP client for The COVID Tracking Project API with retries and caching."""

import asyncio
import re
from typing import Any

import httpx

from covid_api.cache import AsyncTTLCache
from covid_api.config import Settings
from covid_api.exceptions import (
    CovidAPIError,
    InvalidStateCodeError,
    StateNotFoundError,
    UpstreamServiceError,
    UpstreamTimeoutError,
)

_STATE_CODE_PATTERN = re.compile(r"^[a-zA-Z]{2}$")
_RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})


def normalize_state_code(state: str) -> str:
    """Validate and normalize a 2-letter US state or territory code."""
    cleaned = state.strip()
    if not _STATE_CODE_PATTERN.match(cleaned):
        raise InvalidStateCodeError(state)
    return cleaned.lower()


class CovidTrackingClient:
    """Resilient client for `https://api.covidtracking.com/v1`."""

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.AsyncClient | None = None,
        cache: AsyncTTLCache | None = None,
        sleep_fn: Any = asyncio.sleep,
    ) -> None:
        self._settings = settings
        self._owns_client = http_client is None
        self._client = http_client or httpx.AsyncClient(
            base_url=settings.upstream_base_url.rstrip("/"),
            timeout=httpx.Timeout(settings.request_timeout_seconds),
            headers={"Accept": "application/json", "User-Agent": "covid-api/2.0"},
        )
        self._cache = cache or AsyncTTLCache(max_size=settings.cache_max_size)
        self._sleep = sleep_fn

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def _get_json(
        self,
        path: str,
        *,
        ttl_seconds: int,
        not_found_error: CovidAPIError | None = None,
    ) -> Any:
        hit, cached = await self._cache.get(path)
        if hit:
            return cached

        last_error: CovidAPIError | None = None

        for attempt in range(self._settings.max_retries + 1):
            try:
                response = await self._client.get(path)
            except httpx.TimeoutException as exc:
                last_error = UpstreamTimeoutError()
                if attempt < self._settings.max_retries:
                    await self._sleep(self._backoff_delay(attempt))
                    continue
                raise last_error from exc
            except httpx.TransportError as exc:
                last_error = UpstreamServiceError(
                    "Unable to reach upstream COVID data API.",
                    details={"reason": str(exc)},
                )
                if attempt < self._settings.max_retries:
                    await self._sleep(self._backoff_delay(attempt))
                    continue
                raise last_error from exc

            if response.status_code == 404 and not_found_error is not None:
                raise not_found_error

            if response.status_code in _RETRYABLE_STATUS_CODES:
                last_error = UpstreamServiceError(
                    f"Upstream COVID data API returned HTTP {response.status_code}.",
                )
                if attempt < self._settings.max_retries:
                    await self._sleep(self._backoff_delay(attempt))
                    continue
                raise last_error

            if response.status_code >= 400:
                raise UpstreamServiceError(
                    f"Upstream COVID data API returned HTTP {response.status_code}.",
                )

            try:
                payload = response.json()
            except ValueError as exc:
                raise UpstreamServiceError(
                    "Upstream COVID data API returned invalid JSON.",
                ) from exc

            await self._cache.set(path, payload, ttl_seconds)
            return payload

        raise last_error or UpstreamServiceError()

    def _backoff_delay(self, attempt: int) -> float:
        return self._settings.retry_backoff_seconds * (2**attempt)

    async def get_status(self) -> dict[str, Any]:
        payload = await self._get_json(
            "/status.json",
            ttl_seconds=self._settings.status_cache_ttl_seconds,
        )
        if not isinstance(payload, dict):
            raise UpstreamServiceError("Unexpected status payload from upstream API.")
        return payload

    async def get_states_info(self) -> list[dict[str, Any]]:
        payload = await self._get_json(
            "/states/info.json",
            ttl_seconds=self._settings.data_cache_ttl_seconds,
        )
        if not isinstance(payload, list):
            raise UpstreamServiceError("Unexpected state metadata payload from upstream API.")
        return payload

    async def get_state_daily(self, state: str) -> list[dict[str, Any]]:
        code = normalize_state_code(state)
        payload = await self._get_json(
            f"/states/{code}/daily.json",
            ttl_seconds=self._settings.data_cache_ttl_seconds,
            not_found_error=StateNotFoundError(code),
        )
        if not isinstance(payload, list):
            raise UpstreamServiceError("Unexpected daily data payload from upstream API.")
        return payload
