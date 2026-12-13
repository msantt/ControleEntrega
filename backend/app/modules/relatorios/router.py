"""Relatórios: GET /relatorios/{faturamento,entregas,produtividade,paletes-parados}.

Permissões (cada rota declara a sua):
  - faturamento     -> `pedidos:ver` (mesma leitura de /faturamentos/; não
    expõe nada que o usuário já não veja listando as NFs).
  - entregas        -> `despacho:ver` (é a visão do despacho, agregada).
  - paletes-parados -> `paletes:ver` (é uma listagem de paletes filtrada).
  - produtividade   -> `relatorios:equipe` (nível 3): mostra o desempenho
    INDIVIDUAL de colegas — dado sensível, por isso chave própria.
Todas aceitam `formato=csv` para abrir na planilha (ver exportar.py).
"""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_permission
from app.modules.faturamentos.models import FaturamentoStatus
from app.modules.relatorios.exportar import csv_response
from app.modules.relatorios.operacao import RelatorioOperacaoService
from app.modules.relatorios.schemas import (
    RelatorioEntregas,
    RelatorioFaturamentoResponse,
    RelatorioParados,
    RelatorioProdutividade,
)
from app.modules.relatorios.service import RelatorioFaturamentoService

router = APIRouter(prefix="/relatorios", tags=["Relatórios"])
Formato = Literal["json", "csv"]

# Colunas do CSV, na mesma ordem e com os mesmos nomes dos campos JSON —
# quem baixa o CSV tem que conseguir conferir linha a linha com o JSON.
CABECALHO_CSV = ["nf", "pedido", "cliente_codigo", "cliente_nome", "emitido_em",
                 "faturado", "paletizado", "entregue", "recusado", "valor",
                 "valor_original", "status", "grupo", "quantidade_nfs"]
# Ordem fixa das colunas de bipagem no CSV de produtividade (todas as etapas,
# mesmo as zeradas: planilha com colunas que mudam de mês a mês não se compara).
# AGUARDANDO aqui = reabertura (voltar o palete ao estoque).
ETAPAS = ["SEPARADO", "CARREGADO", "EM_TRANSITO", "ENTREGUE", "RECUSADO", "DEVOLVIDO", "AGUARDANDO", "CANCELADO"]


@router.get("/faturamento", response_model=RelatorioFaturamentoResponse,
            dependencies=[Depends(require_permission("pedidos:ver"))])
def relatorio_faturamento(de: date | None = None, ate: date | None = None,
                          cliente_codigo: str | None = None,
                          status: FaturamentoStatus | None = None,
                          agrupar: Literal["nf", "cliente", "dia"] = Query("nf"),
                          formato: Formato = Query("json"),
                          db: Session = Depends(get_db)):
    """Relatório de faturamento por período, com filtros e totais.

    `de`/`ate` filtram pela data de emissão da NF (inclusivos).
    `agrupar=nf` (padrão) devolve uma linha por NF; `cliente` soma as NFs
    de cada cliente e `dia` soma as de cada dia. `formato=csv` devolve o
    mesmo conteúdo em CSV para abrir na planilha.
    """
    r = RelatorioFaturamentoService(db).gerar(de, ate, cliente_codigo, status, agrupar)
    if formato == "json":
        return r
    t = r.totais
    return csv_response(
        "relatorio-faturamento.csv", CABECALHO_CSV,
        ([l.nf, l.pedido, l.cliente_codigo, l.cliente_nome, l.emitido_em, l.faturado, l.paletizado, l.entregue,
          l.recusado, l.valor, l.valor_original, l.status, l.grupo, l.quantidade_nfs] for l in r.linhas),
        [f"TOTAIS: quantidade_nfs={t.quantidade_nfs}; valor_total={t.valor_total}; entregues={t.entregues}; "
         f"recusados={t.recusados}; canceladas={t.canceladas}; faturado_total={t.faturado_total}; "
         f"paletizado_total={t.paletizado_total}"],
    )


@router.get("/entregas", response_model=RelatorioEntregas, dependencies=[Depends(require_permission("despacho:ver"))])
def relatorio_entregas(de: date | None = None, ate: date | None = None, formato: Formato = Query("json"),
                       db: Session = Depends(get_db)):
    """Por entregador: carregados, entregues, recusados, unidades, tempo médio de rota e taxa de recusa.
    Sem `de`/`ate`: últimos 30 dias."""
    r = RelatorioOperacaoService(db).entregas(de, ate)
    if formato == "json":
        return r
    return csv_response(
        f"relatorio-entregas-{r.de}-a-{r.ate}.csv",
        ["entregador_codigo", "entregador_nome", "carregados", "entregues", "recusados", "unidades_entregues",
         "tempo_medio_horas", "taxa_recusa"],
        ([l.entregador_codigo, l.entregador_nome, l.carregados, l.entregues, l.recusados, l.unidades_entregues,
          l.tempo_medio_horas, l.taxa_recusa] for l in r.linhas),
        [f"PERIODO: {r.de} a {r.ate}",
         f"TOTAIS: entregues={r.total_entregues}; recusados={r.total_recusados}; unidades_entregues={r.unidades_entregues}"],
    )


@router.get("/produtividade", response_model=RelatorioProdutividade,
            dependencies=[Depends(require_permission("relatorios:equipe"))])
def relatorio_produtividade(de: date | None = None, ate: date | None = None, formato: Formato = Query("json"),
                            db: Session = Depends(get_db)):
    """Bipagens por pessoa no período, por etapa, e em quais aparelhos. Sem `de`/`ate`: últimos 30 dias."""
    r = RelatorioOperacaoService(db).produtividade(de, ate)
    if formato == "json":
        return r
    return csv_response(
        f"relatorio-produtividade-{r.de}-a-{r.ate}.csv",
        ["usuario_nome", "total", *[e.lower() for e in ETAPAS], "dispositivos", "primeira", "ultima"],
        ([l.usuario_nome, l.total, *[l.por_status.get(e, 0) for e in ETAPAS], " | ".join(l.dispositivos),
          l.primeira, l.ultima] for l in r.linhas),
        [f"PERIODO: {r.de} a {r.ate}", f"TOTAIS: bipagens={r.total_bipagens}"],
    )


@router.get("/paletes-parados", response_model=RelatorioParados,
            dependencies=[Depends(require_permission("paletes:ver"))])
def relatorio_parados(horas: int = Query(24, ge=1, le=24 * 90), limite: int = Query(200, ge=1, le=1000),
                      formato: Formato = Query("json"), db: Session = Depends(get_db)):
    """Paletes em andamento sem movimentação há mais de `horas` (padrão 24h), do mais antigo para o mais novo."""
    r = RelatorioOperacaoService(db).parados(horas, limite)
    if formato == "json":
        return r
    return csv_response(
        f"paletes-parados-{horas}h.csv",
        ["codigo", "status", "pedido", "nf", "cliente", "entregador", "parado_desde", "horas_parado"],
        ([l.codigo, l.status, l.pedido, l.nf, l.cliente, l.entregador, l.parado_desde, l.horas_parado]
         for l in r.linhas),
        [f"TOTAL: {r.total} palete(s) parados ha mais de {horas}h"],
    )
