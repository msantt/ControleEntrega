"""Schemas do relatório de faturamento (lote 2).

Uma linha é sempre uma NF — ou um agregado de NFs, quando o relatório é
agrupado por cliente ou por dia. Por isso quase todos os campos são
opcionais: numa linha agregada não existe "a NF" nem "o pedido", só as
somas; os campos que não fazem sentido no agregado ficam None, e `grupo`
diz o que a linha representa (o código do cliente, a data, ou o nº da NF).
"""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.core.tipos import Dinheiro
from app.modules.faturamentos.models import FaturamentoStatus


class RelatorioFaturamentoLinha(BaseModel):
    """Uma linha do relatório.

    Quantidades são sempre em UNIDADES (não nº de paletes): `faturado` é o
    que a NF cobriu, `paletizado` o que já virou palete, `entregue` e
    `recusado` o que chegou / foi recusado no cliente. Usar unidades (e
    não nº de paletes) deixa a linha comparável com o faturado: dá para
    ver de relance quanto do que foi faturado já foi entregue.
    """

    model_config = ConfigDict(from_attributes=True)

    nf: str | None = None
    pedido: str | None = None
    cliente_codigo: str | None = None
    cliente_nome: str | None = None
    emitido_em: date | None = None
    faturado: int = 0
    paletizado: int = 0
    entregue: int = 0
    recusado: int = 0
    # `valor` é o valor que CONTA no relatório: NF cancelada foi estornada,
    # então vale 0 aqui. `valor_original` guarda o valor que a NF tinha
    # quando foi emitida, para a linha não perder a informação (auditoria).
    valor: Dinheiro = Decimal("0")
    valor_original: Dinheiro | None = None
    status: FaturamentoStatus | None = None
    # Chave do agrupamento: nº da NF (agrupar=nf), código do cliente
    # (agrupar=cliente) ou data ISO (agrupar=dia).
    grupo: str | None = None
    quantidade_nfs: int = 1


class RelatorioFaturamentoTotais(BaseModel):
    """Totais do relatório, calculados sobre as NFs filtradas (ANTES de
    agrupar), para o agrupamento nunca mudar o total.

    `valor_total` soma só NF que vale: NF cancelada entra com valor 0,
    então não infla o faturamento do período com dinheiro estornado.
    `entregues` e `recusados` são unidades, iguais à soma das colunas das
    linhas.
    """

    quantidade_nfs: int
    valor_total: Dinheiro
    entregues: int
    recusados: int
    canceladas: int
    faturado_total: int
    paletizado_total: int


class RelatorioFaturamentoResponse(BaseModel):
    """Resposta JSON do relatório: os filtros usados (para o chamador
    conferir o que pediu), as linhas e os totais."""

    de: date | None = None
    ate: date | None = None
    cliente_codigo: str | None = None
    status: FaturamentoStatus | None = None
    agrupar: str = "nf"
    formato: str = "json"
    linhas: list[RelatorioFaturamentoLinha]
    totais: RelatorioFaturamentoTotais


# ======================================================================
# Relatórios de operação (entregas, produtividade, paletes parados)
# ======================================================================

class EntregaPorEntregador(BaseModel):
    """Desempenho de um entregador no período (contagem de EVENTOS no período).

    `tempo_medio_horas`: média, por palete entregue, do tempo entre a saída
    (EM_TRANSITO) e a entrega (ENTREGUE). Mede a rota, não a fila da fábrica.
    `taxa_recusa`: recusados / (entregues + recusados), de 0 a 1.
    """
    entregador_codigo: str | None
    entregador_nome: str
    carregados: int = 0
    entregues: int = 0
    recusados: int = 0
    unidades_entregues: int = 0
    tempo_medio_horas: float | None = None
    taxa_recusa: float | None = None


class RelatorioEntregas(BaseModel):
    de: date
    ate: date
    linhas: list[EntregaPorEntregador]
    total_entregues: int
    total_recusados: int
    unidades_entregues: int


class ProdutividadeUsuario(BaseModel):
    """Bipagens de UMA pessoa no período, por tipo de leitura."""
    usuario_id: int | None
    usuario_nome: str
    total: int
    por_status: dict[str, int]
    dispositivos: list[str]
    primeira: datetime | None
    ultima: datetime | None


class RelatorioProdutividade(BaseModel):
    de: date
    ate: date
    linhas: list[ProdutividadeUsuario]
    total_bipagens: int


class PaleteParado(BaseModel):
    codigo: str
    status: str
    pedido: str
    nf: str
    cliente: str
    entregador: str | None
    parado_desde: datetime
    horas_parado: float


class RelatorioParados(BaseModel):
    horas_minimas: int
    total: int
    por_status: dict[str, int]
    linhas: list[PaleteParado]
