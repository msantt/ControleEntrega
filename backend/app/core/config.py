"""Configuração central. Tudo vem de variável de ambiente / arquivo .env."""
from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    CORS_ORIGINS: str = "http://localhost:5173"

    # primeiro admin (só usado pelo script de seed)
    ADMIN_EMAIL: str = "admin@controle.local"
    ADMIN_PASSWORD: str | None = None

    # email: "console" = não envia, mostra o link (dev) | "smtp" = envia de verdade
    EMAIL_MODE: Literal["console", "smtp"] = "console"
    FRONTEND_URL: str = "http://localhost:5173"  # base dos links enviados por email
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM: str = "ControleEntrega <no-reply@localhost>"
    SMTP_STARTTLS: bool = True

    # ponto de partida no mapa de despacho (opcional)
    FABRICA_NOME: str = "Fábrica"
    FABRICA_LAT: float | None = None
    FABRICA_LNG: float | None = None

    INVITE_EXPIRE_HOURS: int = 48
    RESET_EXPIRE_MINUTES: int = 60

    @model_validator(mode="after")
    def _smtp_completo(self):
        if self.EMAIL_MODE == "smtp" and not self.SMTP_HOST:
            raise ValueError("EMAIL_MODE=smtp exige SMTP_HOST (e normalmente SMTP_USER/SMTP_PASSWORD)")
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
