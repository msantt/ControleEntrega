from sqlalchemy import select

from app.core.repository import BaseRepository
from app.modules.clientes.models import Cliente
from app.modules.pedidos.models import Pedido


class PedidoRepository(BaseRepository[Pedido]):
    model = Pedido
    search_fields = ("numero",)

    def get_by_numero(self, numero: str) -> Pedido | None:
        return self.db.scalar(select(Pedido).where(Pedido.numero == numero.strip().upper()))

    def get_for_update(self, pedido_id: int) -> Pedido | None:
        return self.db.scalar(select(Pedido).where(Pedido.id == pedido_id).with_for_update(of=Pedido))

    def list_filtered(self, skip: int, limit: int, q: str | None, status: str | None, cliente_codigo: str | None):
        from sqlalchemy import func

        stmt = select(Pedido).join(Cliente, Pedido.cliente_id == Cliente.id)
        if status:
            stmt = stmt.where(Pedido.status == status)
        if cliente_codigo:
            stmt = stmt.where(Cliente.codigo == cliente_codigo.upper())
        if q:
            like = f"%{q.strip()}%"
            stmt = stmt.where(Pedido.numero.ilike(like) | Cliente.nome.ilike(like))
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        items = self.db.scalars(stmt.order_by(Pedido.id.desc()).offset(skip).limit(limit)).unique().all()
        return list(items), total
