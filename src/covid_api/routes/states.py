"""US state metadata, daily series, and summary routes."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from covid_api.client import CovidTrackingClient, normalize_state_code
from covid_api.deps import get_covid_client
from covid_api.schemas import (
    ErrorResponse,
    StateDailyResponse,
    StateInfo,
    StateListResponse,
    StateSummaryResponse,
)
from covid_api.service import find_state, get_daily_records, get_state_summary, list_states

router = APIRouter(
    prefix="/api/v1/states",
    tags=["States"],
    responses={
        400: {"model": ErrorResponse, "description": "Invalid state code or date range."},
        404: {"model": ErrorResponse, "description": "State or requested data not found."},
        502: {"model": ErrorResponse, "description": "Upstream API error."},
        504: {"model": ErrorResponse, "description": "Upstream API timeout."},
    },
)

StateCodeParam = Annotated[
    str,
    Path(
        min_length=2,
        max_length=2,
        description="Two-letter US state or territory code (case-insensitive, e.g. `CA`).",
        examples=["CA"],
    ),
]


@router.get(
    "",
    response_model=StateListResponse,
    summary="List states and metadata notes",
    description="Returns all US states and territories with reporting notes and official links.",
)
async def get_states(
    q: Annotated[
        str | None,
        Query(
            max_length=64,
            description="Optional case-insensitive filter matching state code or name.",
        ),
    ] = None,
    client: CovidTrackingClient = Depends(get_covid_client),  # noqa: B008
) -> StateListResponse:
    raw_states = await client.get_states_info()
    return list_states(raw_states, query=q)


@router.get(
    "/{state}",
    response_model=StateInfo,
    summary="Get metadata and notes for a single state",
)
async def get_state_detail(
    state: StateCodeParam,
    client: CovidTrackingClient = Depends(get_covid_client),  # noqa: B008
) -> StateInfo:
    code = normalize_state_code(state)
    raw_states = await client.get_states_info()
    return find_state(raw_states, code)


@router.get(
    "/{state}/daily",
    response_model=StateDailyResponse,
    summary="Get daily COVID-19 metrics for a state",
    description=(
        "Returns historical daily records sorted newest-first. Optionally filter by "
        "`start_date` / `end_date` (inclusive) and cap the response with `limit`."
    ),
)
async def get_state_daily(
    state: StateCodeParam,
    start_date: Annotated[
        date | None,
        Query(description="Inclusive start date (`YYYY-MM-DD`)."),
    ] = None,
    end_date: Annotated[
        date | None,
        Query(description="Inclusive end date (`YYYY-MM-DD`)."),
    ] = None,
    limit: Annotated[
        int,
        Query(ge=1, le=1000, description="Maximum number of daily records to return."),
    ] = 30,
    client: CovidTrackingClient = Depends(get_covid_client),  # noqa: B008
) -> StateDailyResponse:
    code = normalize_state_code(state)
    raw_daily = await client.get_state_daily(code)
    return get_daily_records(
        code,
        raw_daily,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )


@router.get(
    "/{state}/summary",
    response_model=StateSummaryResponse,
    summary="Get aggregated COVID-19 metrics for a state",
    description=(
        "Aggregates daily increases for the requested window. Because The COVID Tracking "
        "Project archive ended on March 7, 2021, omitting `start_date` and `end_date` "
        "automatically summarizes the **latest `days` available records** (default 7)."
    ),
)
async def get_state_summary_route(
    state: StateCodeParam,
    start_date: Annotated[
        date | None,
        Query(description="Inclusive start date (`YYYY-MM-DD`). Overrides `days`."),
    ] = None,
    end_date: Annotated[
        date | None,
        Query(description="Inclusive end date (`YYYY-MM-DD`). Overrides `days`."),
    ] = None,
    days: Annotated[
        int,
        Query(
            ge=1,
            le=366,
            description="Number of latest available days to summarize when no dates are provided.",
        ),
    ] = 7,
    client: CovidTrackingClient = Depends(get_covid_client),  # noqa: B008
) -> StateSummaryResponse:
    code = normalize_state_code(state)
    raw_daily = await client.get_state_daily(code)
    return get_state_summary(
        code,
        raw_daily,
        start_date=start_date,
        end_date=end_date,
        days=days,
    )
