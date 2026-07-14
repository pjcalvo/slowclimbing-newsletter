"""Application configuration, loaded from environment variables / .env."""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Buttondown
    buttondown_api_key: str | None = None
    buttondown_api_base: str = "https://api.buttondown.com/v1"

    # Storage
    database_url: str = (
        "postgresql+psycopg://slowclimbing:slowclimbing@localhost:5432/slowclimbing"
    )

    # Content
    sources_file: str = "sources.yaml"
    newsletter_name: str = "Slow Climbing"
    newsletter_header_image_url: str | None = (
        "https://slowclimbing.fly.dev/static/merch-coming-soon.jpg"
    )
    lookback_days: int = 7
    items_per_section: int = 5

    # Scheduler
    enable_scheduler: bool = True
    timezone: str = "UTC"
    schedule_day: str = "mon"
    schedule_hour: int = 8


settings = Settings()
