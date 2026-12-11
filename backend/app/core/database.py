"""Engine, sessão e Base. Só infraestrutura de banco, nenhuma regra de negócio."""
from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import DateTime, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.core.config import get_settings

_cfg = get_settings()
# Pool dimensionado para as 40 threads do FastAPI (ver DB_* em config.py).
# O padrão do SQLAlchemy (5 + 10 = 15) era menor que isso: no teste de
# estresse, 20 telas ao vivo + bipagem esgotavam o pool e as requisições
# ficavam 30 s esperando conexão antes de dar erro.
engine = create_engine(
    _cfg.DATABASE_URL,
    pool_pre_ping=True,               # descarta conexão morta (Postgres reiniciou) sem dar erro
    pool_size=_cfg.DB_POOL_SIZE,
    max_overflow=_cfg.DB_MAX_OVERFLOW,
    pool_timeout=_cfg.DB_POOL_TIMEOUT,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
