from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    database_url: str = ""
    app_secret: str = "dev-only-insecure-secret"
    supabase_url: str = ""
    supabase_jwt_secret: str = ""
    supabase_service_role_key: str = ""
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"  # only used to understand manager voice commands
    demo_date: str = ""
    cors_origins: str = "http://localhost:5173,http://localhost:5174"
    # One-click demo accounts. Turn off (false) once Supabase Auth logins are wired up.
    allow_demo_login: bool = True

    @property
    def effective_database_url(self) -> str:
        return self.database_url or f"sqlite:///{(BACKEND_DIR / 'agriflow_demo.db').as_posix()}"

    @property
    def demo_mode(self) -> bool:
        """Local SQLite demo store (safe to reset). False when pointed at Supabase/Postgres."""
        return self.effective_database_url.startswith("sqlite")

    @property
    def cors_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


def today() -> date:
    """The 'current' business date. DEMO_DATE overrides the real date for rehearsed demos."""
    s = get_settings()
    if s.demo_date:
        return date.fromisoformat(s.demo_date)
    return date.today()
