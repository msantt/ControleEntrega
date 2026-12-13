from datetime import datetime

from sqlalchemy import delete, func, or_, select, update

from app.core.busca import ESCAPE, padrao_busca
from app.core.repository import BaseRepository
from app.modules.auth.models import EmailToken, Sessao, User


class UserRepository(BaseRepository[User]):
    model = User
    search_fields = ("email", "nome")

    def get_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email.strip().lower()))

    def list_filtered(self, skip: int, limit: int, q: str | None, status: str | None, cargo_id: int | None):
        stmt = select(User)
        if q:
            # Busca por e-mail ou nome, com `padrao_busca` (ver
            # app/core/busca.py): `%` e `_` digitados são texto literal,
            # não curinga — sem o escape, buscar por `%` devolveria
            # todos os usuários.
            like = padrao_busca(q)
            stmt = stmt.where(or_(User.email.ilike(like, escape=ESCAPE), User.nome.ilike(like, escape=ESCAPE)))
        if cargo_id:
            stmt = stmt.where(User.cargo_id == cargo_id)
        if status == "pendente":
            stmt = stmt.where(User.email_verificado_em.is_(None), User.ativo.is_(True))
        elif status == "ativo":
            stmt = stmt.where(User.email_verificado_em.is_not(None), User.ativo.is_(True))
        elif status == "inativo":
            stmt = stmt.where(User.ativo.is_(False))
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        items = self.db.scalars(stmt.order_by(User.nome).offset(skip).limit(limit)).unique().all()
        return list(items), total


class TokenRepository:
    def __init__(self, db):
        self.db = db

    def by_hash(self, h: str) -> EmailToken | None:
        return self.db.scalar(select(EmailToken).where(EmailToken.token_hash == h))

    def invalidar_pendentes(self, user_id: int, agora: datetime) -> None:
        self.db.execute(update(EmailToken).where(EmailToken.user_id == user_id, EmailToken.usado_em.is_(None))
                        .values(usado_em=agora))


class SessaoRepository:
    """SQL das sessões de login (um registro por PC/navegador logado)."""

    def __init__(self, db):
        self.db = db

    def por_jti(self, jti: str) -> Sessao | None:
        return self.db.scalar(select(Sessao).where(Sessao.jti == jti))

    def get(self, id_: int) -> Sessao | None:
        return self.db.get(Sessao, id_)

    def ativas_do_usuario(self, user_id: int, agora: datetime) -> list[Sessao]:
        stmt = (select(Sessao)
                .where(Sessao.user_id == user_id, Sessao.revogada_em.is_(None), Sessao.expira_em > agora)
                .order_by(Sessao.ultimo_uso_em.desc()))
        return list(self.db.scalars(stmt).unique().all())

    def revogar_do_usuario(self, user_id: int, agora: datetime, exceto_id: int | None = None) -> int:
        """Revoga todas as sessões abertas do usuário (menos `exceto_id`). Devolve quantas."""
        stmt = update(Sessao).where(Sessao.user_id == user_id, Sessao.revogada_em.is_(None))
        if exceto_id is not None:
            stmt = stmt.where(Sessao.id != exceto_id)
        return self.db.execute(stmt.values(revogada_em=agora)).rowcount or 0

    def limpar_antigas(self, antes_de: datetime) -> None:
        """Apaga sessões expiradas/revogadas há muito tempo: a tabela não cresce para sempre.
        (Quem fez o quê continua nos eventos e na auditoria; a sessão é só o "crachá" do login.)"""
        self.db.execute(delete(Sessao).where(Sessao.expira_em < antes_de))
