"""Runtime configuration of the service.

Every configuration value reaches the application through the single
:class:`Settings` object below. No other module reads an environment variable
directly, and the secret values are kept masked when the settings are printed.
"""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings of the service, loaded from the environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "AI Researcher"
    api_v1_prefix: str = "/api/v1"
    database_url: SecretStr = SecretStr("")
    api_key: SecretStr = SecretStr("")
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    """Return the settings of the running process."""
    return Settings()
