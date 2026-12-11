"""Ponto de entrada.

    python main.py                 # abre a interface web em http://localhost:8765
    python main.py --cli           # conversa pelo terminal
    python main.py --demo          # modo de teste com IAs falsas (sem chave, sem custo)
    python main.py --admin gemini  # escolhe quem é a administradora
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from conselho import Conselho

RAIZ = Path(__file__).resolve().parent

CORES = {"etapa": "\033[95m", "pensando": "\033[90m", "resposta": "\033[36m",
         "plugin": "\033[33m", "erro": "\033[31m", "final": "\033[92m"}


def config_demo() -> dict:
    return {"administradora": "chefa", "rodadas_de_debate": 1, "membros": [
        {"nome": "chefa", "provedor": "eco", "modelo": "eco", "persona": "administradora"},
        {"nome": "otimista", "provedor": "eco", "modelo": "eco", "persona": "vê oportunidades"},
        {"nome": "critico", "provedor": "eco", "modelo": "eco", "persona": "acha falhas"},
        {"nome": "engenheiro", "provedor": "eco", "modelo": "eco", "persona": "pensa em código"},
    ]}


async def cli(c: Conselho, verboso: bool) -> None:
    print(f"Conselho ativo: {', '.join(c.ativos)} | administradora: {c.admin_nome}")
    print("Comandos: /admin <nome>  /direto <msg>  /status  /sair\n")
    async def ev(e: dict):
        t = e["tipo"]
        if t == "final" or (not verboso and t not in ("etapa", "erro", "plugin")):
            return
        corpo = e.get("texto") or f"{e.get('plugin')}({e.get('argumento')}) -> {e.get('resultado')}"
        print(f"{CORES.get(t, '')}[{e.get('etapa', '')}] {e.get('membro', '')}: {corpo}\033[0m")
    while True:
        try:
            txt = input("\033[1mvocê> \033[0m").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not txt:
            continue
        if txt == "/sair":
            break
        if txt == "/status":
            print(json.dumps(c.status(), ensure_ascii=False, indent=1)); continue
        if txt.startswith("/admin "):
            try:
                c.trocar_admin(txt.split(maxsplit=1)[1]); print("administradora:", c.admin_nome)
            except ValueError as err:
                print(err)
            continue
        modo = "direto" if txt.startswith("/direto ") else "conselho"
        txt = txt.removeprefix("/direto ")
        try:
            final = await c.perguntar(txt, ev, modo)
            print(f"\n\033[92m{c.admin_nome}>\033[0m {final}\n")
        except Exception as err:
            print("\033[31mERRO:\033[0m", err)


def main() -> None:
    p = argparse.ArgumentParser(description="Conselho de IAs")
    p.add_argument("--cli", action="store_true")
    p.add_argument("--demo", action="store_true", help="IAs falsas, offline")
    p.add_argument("--admin")
    p.add_argument("--quieto", action="store_true", help="CLI sem mostrar os bastidores")
    p.add_argument("--porta", type=int, default=8765)
    a = p.parse_args()

    c = Conselho(config_demo()) if a.demo else Conselho.de_arquivo(RAIZ / "config.json")
    if a.admin:
        c.trocar_admin(a.admin)
    if not c.ativos:
        raise SystemExit("Nenhuma IA ativa: copie .env.example para .env e preencha ao menos uma chave "
                         "(ou rode com --demo).")
    if a.cli:
        asyncio.run(cli(c, not a.quieto))
    else:
        import uvicorn
        from conselho.servidor import criar_app
        print(f"Abra http://localhost:{a.porta}")
        uvicorn.run(criar_app(c), host="127.0.0.1", port=a.porta, log_level="warning")


if __name__ == "__main__":
    main()
