from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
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
    # Último login com sucesso (migration 0006). Ajuda o admin a achar conta
    # esquecida/abandonada — conta parada é conta que ninguém vigia.
    ultimo_login_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # O "save" do usuário (migration 0006): tema, página inicial, itens por
    # página... É JSONB no Postgres (JSON genérico em outros bancos) porque
    # preferência muda de formato com o tempo e não vale uma coluna por
    # opção. O FORMATO é garantido pelo schema `Preferencias` (Pydantic),
    # não pelo banco: nada entra aqui sem passar por ele.
    preferencias: Mapped[dict] = mapped_column(JSON().with_variant(JSONB(), "postgresql"), default=dict)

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


class Sessao(Base):
    """Uma sessão = um login em um PC/navegador. É o que separa "o João no PC
    da expedição" do "João no notebook da sala", e permite:
      - listar onde a pessoa está logada (Meu perfil > Sessões);
      - sair só deste PC (logout) ou derrubar todos os outros;
      - derrubar TODAS ao trocar/redefinir a senha (antes o token continuava
        valendo até expirar — limite que o README admitia).

    O JWT carrega o `jti` (id único do token). A cada requisição, `deps`
    confere se a sessão desse jti existe e não foi revogada: revogar vale
    na hora, sem esperar o token expirar. Guardamos o jti, nunca o token.
    """
    __tablename__ = "sessoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    jti: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    dispositivo: Mapped[str | None] = mapped_column(String(120))  # ex.: "Chrome no Windows" ou o nome que o PC informou
    user_agent: Mapped[str | None] = mapped_column(String(300))
    ip: Mapped[str | None] = mapped_column(String(64))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    ultimo_uso_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revogada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user = relationship("User", lazy="joined")

    @property
    def ativa(self) -> bool:
        return self.revogada_em is None and self.expira_em > utcnow()
