from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, read from environment variables or a .env file."""

    database_url: str = "postgresql+psycopg://runai:runai@localhost:5432/runai"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7
    # Large Language Model API (Anthropic Claude). Leave the key empty to use the
    # rules-based fallback coach.
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-5-5"
    cors_origins: str = "http://localhost:5173"
    # Time zone used to decide what "today" is for plans and missed workouts.
    app_timezone: str = "Asia/Seoul"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
