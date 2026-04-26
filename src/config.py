from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )

    opencode_server_url: str = Field(
        default="http://127.0.0.1:4097",
        description="Business OpenCode server URL",
    )
    opencode_username: str = Field(
        default="opencode",
        description="OpenCode server username",
    )
    opencode_password: str = Field(
        default="",
        description="OpenCode server password",
    )
    polymarket_oauth_client_id: str = Field(
        default="",
        description="Polymarket OAuth client ID",
    )
    polymarket_oauth_client_secret: str = Field(
        default="",
        description="Polymarket OAuth client secret",
    )
    database_url: str = Field(
        default="sqlite+aiosqlite:///./data/recommendations.db",
        description="Database URL",
    )
    session_ttl_seconds: int = Field(
        default=3600,
        description="Session TTL in seconds (1 hour for debugging)",
    )
    max_concurrent_sessions: int = Field(
        default=100,
        description="Maximum concurrent sessions",
    )
    log_level: str = Field(
        default="INFO",
        description="Log level",
    )
    http_proxy: str = Field(
        default="",
        description="HTTP proxy URL",
    )
    https_proxy: str = Field(
        default="",
        description="HTTPS proxy URL",
    )
    all_proxy: str = Field(
        default="",
        description="ALL_PROXY URL",
    )


def get_project_root() -> Path:
    return Path(__file__).parent.parent


def get_agents_path() -> Path:
    return get_project_root() / ".opencode" / "agents"


settings = Settings()
