"""Settings, read from the environment or `.env`."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gemini_api_key: SecretStr
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_rpm: int | None = None  # optional cap on requests per minute
