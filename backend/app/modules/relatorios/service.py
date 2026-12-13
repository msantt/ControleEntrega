"""Regras do relatório de faturamento (lote 2).

O relatório responde, para um período: o que foi faturado, quanto virou
palete, quanto foi entregue/recusado e quanto isso vale — sem esconder as
NFs canceladas. Cancelada aparece com status CANCELADA e faturado/valor
zerados (o dinheiro foi estornado), mas continua na lista: sumir com ela
faria o relatório mentir sobre o que foi emitido no período.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.exceptions import DomainError
from app.modules.faturamentos.models import Faturamento, FaturamentoStatus
from app.modules.paletes.models import PaleteStatus
from app.modules.relatorios.repository import RelatorioFaturamentoRepository
from app.modules.relatorios.schemas import (
    RelatorioFaturamentoLinha,
    RelatorioFaturamentoResponse,
    RelatorioFaturamentoTotais,
)


class RelatorioFaturamentoService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = RelatorioFaturamentoRepository(db)

    def gerar(self, de: date | None, ate: date | None, cliente_codigo: str | None,
              status: FaturamentoStatus | None, agrupar: str) -> RelatorioFaturamentoResponse:
        # Período invertido não é "sem resultado": é erro de quem chamou.
        # Devolver lista vazia aqui esconderia um filtro digitado errado.
        if de is not None and ate is not None and de > ate:
            raise DomainError("A data inicial (de) não pode ser maior que a final (ate)")

        faturamentos = self.repo.listar_faturamentos(de, ate, cliente_codigo, status)
        por_palete = self.repo.quantidades_por_palete([f.id for f in faturamentos])
        linhas = [self._linha(f, por_palete.get(f.id, {})) for f in faturamentos]

        # Totais SEMPRE sobre as linhas detalhadas, antes de agrupar: o
        # agrupamento só muda como as linhas são apresentadas, nunca o
        # total do período.
        totais = self._totais(linhas)
        if agrupar != "nf":
            linhas = self._agrupar(linhas, agrupar)

        return RelatorioFaturamentoResponse(
            de=de, ate=ate, cliente_codigo=cliente_codigo, status=status,
            agrupar=agrupar, linhas=linhas, totais=totais)

    def _linha(self, f: Faturamento, qtd_por_status: dict[str, int]) -> RelatorioFaturamentoLinha:
        cancelada = f.status == FaturamentoStatus.CANCELADA
        # Mesma regra do resumo da NF (paletes/service.py `resumo`): palete
        # cancelado não conta como paletizado — ele já foi baixado. E
        # entregue/recusado contam só o status atual do palete (um palete
        # devolvido já passou pela recusa, mas não está mais recusado).
        paletizado = sum(q for st, q in qtd_por_status.items()
                         if st != PaleteStatus.CANCELADO.value)
        entregue = qtd_por_status.get(PaleteStatus.ENTREGUE.value, 0)
        recusado = qtd_por_status.get(PaleteStatus.RECUSADO.value, 0)
        valor_original = f.valor  # NF pode não ter valor (valor é opcional)
        if cancelada:
            # NF cancelada não soma em nada: o faturado volta ao pedido e
            # o valor é estornado. Zerar aqui (e não só no total) deixa a
            # linha coerente — uma linha "CANCELADA, R$ 400" seria lida
            # como dinheiro que entrou. O original fica em valor_original.
            faturado = paletizado = entregue = recusado = 0
            valor = Decimal("0")
        else:
            faturado = f.quantidade
            valor = valor_original or Decimal("0")
        return RelatorioFaturamentoLinha(
            nf=f.numero_nf, pedido=f.pedido.numero,
            cliente_codigo=f.pedido.cliente.codigo, cliente_nome=f.pedido.cliente.nome,
            emitido_em=f.emitido_em, faturado=faturado, paletizado=paletizado,
            entregue=entregue, recusado=recusado, valor=valor,
            valor_original=valor_original, status=f.status,
            grupo=f.numero_nf, quantidade_nfs=1)

    @staticmethod
    def _totais(linhas: list[RelatorioFaturamentoLinha]) -> RelatorioFaturamentoTotais:
        # `valor` da linha já é 0 para NF cancelada, então o valor total
        # sai certo somando as linhas — não precisa filtrar de novo aqui.
        # Somar de novo seria duplicar a regra e um dia divergir dela.
        return RelatorioFaturamentoTotais(
            quantidade_nfs=len(linhas),
            valor_total=sum((l.valor for l in linhas), Decimal("0")),
            entregues=sum(l.entregue for l in linhas),
            recusados=sum(l.recusado for l in linhas),
            canceladas=sum(1 for l in linhas if l.status == FaturamentoStatus.CANCELADA),
            faturado_total=sum(l.faturado for l in linhas),
            paletizado_total=sum(l.paletizado for l in linhas))

    @staticmethod
    def _agrupar(linhas: list[RelatorioFaturamentoLinha],
                 agrupar: str) -> list[RelatorioFaturamentoLinha]:
        """Soma as linhas detalhadas por cliente ou por dia.

        A linha agregada não tem nf/pedido/status próprios (são vários),
        então esses campos ficam None; `grupo` é a chave, e
        `quantidade_nfs` diz quantas NFs foram somadas ali. O cliente
        fica preenchido no agrupar=cliente e a data no agrupar=dia.
        """
        grupos: dict[str, list[RelatorioFaturamentoLinha]] = {}
        for linha in linhas:
            if agrupar == "cliente":
                chave = linha.cliente_codigo or linha.cliente_nome or "SEM_CLIENTE"
            else:  # dia
                chave = linha.emitido_em.isoformat() if linha.emitido_em else "SEM_DATA"
            grupos.setdefault(chave, []).append(linha)
        agregadas = []
        for chave in sorted(grupos):
            grupo = grupos[chave]
            primeira = grupo[0]
            agregadas.append(RelatorioFaturamentoLinha(
                nf=None, pedido=None,
                cliente_codigo=primeira.cliente_codigo if agrupar == "cliente" else None,
                cliente_nome=primeira.cliente_nome if agrupar == "cliente" else None,
                emitido_em=primeira.emitido_em if agrupar == "dia" else None,
                faturado=sum(l.faturado for l in grupo),
                paletizado=sum(l.paletizado for l in grupo),
                entregue=sum(l.entregue for l in grupo),
                recusado=sum(l.recusado for l in grupo),
                valor=sum((l.valor for l in grupo), Decimal("0")),
                valor_original=sum((l.valor_original or Decimal("0") for l in grupo), Decimal("0")),
                status=None, grupo=chave, quantidade_nfs=len(grupo)))
        return agregadas
