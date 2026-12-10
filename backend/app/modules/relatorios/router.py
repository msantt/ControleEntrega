"""Relatório de faturamento (lote 2): GET /relatorios/faturamento.

Só leitura e só agregação do que já existe em /faturamentos/: por isso a
permissão é a mesma de leitura de faturamentos, `pedidos:ver` ("Ver
pedidos e NFs", a mesma do router de faturamentos). Não foi criada uma
permissão nova (`relatorios:ver`) porque o relatório não expõe nenhum
dado que o usuário já não possa ver listando as NFs — criar a chave
exigiria mudar catálogo, seed e cargos sem ganhar proteção real. Se um
dia o relatório ganhar dados restritos, aí sim vale uma permissão
própria.
"""

import csv
import io
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_permission
from app.modules.faturamentos.models import FaturamentoStatus
from app.modules.relatorios.schemas import RelatorioFaturamentoResponse
from app.modules.relatorios.service import RelatorioFaturamentoService

router = APIRouter(prefix="/relatorios", tags=["Relatórios"],
                   dependencies=[Depends(require_permission("pedidos:ver"))])

# Colunas do CSV, na mesma ordem e com os mesmos nomes dos campos JSON —
# quem baixa o CSV tem que conseguir conferir linha a linha com o JSON.
CABECALHO_CSV = ["nf", "pedido", "cliente_codigo", "cliente_nome", "emitido_em",
                 "faturado", "paletizado", "entregue", "recusado", "valor",
                 "valor_original", "status", "grupo", "quantidade_nfs"]


def _csv(relatorio: RelatorioFaturamentoResponse) -> Response:
    """Mesmos campos do JSON, em CSV. Os totais vão no rodapé como
    comentários (# ...) e não como linha de dados: uma linha "TOTAIS"
    no meio das NFs quebraria quem importa o CSV numa planilha (o nº da
    NF deixaria de ser NF) e inflaria a contagem de linhas.
    """
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(CABECALHO_CSV)
    for l in relatorio.linhas:
        w.writerow([l.nf or "", l.pedido or "", l.cliente_codigo or "", l.cliente_nome or "",
                    l.emitido_em.isoformat() if l.emitido_em else "", l.faturado, l.paletizado,
                    l.entregue, l.recusado, str(l.valor),
                    str(l.valor_original) if l.valor_original is not None else "",
                    l.status.value if l.status else "", l.grupo or "", l.quantidade_nfs])
    t = relatorio.totais
    buf.write("\n")
    buf.write(f"# TOTAIS: quantidade_nfs={t.quantidade_nfs}; valor_total={t.valor_total}; "
              f"entregues={t.entregues}; recusados={t.recusados}; canceladas={t.canceladas}; "
              f"faturado_total={t.faturado_total}; paletizado_total={t.paletizado_total}\n")
    return Response(content=buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="relatorio-faturamento.csv"'})


@router.get("/faturamento", response_model=RelatorioFaturamentoResponse)
def relatorio_faturamento(de: date | None = None, ate: date | None = None,
                          cliente_codigo: str | None = None,
                          status: FaturamentoStatus | None = None,
                          agrupar: Literal["nf", "cliente", "dia"] = Query("nf"),
                          formato: Literal["json", "csv"] = Query("json"),
                          db: Session = Depends(get_db)):
    """Relatório de faturamento por período, com filtros e totais.

    `de`/`ate` filtram pela data de emissão da NF (inclusivos).
    `agrupar=nf` (padrão) devolve uma linha por NF; `cliente` soma as NFs
    de cada cliente e `dia` soma as de cada dia. `formato=csv` devolve o
    mesmo conteúdo em CSV para abrir na planilha.
    """
    relatorio = RelatorioFaturamentoService(db).gerar(de, ate, cliente_codigo, status, agrupar)
    if formato == "csv":
        return _csv(relatorio)
    return relatorio
