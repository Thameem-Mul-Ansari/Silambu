"""All settings come from environment variables or backend/.env."""
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://silambu:silambu@localhost:5432/silambu"

    # "mock" reads the built-in sample internet. "live" opens real sites and DNS.
    data_mode: str = "mock"
    # Fills the database with sample data and shows the demo accounts on the login page.
    demo: bool = True

    jwt_secret: str = ""
    session_hours: int = 8
    cookie_secure: bool = False  # set true when served over HTTPS

    ollama_url: str = "http://localhost:11434"
    chat_model: str = "gemma4:12b"
    decision_model: str = "clef-flash"
    embed_model: str = "bge-m3"
    ai_enabled: bool = True
    ai_timeout: float = 120

    storage_dir: Path = BACKEND_DIR / "storage"
    max_upload_mb: int = 20
    monitor_minutes: int = 0  # 0 = only when an officer presses "Check now"

    @property
    def is_mock(self) -> bool:
        return self.data_mode != "live"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.storage_dir.mkdir(parents=True, exist_ok=True)
    if not s.jwt_secret:
        # Create one secret per installation so that nobody ships a shared default.
        f = s.storage_dir / ".jwt_secret"
        if not f.exists():
            f.write_text(secrets.token_urlsafe(48))
            f.chmod(0o600)
        s.jwt_secret = f.read_text().strip()
    return s
