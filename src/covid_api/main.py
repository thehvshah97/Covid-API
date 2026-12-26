"""FastAPI application factory and error handling setup."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from covid_api.client import CovidTrackingClient
from covid_api.config import Settings, get_settings
from covid_api.exceptions import CovidAPIError
from covid_api.routes import states, status
from covid_api.schemas import ErrorDetail, ErrorResponse, RootResponse


def _error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    details: object | None = None,
) -> JSONResponse:
    payload = ErrorResponse(
        error=ErrorDetail(code=code, message=message, details=details),
    )
    return JSONResponse(status_code=status_code, content=payload.model_dump())


def create_app(
    settings: Settings | None = None,
    *,
    covid_client: CovidTrackingClient | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        client = covid_client or CovidTrackingClient(resolved_settings)
        app.state.covid_client = client
        try:
            yield
        finally:
            if covid_client is None:
                await client.aclose()

    app = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        description=(
            "Stateless REST API serving historical US COVID-19 state metrics "
            "from The COVID Tracking Project archive (ended March 7, 2021)."
        ),
        debug=resolved_settings.debug,
        lifespan=lifespan,
    )

    app.dependency_overrides[get_settings] = lambda: resolved_settings

    allow_credentials = "*" not in resolved_settings.cors_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=allow_credentials,
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.exception_handler(CovidAPIError)
    async def handle_covid_api_error(_: Request, exc: CovidAPIError) -> JSONResponse:
        return _error_response(
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return _error_response(
            status_code=422,
            code="validation_error",
            message="Request validation failed.",
            details=exc.errors(),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = "not_found" if exc.status_code == 404 else "http_error"
        return _error_response(
            status_code=exc.status_code,
            code=code,
            message=str(exc.detail),
        )

    @app.get("/", response_model=RootResponse, tags=["Meta"], summary="API overview")
    async def root() -> RootResponse:
        return RootResponse(
            name=resolved_settings.app_name,
            version=resolved_settings.app_version,
            docs_url="/docs",
            status_url="/api/v1/status",
            data_source="The COVID Tracking Project (https://api.covidtracking.com/v1)",
            archived_note=(
                "Historical dataset ended on March 7, 2021. Summary endpoints default to "
                "the latest 7 available days."
            ),
        )

    app.include_router(status.router)
    app.include_router(states.router)

    return app


app = create_app()
