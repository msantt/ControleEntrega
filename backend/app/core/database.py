"""Engine, sessão e Base. Só infraestrutura de banco, nenhuma regra de negócio."""
from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import DateTime, create_engine, make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.core.config import get_settings

_cfg = get_settings()
# Pool por processo = a fatia dele do orçamento de conexões (ver config.py):
#   1 processo  -> 40 conexões (10 fixas + 30 no pico) = as 40 threads do FastAPI
#   4 processos -> 20 cada (10 + 10) = 80 no total, dentro das 100 do Postgres
# O padrão do SQLAlchemy (5 + 10 = 15) era pequeno demais: no teste de
# estresse, 20 telas ao vivo + bipagem esgotavam o pool e as requisições
# ficavam 30 s esperando conexão antes de dar erro.
_por_processo = _cfg.conexoes_por_processo
_fixas = _cfg.DB_POOL_SIZE if _cfg.DB_POOL_SIZE is not None else min(10, _por_processo)
_extras = _cfg.DB_MAX_OVERFLOW if _cfg.DB_MAX_OVERFLOW is not None else max(0, _por_processo - _fixas)
engine = create_engine(
    _cfg.DATABASE_URL,
    pool_pre_ping=True,               # descarta conexão morta (Postgres reiniciou) sem dar erro
    pool_size=_fixas,
    max_overflow=_extras,
    pool_timeout=_cfg.DB_POOL_TIMEOUT,
)
POOL_MAXIMO = _fixas + _extras  # o lifespan alinha o nº de threads a isto
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def dsn_libpq(url: str) -> str | None:
    """URL do SQLAlchemy (postgresql+psycopg://...) -> URL que o psycopg puro
    aceita (postgresql://...), para a conexão do LISTEN. Outro banco: None."""
    u = make_url(url)
    if not u.drivername.startswith("postgresql"):
        return None
    return u.set(drivername="postgresql").render_as_string(hide_password=False)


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
