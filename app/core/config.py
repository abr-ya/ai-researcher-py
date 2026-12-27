"""Runtime configuration of the service.

Every configuration value reaches the application through the single
:class:`Settings` object below. No other module reads an environment variable
directly, and the secret values are kept masked when the settings are printed.

The LLM settings default to disabled. An installation without a provider
credential starts and serves the Research API, while an enabled configuration
is validated before any provider client can be built. The TMDB settings
follow the same shape for movie data: disabled without a token, and an
enabled configuration is checked before any movie-data call.
"""

import math
from functools import lru_cache
from urllib.parse import urlsplit

from pydantic import SecretStr, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_LLM_PROVIDER = "polza"
DEFAULT_LLM_BASE_URL = "https://polza.ai/api/v1"
DEFAULT_LLM_MODEL = "deepseek/deepseek-v4.1-flash-1214"
DEFAULT_LLM_TIMEOUT_SECONDS = 30.0
DEFAULT_LLM_MAX_OUTPUT_TOKENS = 2000
SUPPORTED_LLM_PROVIDERS = frozenset({DEFAULT_LLM_PROVIDER})
DEMO_SMOKE_MAX_TIMEOUT_SECONDS = 8.0
DEMO_SMOKE_MAX_OUTPUT_TOKENS = 128
DEMO_SMOKE_MAX_PER_TESTER_ATTEMPTS = 3
DEMO_SMOKE_MAX_GLOBAL_ATTEMPTS = 20

DEFAULT_TMDB_BASE_URL = "https://api.themoviedb.org/3"
DEFAULT_TMDB_TIMEOUT_SECONDS = 5.0

