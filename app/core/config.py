from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    SUPABASE_URL: str
    SUPABASE_KEY: str
    APP_PASSWORD: str = ""
    CONTEST_API_URL: str
    CONTEST_API_SECRET: str
    JWT_SECRET: str
    SMTP_HOST: str
    SMTP_PORT: int = 587
    SMTP_USER: str
    SMTP_PASSWORD: str
    SMTP_FROM_EMAIL: str
    # Codeforces API credentials
    CF_API_KEY: str = ""
    CF_API_SECRET: str = ""
    # GitHub token (optional — increases rate limit from 60 to 5000 req/hr)
    GITHUB_TOKEN: str = ""
    # Production deployment & Security settings
    COOKIE_SECURE: bool = True
    COOKIE_SAMESITE: str = "none"
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://localhost:3000,http://localhost:8000"

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent.parent / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

@lru_cache()
def get_settings() -> Settings:
    return Settings()

settings = get_settings()