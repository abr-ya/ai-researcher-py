"""Shared settings for the throwaway LLM qualification scripts.

Values come from the environment, falling back to a local `.env` file at the repository root.
Nothing here is application code: no secret is printed, and no value is written anywhere.
"""

import os
import sys
from pathlib import Path

DEFAULT_BASE_URL = "https://polza.ai/api/v1"
DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash-1214"
TIMEOUT_SECONDS = 60


def enable_utf8_output() -> None:
    """Make printing non-ASCII text safe on a Windows console with a legacy code page."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8", errors="replace")


def read_setting(name: str) -> str:
    """Return a setting from the environment, or from the local `.env` file when unset."""
    value = os.environ.get(name, "").strip()
    if value:
        return value

    env_file = Path(__file__).resolve().parents[2] / ".env"
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, _, raw = line.partition("=")
            if key.strip() == name:
                return raw.strip()

    return ""


def api_key() -> str:
    """Return the LLM provider key, or an empty string when it is not configured."""
    return read_setting("LLM_API_KEY")


def base_url() -> str:
    """Return the OpenAI-compatible endpoint of the provider."""
    return (read_setting("LLM_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")


def model() -> str:
    """Return the model the scripts talk to; the default is the MVP 0.2 primary model."""
    return read_setting("LLM_MODEL") or DEFAULT_MODEL
