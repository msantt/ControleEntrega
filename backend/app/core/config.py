"""Configuração central. Tudo vem de variável de ambiente / arquivo .env.

Regra de ouro: segredo (senha do banco, SECRET_KEY, senha SMTP) NUNCA fica
no código nem no git — só no `.env` de cada instalação. O `.env.example`
mostra o formato; o instalador gera o `.env` com uma SECRET_KEY aleatória.
"""
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ (pasta onde ficam o .env, o alembic.ini e a pasta app/)
BACKEND_DIR = Path(__file__).resolve().parents[2]

# Valores de exemplo que já estiveram no .env.example: se alguém copiou e
# não trocou, a chave que assina os tokens é PÚBLICA (está no GitHub) e
# qualquer um forjaria um login. Por isso recusamos subir com elas.
_CHAVES_DE_EXEMPLO = {"troque-por-um-valor-longo-e-aleatorio", "changeme", "secret", "troque"}


class Settings(BaseSettings):
    # O .env é procurado na pasta do backend (e não na pasta de onde o
    # comando foi rodado): o launcher/instalador pode chamar de qualquer lugar.
    model_config = SettingsConfigDict(env_file=(".env", BACKEND_DIR / ".env"), extra="ignore")

    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    # Processos do servidor (uvicorn --workers). Cada processo usa 1 núcleo
    # de CPU; o launcher lê este valor. Com mais de 1, o tempo real e o
    # bloqueio de login passam pelo Postgres (já é assim; ver core/events.py).
    WORKERS: int = Field(default=1, ge=1, le=16)

    # Conexões com o Postgres (ver core/database.py). O Postgres aceita 100
    # por padrão; DB_MAX_CONEXOES é a fatia do sistema, DIVIDIDA entre os
    # processos (deixa folga para backup, pgAdmin e migrations).
    DB_MAX_CONEXOES: int = 80
    DB_POOL_SIZE: int | None = None      # vazio = calculado (conexões sempre abertas por processo)
    DB_MAX_OVERFLOW: int | None = None   # vazio = calculado (extras no pico, por processo)
    DB_POOL_TIMEOUT: int = 10            # segundos esperando conexão antes de responder 503

    @property
    def conexoes_por_processo(self) -> int:
        """Máx. de conexões de UM processo: a fatia dele, até 40 (as threads do FastAPI)."""
        return max(5, min(40, self.DB_MAX_CONEXOES // self.WORKERS))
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

    # Servir o front (frontend/dist) pelo próprio backend: 1 processo, 1 porta.
    # É o que permite instalar o app nos outros PCs apontando só para
    # http://SERVIDOR:8000. Vazio = procura ../frontend/dist automaticamente.
    FRONTEND_DIST: str | None = None
    SERVIR_FRONTEND: bool = True

    @field_validator("SECRET_KEY")
    @classmethod
    def _chave_forte(cls, v: str) -> str:
        if v.strip().lower() in _CHAVES_DE_EXEMPLO or len(v) < 32:
            raise ValueError(
                "SECRET_KEY fraca ou de exemplo. Gere uma com: "
                'python -c "import secrets;print(secrets.token_urlsafe(48))" e coloque no backend/.env'
            )
        return v

    @property
    def frontend_dist_path(self) -> Path:
        return Path(self.FRONTEND_DIST) if self.FRONTEND_DIST else BACKEND_DIR.parent / "frontend" / "dist"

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
