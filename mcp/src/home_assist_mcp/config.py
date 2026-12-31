"""MCP service settings loaded from environment variables and ``.env``."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_DATABASE_URL = "postgresql+psycopg://home_assist:home_assist@localhost:5432/home_assist"
DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8081
DEFAULT_PATH = "/mcp"
DEFAULT_ALLOWED_HOSTS = ["localhost:*", "127.0.0.1:*"]
DEFAULT_ALLOWED_ORIGINS = ["*"]


class McpSettings(BaseSettings):
    """Runtime configuration for the MCP server.

    ``database_url`` points at the same Postgres the backend uses. The
    network settings default to listening on every interface so the server
    is reachable from the home network. DNS-rebinding protection is off by
    default (it only matters when a browser on the public internet can
    reach the server); turn it on and narrow ``allowed_hosts`` /
    ``allowed_origins`` if you ever put it behind a public reverse proxy.

    List-valued settings are JSON when set via the environment, e.g.
    ``MCP_ALLOWED_HOSTS='["home-assist.local"]'``.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="MCP_",
        extra="ignore",
    )

    database_url: str = DEFAULT_DATABASE_URL
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    streamable_http_path: str = DEFAULT_PATH
    enable_dns_rebinding_protection: bool = False
    allowed_hosts: list[str] = DEFAULT_ALLOWED_HOSTS
    allowed_origins: list[str] = DEFAULT_ALLOWED_ORIGINS


@lru_cache
def get_settings() -> McpSettings:
    """Return the MCP settings, cached for the process lifetime."""
    return McpSettings()
