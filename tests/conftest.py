"""Shared pytest fixtures and realistic COVID Tracking Project sample payloads."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from covid_api.config import Settings
from covid_api.main import create_app

SAMPLE_STATUS: dict[str, Any] = {
    "buildTime": "2021-05-01T14:22:18.497Z",
    "production": True,
    "runNumber": 4201,
}

SAMPLE_STATES: list[dict[str, Any]] = [
    {
        "state": "NY",
        "name": "New York",
        "notes": "NY reporting note.",
        "covid19Site": "https://coronavirus.health.ny.gov/",
        "twitter": "@HealthNYGov",
        "lastUpdateEt": "3/7/2021 12:00",
    },
    {
        "state": "CA",
        "name": "California",
        "notes": "CA reporting note.",
        "covid19Site": "https://covid19.ca.gov/",
        "twitter": "@CAPublicHealth",
        "lastUpdateEt": "3/7/2021 02:59",
    },
]

SAMPLE_CA_DAILY: list[dict[str, Any]] = [
    {
        "date": 20210307,
        "positive": 3501394,
        "positiveIncrease": 3816,
        "negativeIncrease": 133186,
        "totalTestResultsIncrease": 133186,
        "death": 54124,
        "deathIncrease": 258,
        "hospitalizedCurrently": 4291,
        "hospitalizedIncrease": 0,
        "dataQualityGrade": "A",
    },
    {
        "date": 20210306,
        "positive": 3497578,
        "positiveIncrease": 4452,
        "negativeIncrease": None,
        "totalTestResultsIncrease": 140000,
        "death": 53866,
        "deathIncrease": 300,
        "hospitalizedCurrently": None,
        "hospitalizedIncrease": 10,
        "dataQualityGrade": "A",
    },
    {
        "date": 20210305,
        "positive": 3493126,
        "positiveIncrease": 5000,
        "negativeIncrease": 120000,
        "totalTestResultsIncrease": 125000,
        "death": 53566,
        "deathIncrease": 200,
        "hospitalizedCurrently": 4400,
        "hospitalizedIncrease": 5,
        "dataQualityGrade": "A",
    },
]


class FakeCovidTrackingClient:
    """In-memory stub mirroring the CovidTrackingClient interface."""

    def __init__(
        self,
        *,
        status: dict[str, Any] | None = None,
        states: list[dict[str, Any]] | None = None,
        daily_by_state: dict[str, list[dict[str, Any]]] | None = None,
        status_error: Exception | None = None,
        daily_error: Exception | None = None,
    ) -> None:
        self.status = status if status is not None else SAMPLE_STATUS
        self.states = states if states is not None else SAMPLE_STATES
        self.daily_by_state = (
            daily_by_state if daily_by_state is not None else {"ca": SAMPLE_CA_DAILY}
        )
        self.status_error = status_error
        self.daily_error = daily_error

    async def get_status(self) -> dict[str, Any]:
        if self.status_error is not None:
            raise self.status_error
        return self.status

    async def get_states_info(self) -> list[dict[str, Any]]:
        return self.states

    async def get_state_daily(self, state: str) -> list[dict[str, Any]]:
        if self.daily_error is not None:
            raise self.daily_error
        return self.daily_by_state.get(state.lower(), [])

    async def aclose(self) -> None:
        return None


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        app_version="2.0.0-test",
        cors_origins=["https://example.com"],
        max_retries=2,
        retry_backoff_seconds=0.0,
    )


@pytest.fixture
def client(test_settings: Settings) -> TestClient:
    fake_client = FakeCovidTrackingClient()
    app = create_app(test_settings, covid_client=fake_client)  # type: ignore[arg-type]
    with TestClient(app) as test_client:
        yield test_client
