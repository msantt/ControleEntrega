"""Gera modelo-logico.html a partir dos MODELS do backend (a fonte da verdade).

Rodar de novo sempre que uma migration mudar tabelas:
    cd backend && .venv/bin/python ../docs/diagramas/gerar_modelo_logico.py
    node ../docs/diagramas/render.cjs logico

Por que gerar em vez de desenhar à mão: diagrama desenhado à mão envelhece
calado (o da v1 ainda mostrava MongoDB). Lendo o metadata do SQLAlchemy, se o
banco mudar, o desenho muda junto.
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "backend"))

import app.models  # noqa: E402,F401  (registra todas as tabelas)
from app.core.database import Base  # noqa: E402

# Onde cada tabela fica no desenho: (seção, coluna, linha). Tabela nova sem lugar cai em "Outras".
LUGAR = {
    "clientes": ("op", 1, 1), "materiais": ("op", 1, 2),
    "pedidos": ("op", 2, 1), "pedido_itens": ("op", 2, 2),
    "faturamentos": ("op", 3, 1), "entregadores": ("op", 3, 2),
    "paletes": ("op", 4, 1), "palete_eventos": ("op", 4, 2),
    "users": ("ac", 1, 1), "cargos": ("ac", 2, 1), "setores": ("ac", 3, 1),
    "cargo_permissoes": ("ac", 2, 2), "usuario_permissoes": ("ac", 1, 2), "acesso_auditoria": ("ac", 3, 2),
    "sessoes": ("seg", 1, 1), "dispositivos": ("seg", 2, 1), "email_tokens": ("seg", 1, 2), "tentativas_limite": ("seg", 2, 2),
}
DOMINIO = {"op": "operacao", "ac": "acesso", "seg": "seguranca"}
CADASTRO = {"clientes", "materiais", "entregadores"}  # cor de cadastro dentro da seção de operação
TIPO = {"INTEGER": "int", "BIGINT": "bigint", "VARCHAR": "texto", "TEXT": "texto longo", "DATETIME": "data/hora",
        "DATE": "data", "BOOLEAN": "bool", "NUMERIC": "decimal", "FLOAT": "float", "JSON": "jsonb", "JSONB": "jsonb"}
# Só estas ligações viram linha (o caminho principal); as outras FKs aparecem como "→ tabela" na coluna.
LINHAS = [("clientes", "pedidos"), ("pedidos", "pedido_itens"), ("materiais", "pedido_itens"),
          ("pedidos", "faturamentos"), ("faturamentos", "paletes"), ("entregadores", "paletes"),
          ("paletes", "palete_eventos"), ("setores", "cargos"), ("cargos", "users"), ("cargos", "cargo_permissoes"),
          ("users", "usuario_permissoes")]


def tabela_html(t) -> str:
    dom = "cadastro" if t.name in CADASTRO else DOMINIO[LUGAR.get(t.name, ("op",))[0]]
    linhas = []
    for c in t.columns:
        tipo = str(c.type).split("(")[0].upper()
        if tipo.startswith("VARCHAR"):
            tipo = "VARCHAR"
        tipo = TIPO.get(tipo, str(c.type).lower())
        if hasattr(c.type, "enums") and c.type.enums:
            tipo = "enum"
        marcas = []
        if c.primary_key:
            marcas.append('<i class="pk">PK</i>')
        for fk in c.foreign_keys:
            marcas.append(f'<i class="fk">→ {fk.column.table.name}</i>')
        opcional = " opc" if c.nullable and not c.primary_key else ""
        linhas.append(f'<li class="{opcional.strip()}"><span class="col">{html.escape(c.name)}</span>{"".join(marcas)}'
                      f'<span class="tipo">{tipo}{"?" if opcional else ""}</span></li>')
    sec, col, lin = LUGAR.get(t.name, ("op", None, None))
    pos = f' style="grid-area:{lin}/{col}"' if col else ""
    return (f'<div class="tab {dom}" id="t-{t.name}"{pos}><h3>{t.name}</h3><ul>{"".join(linhas)}</ul></div>')


def main() -> None:
    tabelas = {t.name: t for t in Base.metadata.sorted_tables}
    secoes = {"op": [], "ac": [], "seg": []}
    for nome, t in sorted(tabelas.items()):
        secoes[LUGAR.get(nome, ("op",))[0]].append(tabela_html(t))
    ligacoes = [{"de": f"t-{a}", "para": f"t-{b}", "card": ["1", "N"], "estilo": "forte" if a not in {"setores", "cargos", "users"} else ""}
                for a, b in LINHAS if a in tabelas and b in tabelas]

    modelo = (Path(__file__).parent / "modelo-logico.modelo.html").read_text(encoding="utf-8")
    saida = (modelo.replace("{{OPERACAO}}", "\n".join(secoes["op"]))
                   .replace("{{ACESSO}}", "\n".join(secoes["ac"]))
                   .replace("{{SEGURANCA}}", "\n".join(secoes["seg"]))
                   .replace("{{LIGACOES}}", json.dumps(ligacoes, ensure_ascii=False))
                   .replace("{{QTD}}", str(len(tabelas))))
    (Path(__file__).parent / "modelo-logico.html").write_text(saida, encoding="utf-8")
    print(f"modelo-logico.html gerado com {len(tabelas)} tabelas")


if __name__ == "__main__":
    main()
