"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings with the `COVID_API_` environment prefix."""

    model_config = SettingsConfigDict(
        env_prefix="COVID_API_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "COVID-19 Data API"
    app_version: str = "2.0.0"
    environment: str = "production"
    debug: bool = False

    cors_origins: list[str] = Field(default_factory=lambda: ["*"])

    upstream_base_url: str = "https://api.covidtracking.com/v1"
    request_timeout_seconds: float = Field(default=10.0, gt=0)
    max_retries: int = Field(default=2, ge=0, le=5)
    retry_backoff_seconds: float = Field(default=0.3, ge=0)

    status_cache_ttl_seconds: int = Field(default=300, ge=0)
    data_cache_ttl_seconds: int = Field(default=3600, ge=0)
    cache_max_size: int = Field(default=256, ge=1)


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
