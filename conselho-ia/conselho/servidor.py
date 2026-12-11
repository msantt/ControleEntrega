"""Servidor web: a "sala de reunião" que você abre no navegador.

WebSocket em vez de HTTP comum porque a reunião acontece AO VIVO: o servidor
vai empurrando eventos (fulano pensando, fulano respondeu, plugin rodou...)
enquanto as IAs trabalham, em vez de você esperar 1 minuto olhando pro nada.
"""
from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from .conselho import Conselho

WEB = Path(__file__).resolve().parent.parent / "web"


def criar_app(conselho: Conselho) -> FastAPI:
    app = FastAPI(title="Conselho de IAs")
    trava = asyncio.Lock()  # uma reunião por vez (o histórico é um só)

    @app.get("/")
    async def index():
        return FileResponse(WEB / "index.html")

    @app.get("/api/status")
    async def status():
        return conselho.status()

    @app.post("/api/admin/{nome}")
    async def admin(nome: str):
        try:
            conselho.trocar_admin(nome)
        except ValueError as e:
            raise HTTPException(400, str(e))
        return conselho.status()

    @app.post("/api/limpar")
    async def limpar():
        conselho.historico.clear()
        return {"ok": True}

    @app.websocket("/ws")
    async def ws(sock: WebSocket):
        await sock.accept()
        try:
            while True:
                msg = await sock.receive_json()
                async def ev(e: dict):
                    await sock.send_json(e)
                async with trava:
                    try:
                        await conselho.perguntar(msg["texto"], ev, msg.get("modo", "conselho"),
                                                 msg.get("escolhidos") or None)
                    except Exception as e:
                        await sock.send_json({"tipo": "erro", "membro": "sistema", "texto": str(e)})
                    await sock.send_json({"tipo": "fim"})
        except WebSocketDisconnect:
            pass

    return app
