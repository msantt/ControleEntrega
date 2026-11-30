from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin


class Dispositivo(Base, TimestampMixin):
    """Leitor de bipagem autorizado (coletor ou celular com o app Android).
    O token é mostrado UMA vez ao cadastrar; no banco fica só o hash."""
    __tablename__ = "dispositivos"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(80), unique=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    token_prefixo: Mapped[str] = mapped_column(String(12))  # só para o admin reconhecer qual é qual
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    ultimo_uso_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    criado_por_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    criado_por = relationship("User", lazy="joined")
