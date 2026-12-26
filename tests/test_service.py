"""Unit tests for state transformation and aggregation logic."""

from datetime import date

import pytest

from covid_api.exceptions import (
    DataNotAvailableError,
    InvalidDateRangeError,
    StateNotFoundError,
)
from covid_api.service import (
    find_state,
    get_daily_records,
    get_state_summary,
    list_states,
)
from tests.conftest import SAMPLE_CA_DAILY, SAMPLE_STATES


def test_list_states_sorted_and_filtered() -> None:
    all_states = list_states(SAMPLE_STATES)
    assert [state.code for state in all_states.states] == ["CA", "NY"]
    assert all_states.count == 2

    filtered = list_states(SAMPLE_STATES, query="york")
    assert filtered.count == 1
    assert filtered.states[0].code == "NY"


def test_find_state_found_and_missing() -> None:
    state = find_state(SAMPLE_STATES, "ca")
    assert state.name == "California"

    with pytest.raises(StateNotFoundError):
        find_state(SAMPLE_STATES, "ZZ")


def test_summary_defaults_to_latest_available_days_and_handles_none() -> None:
    summary = get_state_summary("ca", SAMPLE_CA_DAILY, days=2)

    assert summary.state == "CA"
    assert summary.window == "latest_available_days"
    assert summary.days_count == 2
    assert summary.start_date == date(2021, 3, 6)
    assert summary.end_date == date(2021, 3, 7)
    assert summary.latest_available_date == date(2021, 3, 7)
    assert summary.is_archived is True
    assert summary.metrics.positive_cases == 3816 + 4452
    assert summary.metrics.negative_cases == 133186
    assert summary.metrics.deaths == 558
    assert summary.metrics.latest_hospitalized_currently == 4291


def test_summary_with_custom_date_range() -> None:
    summary = get_state_summary(
        "ca",
        SAMPLE_CA_DAILY,
        start_date=date(2021, 3, 5),
        end_date=date(2021, 3, 6),
    )

    assert summary.window == "date_range"
    assert summary.days_count == 2
    assert summary.metrics.positive_cases == 9452
    assert summary.metrics.latest_hospitalized_currently == 4400


def test_summary_rejects_inverted_date_range() -> None:
    with pytest.raises(InvalidDateRangeError):
        get_state_summary(
            "ca",
            SAMPLE_CA_DAILY,
            start_date=date(2021, 3, 7),
            end_date=date(2021, 3, 5),
        )


def test_daily_records_respects_limit_and_empty_range() -> None:
    response = get_daily_records("CA", SAMPLE_CA_DAILY, limit=2)
    assert response.count == 2
    assert response.total_available == 3
    assert response.records[0].date == date(2021, 3, 7)

    with pytest.raises(DataNotAvailableError):
        get_daily_records("CA", SAMPLE_CA_DAILY, start_date=date(2025, 1, 1))
