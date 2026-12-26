"""Shared FastAPI dependencies."""

from fastapi import Request

from covid_api.client import CovidTrackingClient


def get_covid_client(request: Request) -> CovidTrackingClient:
    """Retrieve the lifespan-managed upstream client from application state."""
    return request.app.state.covid_client
