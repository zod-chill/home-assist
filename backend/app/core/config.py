"""Application settings loaded from environment variables and ``.env``."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_DATABASE_URL = "postgresql+psycopg://home_assist:home_assist@localhost:5432/home_assist"
DEFAULT_CORS_ORIGINS = ["http://localhost:5173"]
DEFAULT_APP_VERSION = "0.1.0"
DEFAULT_SMS_PROVIDER = "fake"
DEFAULT_SMS_FROM = ""
DEFAULT_TWILIO_ACCOUNT_SID = ""
DEFAULT_TWILIO_AUTH_TOKEN = ""
DEFAULT_WORKER_POLL_SECONDS = 30
DEFAULT_LLM_URL = "http://192.168.86.78:8080/v1"
DEFAULT_LLM_MODEL = "claude-local"
DEFAULT_SEARCH_PROVIDER = "duckduckgo"


class Settings(BaseSettings):
    """Runtime configuration for the Home Assist backend.

    Values are read from environment variables (or a local ``.env`` file)
    and can be overridden per deployment. ``cors_origins`` is a JSON list
    when set via the environment, e.g. ``'["http://localhost:5173"]'``.

    The SMS settings (``sms_provider``, ``sms_from``, ``twilio_account_sid``,
    ``twilio_auth_token``) all default so the app boots with zero external
    credentials; only sending fails. See
    ``docs/01-sms-provider-decision.md`` for the provider choice.
    ``search_provider`` names the web-search backend the topic scheduler
    queries (``duckduckgo`` by default, no API key needed).
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = DEFAULT_DATABASE_URL
    cors_origins: list[str] = DEFAULT_CORS_ORIGINS
    app_version: str = DEFAULT_APP_VERSION
    sms_provider: str = DEFAULT_SMS_PROVIDER
    sms_from: str = DEFAULT_SMS_FROM
    twilio_account_sid: str = DEFAULT_TWILIO_ACCOUNT_SID
    twilio_auth_token: str = DEFAULT_TWILIO_AUTH_TOKEN
    worker_poll_seconds: int = DEFAULT_WORKER_POLL_SECONDS
    llm_url: str = DEFAULT_LLM_URL
    llm_model: str = DEFAULT_LLM_MODEL
    search_provider: str = DEFAULT_SEARCH_PROVIDER


@lru_cache
def get_settings() -> Settings:
    """Return the application settings, cached for the process lifetime."""
    return Settings()
