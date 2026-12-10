"""Consultas do relatório de faturamento (lote 2).

Só leitura: o relatório nunca escreve nada — por isso este repository só
tem SELECTs. Segue o padrão do repo (router → service → repository →
models): o SQL mora aqui, e o service só combina os resultados.
"""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.clientes.models import Cliente
from app.modules.faturamentos.models import Faturamento, FaturamentoStatus
from app.modules.paletes.models import Palete
from app.modules.pedidos.models import Pedido


class RelatorioFaturamentoRepository:
    def __init__(self, db: Session):
        self.db = db

    def listar_faturamentos(self, de: date | None, ate: date | None,
                            cliente_codigo: str | None,
                            status: FaturamentoStatus | None) -> list[Faturamento]:
        """NFs do relatório, já com pedido e cliente carregados.

        O filtro de NF cancelada NÃO exclui nada por padrão: sem
        `status=`, cancelada aparece junto (é o ponto do relatório — uma
        NF estornada continua no histórico, só não conta no valor).
        `de`/`ate` são inclusivos e comparam `emitido_em`, a data em que
        a NF foi emitida, não a de criação do pedido.
        """
        stmt = (select(Faturamento)
                .join(Pedido, Faturamento.pedido_id == Pedido.id)
                .join(Cliente, Pedido.cliente_id == Cliente.id))
        if de is not None:
            stmt = stmt.where(Faturamento.emitido_em >= de)
        if ate is not None:
            stmt = stmt.where(Faturamento.emitido_em <= ate)
        if cliente_codigo:
            stmt = stmt.where(Cliente.codigo == cliente_codigo.strip().upper())
        if status is not None:
            stmt = stmt.where(Faturamento.status == status)
        # Ordem cronológica (e nº da NF no desempate): relatório se lê do
        # passado para o presente, ao contrário das listagens (id desc).
        return list(self.db.scalars(
            stmt.order_by(Faturamento.emitido_em, Faturamento.numero_nf)).unique().all())

    def quantidades_por_palete(self, faturamento_ids: list[int]) -> dict[int, dict[str, int]]:
        """Unidades por NF e por status de palete, numa única query GROUP BY.

        Uma query só (e não uma por NF) porque o relatório pode cobrir
        muitas NFs — N+1 aqui deixaria a tela lenta no mês cheio. O
        retorno é {faturamento_id: {status: unidades}}; NF sem palete
        não aparece no mapa e conta como zero em tudo.
        """
        if not faturamento_ids:
            return {}
        rows = self.db.execute(
            select(Palete.faturamento_id, Palete.status,
                   func.coalesce(func.sum(Palete.quantidade), 0))
            .where(Palete.faturamento_id.in_(faturamento_ids))
            .group_by(Palete.faturamento_id, Palete.status)
        ).all()
        out: dict[int, dict[str, int]] = {}
        for fid, st, qtd in rows:
            out.setdefault(fid, {})[st.value] = int(qtd)
        return out
