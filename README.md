# COVID-19 Data API

A clean, stateless **FastAPI** backend serving historical US COVID-19 state metrics from [The COVID Tracking Project](https://covidtracking.com/data/api).

> **Archive notice:** The COVID Tracking Project stopped collecting new data on **March 7, 2021**. Summary endpoints default to the **latest N available days** (default `7`) instead of the current calendar week so queries always return meaningful data.

## Features

- **Typed FastAPI REST API** with Pydantic v2 schemas and automatic interactive docs (`/docs`, `/redoc`)
- **Resilient upstream client** (`httpx.AsyncClient`) with timeouts, exponential-backoff retries, and strict state-code validation
- **Bounded async TTL cache** (in-memory, LRU eviction) to avoid unnecessary upstream calls
- **Consistent error envelope** (`{"error": {"code", "message", "details"}}`) across domain, HTTP, and validation errors
- **CORS support** configurable via environment variables
- **Automated tests** covering cache behavior, retries/error mapping, aggregation logic, and HTTP routes

## Project Structure

```text
covid_api/
├── pyproject.toml
├── .gitignore
├── src/
│   └── covid_api/
│       ├── main.py          # App factory, lifespan, CORS, error handlers
│       ├── config.py        # Environment-driven Settings (COVID_API_*)
│       ├── schemas.py       # Pydantic v2 response & error models
│       ├── cache.py         # Bounded async-safe TTL cache
│       ├── client.py        # Async HTTP client with retries & caching
│       ├── service.py       # Pure filtering & aggregation logic
│       ├── exceptions.py    # Domain exceptions
│       ├── deps.py          # FastAPI dependency providers
│       └── routes/
│           ├── status.py    # GET /api/v1/status
│           └── states.py    # GET /api/v1/states/...
└── tests/
    ├── conftest.py
    ├── test_cache.py
    ├── test_client.py
    ├── test_service.py
    └── test_api.py
```

## Quick Start

Requires Python **3.11+**.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Run the development server:

```bash
uvicorn covid_api.main:app --reload
```

Open interactive API documentation:

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

## Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/` | API overview, version, and links to docs/status |
| `GET` | `/api/v1/status` | Service health and upstream API availability |
| `GET` | `/api/v1/states` | List US states/territories with notes (`?q=` search filter) |
| `GET` | `/api/v1/states/{state}` | Metadata and reporting notes for a single state (e.g. `CA`) |
| `GET` | `/api/v1/states/{state}/daily` | Daily records newest-first (`?start_date=`, `?end_date=`, `?limit=30`) |
| `GET` | `/api/v1/states/{state}/summary` | Aggregated metrics for latest `days` (default `7`) or explicit date range |

### Example Requests

```bash
# Service & upstream status
curl http://127.0.0.1:8000/api/v1/status

# Search state metadata
curl "http://127.0.0.1:8000/api/v1/states?q=cali"

# Latest 7 available days summary for California
curl http://127.0.0.1:8000/api/v1/states/CA/summary

# Custom date range summary
curl "http://127.0.0.1:8000/api/v1/states/CA/summary?start_date=2021-01-01&end_date=2021-01-07"

# Daily time-series (most recent 14 entries)
curl "http://127.0.0.1:8000/api/v1/states/NY/daily?limit=14"
```

### Error Envelope

All errors follow a consistent JSON structure:

```json
{
  "error": {
    "code": "invalid_date_range",
    "message": "start_date must be on or before end_date.",
    "details": null
  }
}
```

## Configuration

All settings use the `COVID_API_` prefix (and optionally a local `.env` file):

| Variable | Default | Description |
| --- | --- | --- |
| `COVID_API_ENVIRONMENT` | `production` | Deployment environment label |
| `COVID_API_DEBUG` | `false` | FastAPI debug mode |
| `COVID_API_CORS_ORIGINS` | `["*"]` | JSON list of allowed origins |
| `COVID_API_UPSTREAM_BASE_URL` | `https://api.covidtracking.com/v1` | Upstream API base URL |
| `COVID_API_REQUEST_TIMEOUT_SECONDS` | `10.0` | HTTP request timeout |
| `COVID_API_MAX_RETRIES` | `2` | Retries for transient errors/timeouts |
| `COVID_API_RETRY_BACKOFF_SECONDS` | `0.3` | Base exponential backoff delay |
| `COVID_API_STATUS_CACHE_TTL_SECONDS` | `300` | Cache TTL for `/status` |
| `COVID_API_DATA_CACHE_TTL_SECONDS` | `3600` | Cache TTL for state/daily data |
| `COVID_API_CACHE_MAX_SIZE` | `256` | Maximum cached entries |

## Testing & Linting

```bash
pytest
ruff check .
```
