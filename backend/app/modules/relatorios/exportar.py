"""Exportação de relatório em CSV (um helper só para todos os relatórios).

Padrão de TODOS os CSVs do sistema:
  - 1ª linha = cabeçalho com os MESMOS nomes dos campos do JSON (dá para
    conferir linha a linha um contra o outro);
  - uma linha de dados por item, separador vírgula, ponto decimal (formato
    "de máquina": abre em qualquer ferramenta e importa sem ambiguidade);
  - totais no rodapé como comentário `# ...`, nunca como linha de dados
    (uma linha "TOTAL" no meio quebraria quem soma a coluna na planilha).
O front acrescenta o BOM UTF-8 ao salvar, para o Excel abrir os acentos certo.
"""
import csv
import io
from collections.abc import Iterable, Sequence

from fastapi.responses import Response


def _celula(v) -> str:
    if v is None:
        return ""
    if hasattr(v, "isoformat"):  # date/datetime
        return v.isoformat()
    if hasattr(v, "value"):  # Enum
        return str(v.value)
    return str(v)


def csv_response(nome_arquivo: str, cabecalho: Sequence[str], linhas: Iterable[Sequence],
                 rodape: Iterable[str] = ()) -> Response:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(cabecalho)
    for linha in linhas:
        w.writerow([_celula(v) for v in linha])
    rodape = list(rodape)
    if rodape:
        buf.write("\n")
        for r in rodape:
            buf.write(f"# {r}\n")
    return Response(content=buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{nome_arquivo}"'})
