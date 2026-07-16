"""Application configuration via pydantic-settings."""

from functools import lru_cache
from typing import Literal
from urllib.parse import quote

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Immutable application settings loaded from environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Literal["development", "staging", "production"] = "development"
    app_name: str = "AutoDBA"
    app_port: int = 8000
    app_host: str = "0.0.0.0"

    database_url: str = Field(
        default="postgresql+asyncpg://autodba:autodba@metadata-db:5432/autodba",
        description="Metadata database connection URL",
    )
    metadata_db_password: SecretStr = Field(default=SecretStr("autodba"))

    secret_key: SecretStr = Field(default=SecretStr("development-only-change-me"))
    api_token: SecretStr = Field(default=SecretStr("development-token"))
    authentication_enabled: bool = True
    log_level: str = "INFO"

    postgres_connect_timeout: int = 30
    postgres_metadata_timeout: int = 10
    postgres_explain_timeout: int = 60
    postgres_ssl_mode: str = "prefer"
    external_pool_size: int = Field(default=5, ge=1, le=20)
    external_pool_overflow: int = Field(default=5, ge=0, le=20)
    external_pool_limit: int = Field(default=32, ge=1, le=128)

    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://localhost",
            "http://127.0.0.1:5173",
        ],
        description="Allowed origins for CORS. Set via CORS_ORIGINS env var as JSON list.",
    )

    api_v1_prefix: str = "/api/v1"

    default_page_size: int = 20
    max_page_size: int = 100

    @property
    def is_production(self) -> bool:
        """Whether production-only security checks must be enforced."""
        return self.app_env == "production"

    @property
    def resolved_database_url(self) -> str:
        """Inject the separately configured metadata password when the URL leaves it blank."""

        if ":@" not in self.database_url:
            return self.database_url
        password = quote(self.metadata_db_password.get_secret_value(), safe="")
        return self.database_url.replace(":@", f":{password}@", 1)


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
