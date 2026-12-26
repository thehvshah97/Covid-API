"""Service and upstream status route."""

from fastapi import APIRouter, Depends

from covid_api.client import CovidTrackingClient
from covid_api.config import Settings, get_settings
from covid_api.deps import get_covid_client
from covid_api.exceptions import CovidAPIError
from covid_api.schemas import StatusResponse, UpstreamStatus

router = APIRouter(prefix="/api/v1", tags=["Status"])


@router.get(
    "/status",
    response_model=StatusResponse,
    summary="Check service and upstream API availability",
    description=(
        "Reports backend health along with the availability of "
        "The COVID Tracking Project status endpoint."
    ),
)
async def get_status(
    client: CovidTrackingClient = Depends(get_covid_client),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> StatusResponse:
    try:
        payload = await client.get_status()
        production = bool(payload.get("production", False))
        return StatusResponse(
            status="ok" if production else "degraded",
            version=settings.app_version,
            upstream=UpstreamStatus(
                available=production,
                production=production,
                build_time=payload.get("buildTime"),
                run_number=payload.get("runNumber"),
            ),
        )
    except CovidAPIError as exc:
        return StatusResponse(
            status="degraded",
            version=settings.app_version,
            upstream=UpstreamStatus(
                available=False,
                error=exc.message,
            ),
        )
