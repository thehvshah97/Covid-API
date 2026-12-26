"""Domain exceptions mapped cleanly to structured HTTP error responses."""

from typing import Any


class CovidAPIError(Exception):
    """Base application error serialized into the API error envelope."""

    def __init__(
        self,
        *,
        code: str,
        message: str,
        status_code: int,
        details: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


class InvalidStateCodeError(CovidAPIError):
    def __init__(self, state: str) -> None:
        super().__init__(
            code="invalid_state_code",
            message=f"Invalid state code '{state}'. Expected a 2-letter US state/territory code.",
            status_code=400,
        )


class InvalidDateRangeError(CovidAPIError):
    def __init__(self, message: str) -> None:
        super().__init__(
            code="invalid_date_range",
            message=message,
            status_code=400,
        )


class StateNotFoundError(CovidAPIError):
    def __init__(self, state: str) -> None:
        super().__init__(
            code="state_not_found",
            message=f"State '{state.upper()}' was not found.",
            status_code=404,
        )


class DataNotAvailableError(CovidAPIError):
    def __init__(self, message: str) -> None:
        super().__init__(
            code="data_not_available",
            message=message,
            status_code=404,
        )


class UpstreamTimeoutError(CovidAPIError):
    def __init__(self, message: str = "Upstream COVID data API timed out.") -> None:
        super().__init__(
            code="upstream_timeout",
            message=message,
            status_code=504,
        )


class UpstreamServiceError(CovidAPIError):
    def __init__(
        self,
        message: str = "Upstream COVID data API returned an unexpected error.",
        *,
        details: Any | None = None,
    ) -> None:
        super().__init__(
            code="upstream_error",
            message=message,
            status_code=502,
            details=details,
        )
