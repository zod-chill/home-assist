"""Application settings loaded from environment variables and ``.env``."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_DATABASE_URL = "postgresql+psycopg://home_assist:home_assist@localhost:5432/home_assist"
DEFAULT_CORS_ORIGINS = ["http://localhost:5173"]
DEFAULT_APP_VERSION = "0.1.0"


class Settings(BaseSettings):
    """Runtime configuration for the Home Assist backend.

    Values are read from environment variables (or a local ``.env`` file)
    and can be overridden per deployment. ``cors_origins`` is a JSON list
    when set via the environment, e.g. ``'["http://localhost:5173"]'``.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = DEFAULT_DATABASE_URL
    cors_origins: list[str] = DEFAULT_CORS_ORIGINS
    app_version: str = DEFAULT_APP_VERSION


@lru_cache
def get_settings() -> Settings:
    """Return the application settings, cached for the process lifetime."""
    return Settings()
