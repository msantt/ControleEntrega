"""Consultas do painel "Minha atividade" (só leitura, só do próprio usuário).

Fica no módulo auth porque responde "o que EU fiz", e só lê tabelas de
outros módulos (palete_eventos, acesso_auditoria) — nunca escreve nelas.
"""
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.tempo import FUSO, hoje_local
from app.modules.acesso.models import AcessoAuditoria
from app.modules.paletes.models import PaleteEvento


class AtividadeRepository:
    def __init__(self, db: Session):
        self.db = db

    def _bipagens(self, user_id: int):
        # "Bipagem" = mudança de status feita por alguém (de_status não nulo).
        # A criação do palete (de_status None) não é bipagem: ninguém leu QR.
        return (PaleteEvento.usuario_id == user_id, PaleteEvento.de_status.is_not(None))

    def bipagens_por_status(self, user_id: int, desde: datetime) -> dict[str, int]:
        rows = self.db.execute(
            select(PaleteEvento.para_status, func.count())
            .where(*self._bipagens(user_id), PaleteEvento.criado_em >= desde)
            .group_by(PaleteEvento.para_status)
        ).all()
        return {st: n for st, n in rows}

    def bipagens_por_dia(self, user_id: int, dias: int) -> list[tuple[date, int]]:
        """Série diária no fuso da fábrica, com zero nos dias sem bipagem
        (o gráfico precisa do dia vazio, senão "pula" o dia e engana)."""
        inicio = hoje_local() - timedelta(days=dias - 1)
        dia = func.date(func.timezone(FUSO, PaleteEvento.criado_em))
        rows = self.db.execute(
            select(dia, func.count()).where(*self._bipagens(user_id), dia >= inicio).group_by(dia)
        ).all()
        mapa = {d: n for d, n in rows}
        return [(inicio + timedelta(days=i), mapa.get(inicio + timedelta(days=i), 0)) for i in range(dias)]

    def eventos_recentes(self, user_id: int, limit: int) -> list[PaleteEvento]:
        stmt = (select(PaleteEvento).options(joinedload(PaleteEvento.palete))
                .where(*self._bipagens(user_id)).order_by(PaleteEvento.id.desc()).limit(limit))
        return list(self.db.scalars(stmt).unique().all())

    def acoes_recentes(self, user_id: int, limit: int) -> list[AcessoAuditoria]:
        stmt = (select(AcessoAuditoria).where(AcessoAuditoria.ator_id == user_id)
                .order_by(AcessoAuditoria.id.desc()).limit(limit))
        return list(self.db.scalars(stmt).unique().all())
