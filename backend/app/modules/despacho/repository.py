from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.clientes.models import Cliente
from app.modules.paletes.models import Palete, PaleteEvento, PaleteStatus
from app.modules.pedidos.models import Pedido

BRT = timezone(timedelta(hours=-3))


class DespachoRepository:
    def __init__(self, db: Session):
        self.db = db

    def agregado_status(self) -> dict[str, tuple[int, int]]:
        rows = self.db.execute(
            select(Palete.status, func.count(), func.coalesce(func.sum(Palete.quantidade), 0)).group_by(Palete.status)
        ).all()
        return {s.value: (n, int(q)) for s, n, q in rows}

    def por_cliente(self, desde: datetime) -> list[tuple[int, str, int, int]]:
        """(cliente_id, status, nº paletes, unidades) do que está em movimento: tudo que não foi entregue/cancelado
        + o que foi entregue desde `desde` (para o mapa não acumular a história inteira)."""
        recente = (Palete.status != PaleteStatus.ENTREGUE) | (Palete.updated_at >= desde)
        rows = self.db.execute(
            select(Pedido.cliente_id, Palete.status, func.count(), func.coalesce(func.sum(Palete.quantidade), 0))
            .join(Pedido, Pedido.id == Palete.pedido_id)
            .where(Palete.status != PaleteStatus.CANCELADO, recente)
            .group_by(Pedido.cliente_id, Palete.status)
        ).all()
        return [(c, s.value, n, int(q)) for c, s, n, q in rows]

    def clientes_por_id(self, ids: list[int]) -> list[Cliente]:
        return list(self.db.scalars(select(Cliente).where(Cliente.id.in_(ids))).all()) if ids else []

    def coluna(self, status: PaleteStatus, limit: int) -> list[Palete]:
        stmt = select(Palete).where(Palete.status == status).order_by(Palete.updated_at.desc()).limit(limit)
        return list(self.db.scalars(stmt).unique().all())

    def pedidos_por_status(self) -> dict[str, int]:
        rows = self.db.execute(select(Pedido.status, func.count()).group_by(Pedido.status)).all()
        return {s.value: n for s, n in rows}

    def serie_diaria(self, dias: int) -> list[dict]:
        hoje = datetime.now(BRT).date()
        inicio = hoje - timedelta(days=dias - 1)
        dia = func.date(func.timezone("America/Sao_Paulo", PaleteEvento.criado_em))
        rows = self.db.execute(
            select(dia, PaleteEvento.para_status, func.count())
            .where(PaleteEvento.para_status.in_(["ENTREGUE", "RECUSADO"]), dia >= inicio)
            .group_by(dia, PaleteEvento.para_status)
        ).all()
        mapa: dict[date, dict[str, int]] = {}
        for d, st, n in rows:
            mapa.setdefault(d, {})[st] = n
        out = []
        for i in range(dias):
            d = inicio + timedelta(days=i)
            m = mapa.get(d, {})
            out.append({"dia": d.isoformat(), "entregues": m.get("ENTREGUE", 0), "recusados": m.get("RECUSADO", 0)})
        return out

    def feed(self, limit: int) -> list[PaleteEvento]:
        stmt = select(PaleteEvento).order_by(PaleteEvento.id.desc()).limit(limit)
        return list(self.db.scalars(stmt).unique().all())
