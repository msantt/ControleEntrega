from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, NotFound
from app.modules.clientes.repository import ClienteRepository
from app.modules.faturamentos.repository import FaturamentoRepository
from app.modules.materiais.repository import MaterialRepository
from app.modules.paletes.repository import PaleteRepository
from app.modules.pedidos.models import Pedido, PedidoItem, PedidoStatus
from app.modules.pedidos.repository import PedidoRepository
from app.modules.pedidos.schemas import PedidoCreate


class PedidoService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = PedidoRepository(db)
        self.clientes = ClienteRepository(db)
        self.materiais = MaterialRepository(db)
        # Cancelar um pedido precisa saber se já existe NF ou palete dele,
        # por isso o service de pedidos também usa esses dois repositórios
        # (só leitura aqui — NF e palete continuam sendo criados nos services deles).
        self.faturamentos = FaturamentoRepository(db)
        self.paletes = PaleteRepository(db)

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
            raise Conflict(f"Já existe o pedido {data.numero}") from None
        self.db.refresh(pedido)
        return pedido

    def update(self, numero: str, data: dict) -> Pedido:
        p = self.get(numero)
        for k, v in data.items():
            setattr(p, k, v)
        self.db.commit()
        return p

    def cancelar(self, numero: str) -> Pedido:
        """Cancela um pedido que ainda não saiu da fábrica.

        Por que só nesses casos: o status do pedido é DERIVADO dos paletes
        (ver pedidos/domain.py). Se o pedido já tem NF ativa ou palete que
        não foi cancelado, cancelar o pedido deixaria NF/palete órfãos —
        a NF continuaria valendo e o palete continuaria andando, mas o
        pedido diria CANCELADO. Por isso o cancelamento é recusado (409)
        nesses casos; o caminho certo é cancelar a NF / os paletes primeiro.
        NF cancelada não impede: ela já foi estornada e o saldo voltou.
        Palete cancelado também não impede: ele já foi baixado.
        """
        p = self.get(numero)
        # Trava a linha do pedido: ninguém fatura nem gera palete dele
        # no meio do cancelamento.
        self.repo.get_for_update(p.id)
        if p.status == PedidoStatus.CANCELADO:
            raise Conflict(f"Pedido {numero} já está cancelado")
        if self.faturamentos.tem_ativa(p.id):
            raise Conflict(
                "Pedido já tem NF ativa e não pode ser cancelado; "
                "cancele a NF primeiro"
            )
        # Palete "ativo" aqui é qualquer palete que não foi cancelado:
        # separado, carregado, em trânsito, entregue ou recusado/devolvido
        # ainda são trabalho em andamento ou já entregue.
        if any(s != "CANCELADO" for s in self.paletes.status_do_pedido(p.id)):
            raise Conflict(
                "Pedido já tem palete ativo e não pode ser cancelado; "
                "cancele os paletes primeiro"
            )
        p.status = PedidoStatus.CANCELADO
        self.db.commit()
        self.db.refresh(p)
        return p

    def delete(self, numero: str) -> None:
        p = self.get(numero)
        try:
            self.repo.delete(p)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflict("Pedido já tem faturamento/paletes e não pode ser excluído") from None
