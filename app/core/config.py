"""Runtime configuration of the service.

Every configuration value reaches the application through the single
:class:`Settings` object below. No other module reads an environment variable
directly, and the secret values are kept masked when the settings are printed.
"""

from functools import lru_cache

from pydantic import SecretStr, field_validator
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

    @field_validator("database_url", mode="after")
    @classmethod
    def _use_the_driver_of_the_project(cls, value: SecretStr) -> SecretStr:
        """Bring a plain PostgreSQL URL to the driver the project talks through.

        The provider of the database hands out its connection string in the plain
        PostgreSQL form, while the project talks to PostgreSQL through SQLAlchemy with
        psycopg 3. The URL has to name that driver, so the plain form is rewritten once,
        here, where the configuration contract lives.
        """
        url = value.get_secret_value()
        if url.startswith("postgresql://"):
            return SecretStr(url.replace("postgresql://", "postgresql+psycopg://", 1))
        return value


@lru_cache
def get_settings() -> Settings:
    """Return the settings of the running process."""
    return Settings()
