from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, utcnow


class User(Base, TimestampMixin):
    """Login = email. Permissões NÃO ficam aqui: vêm do cargo + exceções individuais (módulo acesso)."""
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(150), unique=True, index=True)
    nome: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str | None] = mapped_column(String(255))  # vazio até a pessoa aceitar o convite
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    email_verificado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cargo_id: Mapped[int | None] = mapped_column(ForeignKey("cargos.id", ondelete="RESTRICT"), index=True)

    cargo = relationship("Cargo", lazy="joined")

    @property
    def pendente(self) -> bool:
        return self.email_verificado_em is None


class EmailToken(Base):
    """Link de uso único (convite ou redefinição). Guardamos só o HASH: se o banco vazar, os links não vazam."""
    __tablename__ = "email_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))  # "convite" | "reset"
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    usado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user = relationship("User", lazy="joined")
