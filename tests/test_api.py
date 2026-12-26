"""Integration tests for FastAPI routes and error envelopes."""

from fastapi.testclient import TestClient

from covid_api.config import Settings
from covid_api.exceptions import UpstreamTimeoutError
from covid_api.main import create_app
from tests.conftest import FakeCovidTrackingClient


def test_root_endpoint(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["docs_url"] == "/docs"
    assert body["status_url"] == "/api/v1/status"
    assert body["version"] == "2.0.0-test"


def test_status_endpoint_ok(client: TestClient) -> None:
    response = client.get("/api/v1/status")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["upstream"]["available"] is True
    assert body["upstream"]["run_number"] == 4201


def test_status_endpoint_degraded_on_upstream_error(test_settings: Settings) -> None:
    fake = FakeCovidTrackingClient(status_error=UpstreamTimeoutError())
    app = create_app(test_settings, covid_client=fake)  # type: ignore[arg-type]
    with TestClient(app) as tc:
        response = tc.get("/api/v1/status")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["upstream"]["available"] is False
    assert "timed out" in body["upstream"]["error"].lower()


def test_states_list_and_detail(client: TestClient) -> None:
    list_response = client.get("/api/v1/states?q=cali")
    assert list_response.status_code == 200
    assert list_response.json()["count"] == 1
    assert list_response.json()["states"][0]["code"] == "CA"

    detail_response = client.get("/api/v1/states/ca")
    assert detail_response.status_code == 200
    assert detail_response.json()["name"] == "California"

    missing_response = client.get("/api/v1/states/zz")
    assert missing_response.status_code == 404
    assert missing_response.json()["error"]["code"] == "state_not_found"


def test_state_daily_and_summary(client: TestClient) -> None:
    daily = client.get("/api/v1/states/CA/daily?limit=2")
    assert daily.status_code == 200
    assert daily.json()["count"] == 2
    assert daily.json()["total_available"] == 3

    summary = client.get("/api/v1/states/ca/summary")
    assert summary.status_code == 200
    body = summary.json()
    assert body["window"] == "latest_available_days"
    assert body["days_count"] == 3
    assert body["metrics"]["positive_cases"] == 3816 + 4452 + 5000

    ranged = client.get("/api/v1/states/ca/summary?start_date=2021-03-06&end_date=2021-03-07")
    assert ranged.status_code == 200
    assert ranged.json()["window"] == "date_range"
    assert ranged.json()["days_count"] == 2


def test_error_envelopes_for_bad_inputs(client: TestClient) -> None:
    invalid_code = client.get("/api/v1/states/12/summary")
    assert invalid_code.status_code == 400
    assert invalid_code.json()["error"]["code"] == "invalid_state_code"

    invalid_range = client.get(
        "/api/v1/states/CA/summary?start_date=2021-03-07&end_date=2021-03-01"
    )
    assert invalid_range.status_code == 400
    assert invalid_range.json()["error"]["code"] == "invalid_date_range"

    bad_length = client.get("/api/v1/states/california/summary")
    assert bad_length.status_code == 422
    assert bad_length.json()["error"]["code"] == "validation_error"

    unknown_route = client.get("/api/v1/does-not-exist")
    assert unknown_route.status_code == 404
    assert unknown_route.json()["error"]["code"] == "not_found"


def test_cors_header_applied(client: TestClient) -> None:
    response = client.get(
        "/api/v1/status",
        headers={"Origin": "https://example.com"},
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "https://example.com"
