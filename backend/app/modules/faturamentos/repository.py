from sqlalchemy import func, select

from app.core.repository import BaseRepository
from app.modules.faturamentos.models import Faturamento, FaturamentoStatus
from app.modules.pedidos.models import Pedido


class FaturamentoRepository(BaseRepository[Faturamento]):
    model = Faturamento
    search_fields = ("numero_nf",)

    def get_by_nf(self, nf: str) -> Faturamento | None:
        return self.db.scalar(select(Faturamento).where(Faturamento.numero_nf == nf.strip().upper()))

    def soma_faturada(self, pedido_id: int) -> int:
        # Só NF ATIVA conta no saldo: NF cancelada foi estornada, então a
        # quantidade dela volta para o pedido e pode ser faturada de novo.
        # Sem este filtro, cancelar uma NF não devolveria o saldo.
        return self.db.scalar(
            select(func.coalesce(func.sum(Faturamento.quantidade), 0)).where(
                Faturamento.pedido_id == pedido_id,
                Faturamento.status != FaturamentoStatus.CANCELADA,
            )
        ) or 0

    def tem_ativa(self, pedido_id: int) -> bool:
        """True se o pedido tem ao menos uma NF que ainda vale.

        Usado pelo cancelamento de pedido: NF cancelada não impede o
        cancelamento do pedido, porque ela já foi estornada.
        """
        return self.db.scalar(
            select(Faturamento.id).where(
                Faturamento.pedido_id == pedido_id,
                Faturamento.status != FaturamentoStatus.CANCELADA,
            ).limit(1)
        ) is not None

    def list_filtered(self, skip: int, limit: int, q: str | None, pedido_numero: str | None):
        stmt = select(Faturamento).join(Pedido, Faturamento.pedido_id == Pedido.id)
        if pedido_numero:
            stmt = stmt.where(Pedido.numero == pedido_numero.strip().upper())
        if q:
            stmt = stmt.where(Faturamento.numero_nf.ilike(f"%{q.strip()}%") | Pedido.numero.ilike(f"%{q.strip()}%"))
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        items = self.db.scalars(stmt.order_by(Faturamento.id.desc()).offset(skip).limit(limit)).unique().all()
        return list(items), total
