from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, lazyload, selectinload

from app.modules.clientes.models import Cliente
from app.modules.faturamentos.models import Faturamento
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
        # O card do mapa lê p.pedido.numero, p.faturamento.numero_nf,
        # p.pedido.cliente.nome e p.entregador.nome de cada palete: mesmo
        # padrão do lote 3 (joinedload explícito), para a coluna vir num
        # número fixo de queries, não 1 por palete.
        stmt = (select(Palete).where(Palete.status == status)
                .options(joinedload(Palete.pedido).joinedload(Pedido.cliente),
                         joinedload(Palete.pedido).lazyload(Pedido.itens),  # o card não mostra itens
                         joinedload(Palete.faturamento).lazyload(Faturamento.pedido),
                         joinedload(Palete.entregador))
                .order_by(Palete.updated_at.desc()).limit(limit))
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
        # N+1 REAL que existia aqui: PaleteEvento.palete é lazy="select"
        # (padrão — o modelo não declara lazy para ele), e o feed lê
        # e.palete.codigo, e.palete.pedido.numero,
        # e.palete.faturamento.numero_nf e e.palete.pedido.cliente.nome de
        # cada evento. Antes, N eventos no feed = N queries só para buscar
        # o palete de cada um (mais as do pedido/cliente/NF). Agora o
        # palete vem com selectinload (1 query extra fixa para o feed
        # todo) e pedido/cliente/NF com joinedload dentro dela. Os
        # relacionamentos do próprio evento (usuario, dispositivo) já são
        # lazy="joined" no modelo e vêm na query principal.
        stmt = (select(PaleteEvento)
                .options(selectinload(PaleteEvento.palete).joinedload(Palete.pedido).joinedload(Pedido.cliente),
                         selectinload(PaleteEvento.palete).joinedload(Palete.pedido).lazyload(Pedido.itens),
                         selectinload(PaleteEvento.palete).joinedload(Palete.faturamento).lazyload(Faturamento.pedido))
                .order_by(PaleteEvento.id.desc()).limit(limit))
        return list(self.db.scalars(stmt).unique().all())
