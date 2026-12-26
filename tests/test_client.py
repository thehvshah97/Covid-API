"""Unit tests for CovidTrackingClient retry, caching, and error mapping."""

import httpx
import pytest

from covid_api.cache import AsyncTTLCache
from covid_api.client import CovidTrackingClient, normalize_state_code
from covid_api.config import Settings
from covid_api.exceptions import (
    InvalidStateCodeError,
    StateNotFoundError,
    UpstreamServiceError,
    UpstreamTimeoutError,
)


def _noop_sleep(_: float) -> None:
    async def _inner() -> None:
        return None

    return _inner()  # type: ignore[return-value]


def _make_settings(*, max_retries: int = 2) -> Settings:
    return Settings(
        upstream_base_url="https://api.example.test/v1",
        max_retries=max_retries,
        retry_backoff_seconds=0.01,
        status_cache_ttl_seconds=60,
        data_cache_ttl_seconds=60,
    )


def test_normalize_state_code_valid_and_invalid() -> None:
    assert normalize_state_code("CA") == "ca"
    assert normalize_state_code(" ny ") == "ny"

    for invalid in ["", "C", "CAL", "12", "../"]:
        with pytest.raises(InvalidStateCodeError):
            normalize_state_code(invalid)


async def test_caches_successful_upstream_response() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={"production": True})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(
        base_url="https://api.example.test/v1",
        transport=transport,
    ) as http_client:
        client = CovidTrackingClient(
            _make_settings(),
            http_client=http_client,
            cache=AsyncTTLCache(),
            sleep_fn=_noop_sleep,
        )
        first = await client.get_status()
        second = await client.get_status()

    assert first == second == {"production": True}
    assert calls == 1


async def test_retries_transient_503_and_succeeds() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls < 3:
            return httpx.Response(503, json={"error": "busy"})
        return httpx.Response(200, json=[{"date": 20210307}])

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(
        base_url="https://api.example.test/v1",
        transport=transport,
    ) as http_client:
        client = CovidTrackingClient(
            _make_settings(max_retries=2),
            http_client=http_client,
            sleep_fn=_noop_sleep,
        )
        result = await client.get_state_daily("CA")

    assert calls == 3
    assert result == [{"date": 20210307}]


async def test_maps_404_to_state_not_found_without_retrying() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(
        base_url="https://api.example.test/v1",
        transport=transport,
    ) as http_client:
        client = CovidTrackingClient(
            _make_settings(max_retries=2),
            http_client=http_client,
            sleep_fn=_noop_sleep,
        )
        with pytest.raises(StateNotFoundError):
            await client.get_state_daily("ZZ")

    assert calls == 1


async def test_maps_timeout_after_retries() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("timed out", request=request)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(
        base_url="https://api.example.test/v1",
        transport=transport,
    ) as http_client:
        client = CovidTrackingClient(
            _make_settings(max_retries=1),
            http_client=http_client,
            sleep_fn=_noop_sleep,
        )
        with pytest.raises(UpstreamTimeoutError):
            await client.get_status()

    assert calls == 2


async def test_maps_invalid_json_to_upstream_error() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, content=b"not-json")
    )
    async with httpx.AsyncClient(
        base_url="https://api.example.test/v1",
        transport=transport,
    ) as http_client:
        client = CovidTrackingClient(
            _make_settings(),
            http_client=http_client,
            sleep_fn=_noop_sleep,
        )
        with pytest.raises(UpstreamServiceError):
            await client.get_states_info()