_LLM_TEXT_DEFAULTS = {
    "llm_provider": DEFAULT_LLM_PROVIDER,
    "llm_base_url": DEFAULT_LLM_BASE_URL,
    "llm_model": DEFAULT_LLM_MODEL,
}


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

    llm_enabled: bool = False
    llm_provider: str = DEFAULT_LLM_PROVIDER
    llm_base_url: str = DEFAULT_LLM_BASE_URL
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = DEFAULT_LLM_MODEL
    llm_timeout_seconds: float = DEFAULT_LLM_TIMEOUT_SECONDS
    llm_max_output_tokens: int = DEFAULT_LLM_MAX_OUTPUT_TOKENS
    llm_temperature: float | None = None

    tmdb_enabled: bool = False
    tmdb_base_url: str = DEFAULT_TMDB_BASE_URL
    tmdb_read_access_token: SecretStr = SecretStr("")
    tmdb_timeout_seconds: float = DEFAULT_TMDB_TIMEOUT_SECONDS

    math_tutor_enabled: bool = False
    math_tutor_demo_allowed_origin: str = ""

    demo_session_secret: SecretStr = SecretStr("")
    demo_model_smoke_enabled: bool = False
    demo_model_smoke_allowed_origin: str = ""
    demo_model_smoke_per_tester_limit: int = DEMO_SMOKE_MAX_PER_TESTER_ATTEMPTS
    demo_model_smoke_global_limit: int = DEMO_SMOKE_MAX_GLOBAL_ATTEMPTS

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

    @field_validator("llm_provider", "llm_base_url", "llm_model", mode="before")
    @classmethod
    def _blank_llm_text_uses_the_default_unless_enabled(
        cls, value: object, info: ValidationInfo
    ) -> object:
        """Let a blank value mean the documented default for a disabled provider.

        When LLM use is enabled a blank model or endpoint is invalid and is left
        as it is, so the enabled-configuration check rejects it.
        """
        if not isinstance(value, str):
            return value
        stripped = value.strip()
        if stripped:
            return stripped
        if info.data.get("llm_enabled", False):
            return ""
        return _LLM_TEXT_DEFAULTS[info.field_name]

    @field_validator("llm_enabled", mode="before")
    @classmethod
    def _blank_llm_flag_means_disabled(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return False
        return value

    @field_validator("llm_timeout_seconds", mode="before")
    @classmethod
    def _blank_llm_timeout_means_default(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return DEFAULT_LLM_TIMEOUT_SECONDS
        return value

    @field_validator("llm_max_output_tokens", mode="before")
    @classmethod
    def _blank_llm_output_limit_means_default(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return DEFAULT_LLM_MAX_OUTPUT_TOKENS
        return value

    @field_validator("llm_temperature", mode="before")
    @classmethod
    def _blank_llm_temperature_means_unspecified(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("llm_api_key", mode="before")
    @classmethod
    def _trim_llm_api_key(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, SecretStr):
            return SecretStr(value.get_secret_value().strip())
        return value

    @field_validator("tmdb_base_url", mode="before")
    @classmethod
    def _blank_tmdb_base_url_uses_the_default_unless_enabled(
        cls, value: object, info: ValidationInfo
    ) -> object:
        """Let a blank base URL mean the official origin for disabled access.

        When TMDB access is enabled the origin is fixed, so a blank value is
        left as it is and the enabled-configuration check rejects it.
        """
        if not isinstance(value, str):
            return value
        stripped = value.strip()
        if stripped:
            return stripped
        if info.data.get("tmdb_enabled", False):
            return ""
        return DEFAULT_TMDB_BASE_URL

    @field_validator("tmdb_enabled", mode="before")
    @classmethod
    def _blank_tmdb_flag_means_disabled(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return False
        return value

    @field_validator("tmdb_timeout_seconds", mode="before")
    @classmethod
    def _blank_tmdb_timeout_means_default(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return DEFAULT_TMDB_TIMEOUT_SECONDS
        return value

    @field_validator("math_tutor_demo_allowed_origin", mode="before")
    @classmethod
    def _trim_math_demo_origin(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def _validate_math_demo_origin(self) -> "Settings":
        origin = self.math_tutor_demo_allowed_origin
        if not origin:
            return self
        try:
            parsed = urlsplit(origin)
            port = parsed.port
        except ValueError as exc:
            raise ValueError("MATH_TUTOR_DEMO_ALLOWED_ORIGIN is invalid") from exc
        exact_origin = bool(
            parsed.scheme
            and parsed.hostname
            and parsed.netloc
            and port != 0
            and not parsed.username
            and not parsed.password
            and not parsed.path
            and not parsed.query
            and not parsed.fragment
            and origin == f"{parsed.scheme}://{parsed.netloc}"
        )
        loopback_development = (
            self.app_env == "development"
            and parsed.scheme == "http"
            and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        )
        if not exact_origin or not (parsed.scheme == "https" or loopback_development):
            raise ValueError(
                "MATH_TUTOR_DEMO_ALLOWED_ORIGIN must be an exact HTTPS origin "
                "or development loopback origin"
            )
        return self

    @field_validator("demo_model_smoke_enabled", mode="before")
    @classmethod
    def _blank_demo_smoke_flag_means_disabled(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return False
        return value

    @field_validator("demo_model_smoke_allowed_origin", mode="before")
    @classmethod
    def _trim_demo_smoke_origin(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def _validate_demo_smoke_configuration(self) -> "Settings":
        if not self.demo_model_smoke_enabled:
            return self
        origin = self.demo_model_smoke_allowed_origin
        try:
            parsed = urlsplit(origin)
            port = parsed.port
        except ValueError as exc:
            raise ValueError("DEMO_MODEL_SMOKE_ALLOWED_ORIGIN is invalid") from exc
        exact_origin = bool(
            parsed.scheme
            and parsed.hostname
            and parsed.netloc
            and port != 0
            and not parsed.username
            and not parsed.password
            and not parsed.path
            and not parsed.query
            and not parsed.fragment
            and origin == f"{parsed.scheme}://{parsed.netloc}"
        )
        loopback_development = (
            self.app_env == "development"
            and parsed.scheme == "http"
            and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        )
        if not exact_origin or not (parsed.scheme == "https" or loopback_development):
            raise ValueError(
                "DEMO_MODEL_SMOKE_ALLOWED_ORIGIN must be an exact HTTPS origin "
                "or development loopback origin"
            )
        if not 1 <= self.demo_model_smoke_per_tester_limit <= DEMO_SMOKE_MAX_PER_TESTER_ATTEMPTS:
            raise ValueError("DEMO_MODEL_SMOKE_PER_TESTER_LIMIT must be between 1 and 3")
        if not 1 <= self.demo_model_smoke_global_limit <= DEMO_SMOKE_MAX_GLOBAL_ATTEMPTS:
            raise ValueError("DEMO_MODEL_SMOKE_GLOBAL_LIMIT must be between 1 and 20")
        return self

    @property
    def demo_model_smoke_timeout_seconds(self) -> float:
        """The effective provider deadline can only narrow the global setting."""
        return min(self.llm_timeout_seconds, DEMO_SMOKE_MAX_TIMEOUT_SECONDS)

    @property
    def demo_model_smoke_max_output_tokens(self) -> int:
        """The effective output bound can only narrow the global setting."""
        return min(self.llm_max_output_tokens, DEMO_SMOKE_MAX_OUTPUT_TOKENS)

    @field_validator("demo_session_secret", mode="before")
    @classmethod
    def _trim_demo_session_secret(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, SecretStr):
            return SecretStr(value.get_secret_value().strip())
        return value

    @field_validator("tmdb_read_access_token", mode="before")
    @classmethod
    def _trim_tmdb_read_access_token(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, SecretStr):
            return SecretStr(value.get_secret_value().strip())
        return value

    @field_validator("demo_session_secret", mode="after")
    @classmethod
    def _validate_demo_session_secret(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if secret and len(secret) < 32:
            raise ValueError("DEMO_SESSION_SECRET must be at least 32 characters when set")
        return value

    @model_validator(mode="after")
    def _validate_enabled_llm_configuration(self) -> "Settings":
        """Reject an enabled LLM configuration that cannot make a valid call."""
        if not self.llm_enabled:
            return self
        if self.llm_provider not in SUPPORTED_LLM_PROVIDERS:
            raise ValueError(
                "LLM_PROVIDER must be one of: " + ", ".join(sorted(SUPPORTED_LLM_PROVIDERS))
            )
        if not self.llm_api_key.get_secret_value():
            raise ValueError("LLM_API_KEY is required when LLM use is enabled")
        parsed = urlsplit(self.llm_base_url)
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("LLM_BASE_URL must be an https URL")
        if not self.llm_model:
            raise ValueError("LLM_MODEL must not be empty")
        if not math.isfinite(self.llm_timeout_seconds) or self.llm_timeout_seconds <= 0:
            raise ValueError("LLM_TIMEOUT_SECONDS must be a positive finite number")
        if self.llm_max_output_tokens <= 0:
            raise ValueError("LLM_MAX_OUTPUT_TOKENS must be a positive integer")
        if self.llm_temperature is not None and (
            not math.isfinite(self.llm_temperature) or not 0 <= self.llm_temperature <= 2
        ):
            raise ValueError("LLM_TEMPERATURE must be between 0 and 2")
        return self

    @model_validator(mode="after")
    def _validate_enabled_tmdb_configuration(self) -> "Settings":
        """Reject an enabled TMDB configuration that cannot make a valid call.

        The origin is fixed to the official HTTPS TMDB API v3 base: movie data
        must never come from a configured host, so anything other than the
        official origin is refused before a client exists.
        """
        if not self.tmdb_enabled:
            return self
        if not self.tmdb_read_access_token.get_secret_value():
            raise ValueError("TMDB_READ_ACCESS_TOKEN is required when TMDB access is enabled")
        if self.tmdb_base_url != DEFAULT_TMDB_BASE_URL:
            raise ValueError(f"TMDB_BASE_URL must be {DEFAULT_TMDB_BASE_URL}")
        if not math.isfinite(self.tmdb_timeout_seconds) or self.tmdb_timeout_seconds <= 0:
            raise ValueError("TMDB_TIMEOUT_SECONDS must be a positive finite number")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return the settings of the running process."""
    return Settings()
