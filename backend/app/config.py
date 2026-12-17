"""Configuración centralizada leída de variables de entorno (.env)."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    database_url: str
    test_database_url: str | None = None
    jwt_secret: str
    jwt_expires_minutes: int = 480
    session_idle_minutes: int = 30
    seed_password: str = "BioRescate2026!"
    cors_origins: str = "https://localhost:5173"
    # HU-37: llave AES-256 para el cifrado en reposo (python -m app.crypto genera una)
    data_key: str
    # HU-37: rechaza peticiones que no lleguen cifradas (directas o detrás de un proxy TLS)
    https_only: bool = True
    ssl_certfile: str = "certs/biorescate-cert.pem"
    ssl_keyfile: str = "certs/biorescate-key.pem"

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
