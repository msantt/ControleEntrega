from sqlalchemy import delete as sa_delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, NotFound
from app.modules.faturamentos.models import Faturamento, FaturamentoStatus
from app.modules.faturamentos.repository import FaturamentoRepository
from app.modules.faturamentos.schemas import FaturamentoCreate
from app.modules.paletes.models import Palete, PaleteStatus
from app.modules.paletes.repository import PaleteRepository
from app.modules.pedidos.models import PedidoStatus
from app.modules.pedidos.repository import PedidoRepository


class FaturamentoService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = FaturamentoRepository(db)
        self.pedidos = PedidoRepository(db)
        # Cancelar/excluir NF precisa saber se há palete dela em andamento.
        self.paletes = PaleteRepository(db)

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

        # soma_faturada só conta NF ATIVA (ver repository): NF cancelada
        # já devolveu o saldo, então a quantidade dela pode ser faturada
        # de novo numa NF nova.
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
            raise Conflict(f"Já existe a NF {data.numero_nf}") from None
        return fat

    def cancelar(self, nf: str, motivo: str) -> Faturamento:
        """Cancela (estorna) uma NF, sem apagar o registro dela.

        Por que cancelar em vez de excluir: a NF é um documento fiscal —
        apagar some com o rastro do que foi faturado. Cancelar mantém a NF
        no histórico com status CANCELADA e motivo, e devolve o saldo ao
        pedido (a soma faturada passa a ignorá-la).
        Regra: só cancela se não houver palete ativo da NF. Palete ativo é
        qualquer um que não foi cancelado — se tem palete separado, carregado,
        em trânsito ou entregue, a NF já virou trabalho real e não pode
        simplesmente sumir; cancele os paletes primeiro.
        """
        f = self._travar(nf)
        if f.status == FaturamentoStatus.CANCELADA:
            raise Conflict(f"NF {nf} já está cancelada")
        if self.paletes.tem_ativo(f.id):
            raise Conflict(
                "NF já tem palete ativo e não pode ser cancelada; "
                "cancele os paletes primeiro"
            )
        f.status = FaturamentoStatus.CANCELADA
        f.motivo_cancelamento = motivo.strip()
        self.db.commit()
        self.db.refresh(f)
        return f

    def _travar(self, nf: str):
        """Busca a NF e trava o PEDIDO dela (mesma trava de faturar, gerar
        paletes e bipar). Sem isso, cancelar a NF enquanto alguém gera os
        paletes dela deixava NF CANCELADA com palete ativo: a checagem
        "tem palete ativo?" não enxergava os paletes ainda não commitados."""
        f = self.get(nf)
        self.pedidos.get_for_update(f.pedido_id)
        self.db.refresh(f)
        return f

    def delete(self, nf: str) -> None:
        f = self._travar(nf)
        # Antes: qualquer palete travava a exclusão. Agora só palete ativo
        # trava — NF que só tem palete cancelado pode ser excluída (ex.:
        # NF criada por engano, paletes gerados e logo cancelados).
        if self.paletes.tem_ativo(f.id):
            raise Conflict("NF já tem palete ativo e não pode ser excluída")
        try:
            # Apaga os paletes cancelados junto: a FK paletes.faturamento_id
            # é RESTRICT, então o banco não deixaria excluir a NF enquanto
            # existisse qualquer palete apontando para ela. Palete cancelado
            # já é lixo operacional; o caminho que preserva auditoria é
            # cancelar a NF (que mantém tudo), não excluir.
            self.db.execute(
                sa_delete(Palete).where(
                    Palete.faturamento_id == f.id,
                    Palete.status == PaleteStatus.CANCELADO,
                )
            )
            self.repo.delete(f)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflict("NF já tem paletes gerados e não pode ser excluída") from None
