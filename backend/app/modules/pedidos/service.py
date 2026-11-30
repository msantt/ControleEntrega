from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, NotFound
from app.modules.clientes.repository import ClienteRepository
from app.modules.materiais.repository import MaterialRepository
from app.modules.pedidos.models import Pedido, PedidoItem
from app.modules.pedidos.repository import PedidoRepository
from app.modules.pedidos.schemas import PedidoCreate


class PedidoService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = PedidoRepository(db)
        self.clientes = ClienteRepository(db)
        self.materiais = MaterialRepository(db)

    def get(self, numero: str) -> Pedido:
        p = self.repo.get_by_numero(numero)
        if not p:
            raise NotFound(f"Pedido '{numero}' não encontrado")
        return p

    def listar(self, skip, limit, q, status, cliente_codigo):
        return self.repo.list_filtered(skip, limit, q, status, cliente_codigo)

    def create(self, data: PedidoCreate) -> Pedido:
        cliente = self.clientes.get_by_codigo(data.cliente_codigo)
        if not cliente:
            raise NotFound(f"Cliente '{data.cliente_codigo}' não encontrado")
        if not cliente.ativo:
            raise Conflict("Cliente inativo")

        vistos: set[str] = set()
        itens: list[PedidoItem] = []
        for it in data.itens:
            cod = it.material_codigo.strip().upper()
            if cod in vistos:
                raise Conflict(f"Material {cod} repetido no pedido; some as quantidades em um item só")
            vistos.add(cod)
            mat = self.materiais.get_by_codigo(cod)
            if not mat:
                raise NotFound(f"Material '{cod}' não encontrado")
            if not mat.ativo:
                raise Conflict(f"Material {cod} está inativo")
            itens.append(PedidoItem(material_id=mat.id, quantidade=it.quantidade))

        pedido = Pedido(numero=data.numero, cliente_id=cliente.id, observacao=data.observacao, itens=itens)
        try:
            self.repo.add(pedido)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflict(f"Já existe o pedido {data.numero}")
        self.db.refresh(pedido)
        return pedido

    def update(self, numero: str, data: dict) -> Pedido:
        p = self.get(numero)
        for k, v in data.items():
            setattr(p, k, v)
        self.db.commit()
        return p

    def delete(self, numero: str) -> None:
        p = self.get(numero)
        try:
            self.repo.delete(p)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflict("Pedido já tem faturamento/paletes e não pode ser excluído")
