"""Pydantic v2 response schemas for the COVID-19 Data API."""

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    code: str = Field(description="Stable machine-readable error code.")
    message: str = Field(description="Human-readable error description.")
    details: Any | None = Field(default=None, description="Optional structured context.")


class ErrorResponse(BaseModel):
    error: ErrorDetail


class RootResponse(BaseModel):
    name: str
    version: str
    docs_url: str
    status_url: str
    data_source: str
    archived_note: str


class UpstreamStatus(BaseModel):
    available: bool
    production: bool | None = None
    build_time: datetime | None = None
    run_number: int | None = None
    error: str | None = None


class StatusResponse(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    data_source: str = "The COVID Tracking Project (archived March 7, 2021)"
    upstream: UpstreamStatus


class StateInfo(BaseModel):
    code: str = Field(examples=["CA"], description="Two-letter US state or territory code.")
    name: str = Field(examples=["California"])
    notes: str | None = Field(default=None)
    covid19_site: str | None = Field(default=None)
    twitter: str | None = Field(default=None)
    last_update_et: str | None = Field(default=None)


class StateListResponse(BaseModel):
    count: int
    states: list[StateInfo]


class DailyRecord(BaseModel):
    date: date
    positive_total: int | None = None
    positive_increase: int | None = None
    negative_increase: int | None = None
    total_test_results_increase: int | None = None
    death_total: int | None = None
    death_increase: int | None = None
    hospitalized_currently: int | None = None
    hospitalized_increase: int | None = None
    data_quality_grade: str | None = None


class StateDailyResponse(BaseModel):
    state: str
    count: int
    total_available: int
    start_date: date
    end_date: date
    records: list[DailyRecord]


class SummaryMetrics(BaseModel):
    positive_cases: int = Field(description="Sum of daily positive case increases.")
    negative_cases: int = Field(description="Sum of daily negative test increases.")
    total_test_results_increase: int = Field(description="Sum of daily total test increases.")
    deaths: int = Field(description="Sum of daily reported death increases.")
    hospitalized_increase: int = Field(description="Sum of daily hospitalization increases.")
    latest_hospitalized_currently: int | None = Field(
        default=None,
        description="Most recent non-null point-in-time hospitalization count in the window.",
    )


class StateSummaryResponse(BaseModel):
    state: str
    window: Literal["latest_available_days", "date_range"]
    start_date: date
    end_date: date
    days_count: int
    latest_available_date: date
    is_archived: bool = True
    metrics: SummaryMetrics
