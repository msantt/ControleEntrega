from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, utcnow


class Setor(Base, TimestampMixin):
    __tablename__ = "setores"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(80), unique=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class Cargo(Base, TimestampMixin):
    """Cargo dentro de um setor, com nível de responsabilidade (1 = operacional … 5 = diretoria)."""
    __tablename__ = "cargos"
    __table_args__ = (UniqueConstraint("setor_id", "nome", name="uq_cargo_setor_nome"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(80))
    setor_id: Mapped[int] = mapped_column(ForeignKey("setores.id", ondelete="RESTRICT"), index=True)
    nivel: Mapped[int] = mapped_column(Integer, default=1)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)

    setor = relationship("Setor", lazy="joined")


class CargoPermissao(Base):
    """Permissões PADRÃO de um cargo."""
    __tablename__ = "cargo_permissoes"

    cargo_id: Mapped[int] = mapped_column(ForeignKey("cargos.id", ondelete="CASCADE"), primary_key=True)
    permissao: Mapped[str] = mapped_column(String(50), primary_key=True)


class UsuarioPermissao(Base):
    """EXCEÇÃO individual: concedida=True libera algo que o cargo não dá; False bloqueia algo que o cargo dá."""
    __tablename__ = "usuario_permissoes"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    permissao: Mapped[str] = mapped_column(String(50), primary_key=True)
    concedida: Mapped[bool] = mapped_column(Boolean)


class AcessoAuditoria(Base):
    """Quem mudou o quê no controle de acesso. Nunca é editada."""
    __tablename__ = "acesso_auditoria"

    id: Mapped[int] = mapped_column(primary_key=True)
    ator_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    acao: Mapped[str] = mapped_column(String(40), index=True)
    alvo: Mapped[str] = mapped_column(String(150))
    detalhe: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    ator = relationship("User", lazy="joined")
