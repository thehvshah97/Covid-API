"""Domain logic for transforming and aggregating COVID-19 state metrics."""

from datetime import date, datetime
from typing import Any

from covid_api.exceptions import (
    DataNotAvailableError,
    InvalidDateRangeError,
    StateNotFoundError,
)
from covid_api.schemas import (
    DailyRecord,
    StateDailyResponse,
    StateInfo,
    StateListResponse,
    StateSummaryResponse,
    SummaryMetrics,
)


def parse_upstream_date(raw_date: int | str) -> date:
    """Parse an upstream `YYYYMMDD` date integer or string into a `date`."""
    return datetime.strptime(str(raw_date), "%Y%m%d").date()


def _sum_optional(records: list[DailyRecord], field: str) -> int:
    return sum(value for record in records if (value := getattr(record, field)) is not None)


def _validate_date_range(start_date: date | None, end_date: date | None) -> None:
    if start_date and end_date and start_date > end_date:
        raise InvalidDateRangeError("start_date must be on or before end_date.")


def build_state_info(item: dict[str, Any]) -> StateInfo:
    return StateInfo(
        code=str(item.get("state", "")).upper(),
        name=str(item.get("name", "")),
        notes=item.get("notes") or None,
        covid19_site=item.get("covid19Site") or None,
        twitter=item.get("twitter") or None,
        last_update_et=item.get("lastUpdateEt") or None,
    )


def list_states(
    raw_states: list[dict[str, Any]],
    *,
    query: str | None = None,
) -> StateListResponse:
    states = [build_state_info(item) for item in raw_states if item.get("state")]
    if query:
        needle = query.strip().lower()
        states = [
            state
            for state in states
            if needle in state.code.lower() or needle in state.name.lower()
        ]
    states.sort(key=lambda state: state.code)
    return StateListResponse(count=len(states), states=states)


def find_state(raw_states: list[dict[str, Any]], state_code: str) -> StateInfo:
    target = state_code.upper()
    for item in raw_states:
        if str(item.get("state", "")).upper() == target:
            return build_state_info(item)
    raise StateNotFoundError(state_code)


def to_daily_record(item: dict[str, Any]) -> DailyRecord:
    return DailyRecord(
        date=parse_upstream_date(item["date"]),
        positive_total=item.get("positive"),
        positive_increase=item.get("positiveIncrease"),
        negative_increase=item.get("negativeIncrease"),
        total_test_results_increase=item.get("totalTestResultsIncrease"),
        death_total=item.get("death"),
        death_increase=item.get("deathIncrease"),
        hospitalized_currently=item.get("hospitalizedCurrently"),
        hospitalized_increase=item.get("hospitalizedIncrease"),
        data_quality_grade=item.get("dataQualityGrade") or None,
    )


def _normalize_daily_records(raw_daily: list[dict[str, Any]]) -> list[DailyRecord]:
    records = [to_daily_record(item) for item in raw_daily if "date" in item]
    records.sort(key=lambda record: record.date, reverse=True)
    return records


def _filter_by_date(
    records: list[DailyRecord],
    *,
    start_date: date | None,
    end_date: date | None,
) -> list[DailyRecord]:
    _validate_date_range(start_date, end_date)
    filtered = records
    if start_date is not None:
        filtered = [record for record in filtered if record.date >= start_date]
    if end_date is not None:
        filtered = [record for record in filtered if record.date <= end_date]
    return filtered


def get_daily_records(
    state_code: str,
    raw_daily: list[dict[str, Any]],
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = 30,
) -> StateDailyResponse:
    records = _normalize_daily_records(raw_daily)
    if not records:
        raise DataNotAvailableError(f"No daily data available for state '{state_code.upper()}'.")

    filtered = _filter_by_date(records, start_date=start_date, end_date=end_date)
    if not filtered:
        raise DataNotAvailableError(
            f"No daily data available for state '{state_code.upper()}' in the requested range."
        )

    sliced = filtered[:limit]
    return StateDailyResponse(
        state=state_code.upper(),
        count=len(sliced),
        total_available=len(filtered),
        start_date=sliced[-1].date,
        end_date=sliced[0].date,
        records=sliced,
    )


def get_state_summary(
    state_code: str,
    raw_daily: list[dict[str, Any]],
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    days: int = 7,
) -> StateSummaryResponse:
    records = _normalize_daily_records(raw_daily)
    if not records:
        raise DataNotAvailableError(f"No data available for state '{state_code.upper()}'.")

    latest_available_date = records[0].date

    if start_date is not None or end_date is not None:
        window = "date_range"
        selected = _filter_by_date(records, start_date=start_date, end_date=end_date)
    else:
        window = "latest_available_days"
        selected = records[:days]

    if not selected:
        raise DataNotAvailableError(
            f"No data available for state '{state_code.upper()}' in the requested range."
        )

    latest_hospitalized = next(
        (
            record.hospitalized_currently
            for record in selected
            if record.hospitalized_currently is not None
        ),
        None,
    )

    metrics = SummaryMetrics(
        positive_cases=_sum_optional(selected, "positive_increase"),
        negative_cases=_sum_optional(selected, "negative_increase"),
        total_test_results_increase=_sum_optional(selected, "total_test_results_increase"),
        deaths=_sum_optional(selected, "death_increase"),
        hospitalized_increase=_sum_optional(selected, "hospitalized_increase"),
        latest_hospitalized_currently=latest_hospitalized,
    )

    return StateSummaryResponse(
        state=state_code.upper(),
        window=window,
        start_date=selected[-1].date,
        end_date=selected[0].date,
        days_count=len(selected),
        latest_available_date=latest_available_date,
        is_archived=True,
        metrics=metrics,
    )
