from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, NotFound
from app.modules.faturamentos.models import Faturamento
from app.modules.faturamentos.repository import FaturamentoRepository
from app.modules.faturamentos.schemas import FaturamentoCreate
from app.modules.pedidos.models import PedidoStatus
from app.modules.pedidos.repository import PedidoRepository


class FaturamentoService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = FaturamentoRepository(db)
        self.pedidos = PedidoRepository(db)

    def get(self, nf: str) -> Faturamento:
        f = self.repo.get_by_nf(nf)
        if not f:
            raise NotFound(f"Faturamento (NF) '{nf}' não encontrado")
        return f

    def listar(self, skip, limit, q, pedido_numero):
        return self.repo.list_filtered(skip, limit, q, pedido_numero)

    def create(self, data: FaturamentoCreate) -> Faturamento:
        pedido = self.pedidos.get_by_numero(data.pedido_numero)
        if not pedido:
            raise NotFound(f"Pedido '{data.pedido_numero}' não encontrado")
        # trava a linha do pedido: duas NFs simultâneas não estouram a quantidade
        self.pedidos.get_for_update(pedido.id)
        if pedido.status == PedidoStatus.CANCELADO:
            raise Conflict("Pedido cancelado não pode ser faturado")

        faturado = self.repo.soma_faturada(pedido.id)
        saldo = pedido.quantidade_total - faturado
        if data.quantidade > saldo:
            raise Conflict(f"Quantidade excede o saldo a faturar do pedido ({saldo} un. restantes)")

        fat = Faturamento(numero_nf=data.numero_nf, pedido_id=pedido.id, quantidade=data.quantidade,
                          valor=data.valor, **({"emitido_em": data.emitido_em} if data.emitido_em else {}))
        try:
            self.repo.add(fat)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflict(f"Já existe a NF {data.numero_nf}")
        return fat

    def delete(self, nf: str) -> None:
        f = self.get(nf)
        try:
            self.repo.delete(f)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflict("NF já tem paletes gerados e não pode ser excluída")
