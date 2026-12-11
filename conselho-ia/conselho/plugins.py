"""Plugins: ferramentas que QUALQUER IA do conselho pode usar.

Problema: cada empresa tem um formato próprio de "tool calling". Se a gente
usasse o formato nativo de cada uma, cada plugin teria que ser escrito 7 vezes.

Solução (o "menor denominador comum"): um protocolo de TEXTO que toda IA
entende, até a mais simples rodando no seu PC:

    [[PLUGIN nome: argumento]]

O orquestrador lê a resposta, acha esse padrão, executa o plugin em Python e
devolve "RESULTADO PLUGIN nome: ..." para a IA continuar o raciocínio.

Para criar um plugin novo: escreva uma função `def x(arg: str) -> str` e
decore com @plugin("nome", "descrição"). Pronto, todas as IAs passam a ver.
"""
from __future__ import annotations

import ast
import datetime as _dt
import json
import operator
import re
import urllib.request
from pathlib import Path
from typing import Callable

_REGISTRO: dict[str, tuple[str, Callable[[str], str]]] = {}
PADRAO = re.compile(r"\[\[PLUGIN\s+([\w\-]+)\s*:\s*(.*?)\]\]", re.DOTALL)
MEMORIA = Path(__file__).resolve().parent.parent / "memoria" / "notas.json"


def plugin(nome: str, descricao: str):
    def registrar(func: Callable[[str], str]):
        _REGISTRO[nome] = (descricao, func)
        return func
    return registrar


def listar() -> dict[str, str]:
    return {n: d for n, (d, _) in _REGISTRO.items()}


def manual() -> str:
    """Texto que vai no prompt de cada IA ensinando a usar os plugins."""
    linhas = "\n".join(f"- {n}: {d}" for n, d in listar().items())
    return (
        "Você pode usar plugins escrevendo EXATAMENTE `[[PLUGIN nome: argumento]]` "
        "e parando a resposta ali. Você receberá o resultado e continuará.\n"
        f"Plugins disponíveis:\n{linhas}"
    )


def extrair_chamadas(texto: str) -> list[tuple[str, str]]:
    return [(n, a.strip()) for n, a in PADRAO.findall(texto)]


def executar(nome: str, argumento: str) -> str:
    if nome not in _REGISTRO:
        return f"ERRO: plugin '{nome}' não existe. Disponíveis: {', '.join(_REGISTRO)}"
    try:
        return str(_REGISTRO[nome][1](argumento))[:4000]
    except Exception as e:  # plugin quebrado não pode derrubar o conselho
        return f"ERRO no plugin {nome}: {e}"


# ---------------------------------------------------------------- plugins base

_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
    ast.FloorDiv: operator.floordiv, ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def _calc(no):
    # Avalia SÓ matemática. Nunca use eval() com texto de IA: seria dar um
    # terminal Python para qualquer coisa que a IA (ou um prompt injection) quiser.
    if isinstance(no, ast.Constant) and isinstance(no.value, (int, float)):
        return no.value
    if isinstance(no, ast.BinOp) and type(no.op) in _OPS:
        if isinstance(no.op, ast.Pow) and abs(_calc(no.right)) > 1000:
            raise ValueError("expoente grande demais")
        return _OPS[type(no.op)](_calc(no.left), _calc(no.right))
    if isinstance(no, ast.UnaryOp) and type(no.op) in _OPS:
        return _OPS[type(no.op)](_calc(no.operand))
    raise ValueError("só números e + - * / ** % //")


@plugin("calculadora", "faz contas exatas. Ex: [[PLUGIN calculadora: (1200*4)+200]]")
def calculadora(expr: str) -> str:
    return str(_calc(ast.parse(expr, mode="eval").body))


@plugin("data_hora", "data e hora atuais. Argumento ignorado. Ex: [[PLUGIN data_hora: agora]]")
def data_hora(_: str) -> str:
    return _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S (%A)")


@plugin("buscar_web", "baixa o texto de uma URL https pública. Ex: [[PLUGIN buscar_web: https://exemplo.com]]")
def buscar_web(url: str) -> str:
    if not url.startswith("https://"):
        return "ERRO: só URLs https://"
    req = urllib.request.Request(url, headers={"User-Agent": "conselho-ia/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        html = r.read(200_000).decode("utf-8", "ignore")
    texto = re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", texto)[:4000]


@plugin("memoria_salvar", "guarda uma nota permanente. Ex: [[PLUGIN memoria_salvar: usuário prefere Python]]")
def memoria_salvar(nota: str) -> str:
    MEMORIA.parent.mkdir(exist_ok=True)
    notas = json.loads(MEMORIA.read_text("utf-8")) if MEMORIA.exists() else []
    notas.append({"quando": _dt.datetime.now().isoformat(timespec="seconds"), "nota": nota})
    MEMORIA.write_text(json.dumps(notas, ensure_ascii=False, indent=1), "utf-8")
    return "nota salva"


@plugin("memoria_ler", "lê as notas guardadas (filtro opcional). Ex: [[PLUGIN memoria_ler: python]]")
def memoria_ler(filtro: str) -> str:
    if not MEMORIA.exists():
        return "memória vazia"
    notas = json.loads(MEMORIA.read_text("utf-8"))
    f = filtro.lower().strip()
    achadas = [n for n in notas if not f or f in n["nota"].lower()]
    return "\n".join(f"{n['quando']}: {n['nota']}" for n in achadas[-30:]) or "nada encontrado"
