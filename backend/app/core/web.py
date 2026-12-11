"""Infra HTTP transversal: headers de segurança, request-id e o front (SPA).

SERVIR O FRONT PELO BACKEND
---------------------------
Antes: backend na 8000 + `npm run preview` na 5173 (2 processos, Node
instalado em todo PC, CORS entre as portas). Agora o build do React
(`frontend/dist`) é servido pelo próprio FastAPI: 1 processo, 1 porta.
É isso que torna o sistema "instalável em cada PC": o servidor roda num
computador e os outros só abrem http://SERVIDOR:8000 (ou instalam o app).

O pulo do gato: as rotas do front (/pedidos, /despacho...) têm o MESMO
caminho de rotas da API (/pedidos/, /despacho/mapa...). Como distinguir?
  - O navegador, ao NAVEGAR (digitar a URL, F5, abrir o atalho), manda
    `Accept: text/html`. → devolvemos o index.html e o React Router assume.
  - O `fetch` do front manda `Accept: application/json` (ver client.js),
    e o app Android também. → segue para a API normalmente.
  - Arquivo que existe no dist (/assets/x.js, /logo.png, /sw.js) → serve o arquivo.
"""
import logging
import uuid
from pathlib import Path

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, Response

logger = logging.getLogger("controle_entrega")

# Rotas do próprio FastAPI que NUNCA viram o index.html, mesmo pedidas como HTML.
_SEMPRE_API = ("/docs", "/redoc", "/openapi.json", "/health")

# CSP: só carrega script/estilo do próprio servidor. Imagens: tiles do
# OpenStreetMap (mapa) e data: (QR code). connect-src 'self' cobre fetch e
# WebSocket do mesmo host (ws:/wss: listados porque alguns navegadores não
# tratam ws como 'self'). 'unsafe-inline' em estilo: React/Leaflet usam style=.
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data: blob: https://*.tile.openstreetmap.org; connect-src 'self' ws: wss:; "
       "font-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


class SegurancaMiddleware(BaseHTTPMiddleware):
    """Headers de segurança em toda resposta + X-Request-ID para rastrear um erro
    do log até a tela do usuário ("me manda o código que apareceu")."""

    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        request.state.request_id = rid
        response = await call_next(request)
        h = response.headers
        h["X-Request-ID"] = rid
        h.setdefault("X-Content-Type-Options", "nosniff")  # navegador não "adivinha" tipo de arquivo
        h.setdefault("X-Frame-Options", "DENY")  # ninguém embute o sistema num iframe (clickjacking)
        h.setdefault("Referrer-Policy", "same-origin")  # links externos não recebem URLs internas
        h.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        # A CSP vai só no HTML do front: o /docs (Swagger) carrega script de CDN e quebraria.
        if response.headers.get("content-type", "").startswith("text/html") and not request.url.path.startswith("/docs"):
            h.setdefault("Content-Security-Policy", CSP)
        return response


class FrontendMiddleware(BaseHTTPMiddleware):
    """Serve o build do React (SPA) quando a pasta dist existe. Ver docstring do módulo."""

    def __init__(self, app, dist: Path):
        super().__init__(app)
        self.dist = dist.resolve()
        self.index = self.dist / "index.html"

    def _arquivo(self, caminho: str) -> Path | None:
        alvo = (self.dist / caminho.lstrip("/")).resolve()
        # Proteção contra path traversal (/../../backend/.env): o arquivo
        # resolvido TEM que estar dentro da pasta dist.
        if alvo.is_file() and self.dist in alvo.parents:
            return alvo
        return None

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if request.method not in ("GET", "HEAD") or path.startswith(_SEMPRE_API):
            return await call_next(request)
        if path != "/" and (arq := self._arquivo(path)):
            return _servir(arq)
        quer_html = "text/html" in request.headers.get("accept", "")
        if quer_html and self.index.is_file():
            return _servir(self.index)
        return await call_next(request)


def _servir(arq: Path) -> Response:
    resp = FileResponse(arq)
    # Arquivos em /assets têm hash no nome (app-3f9a1c.js): podem ficar em
    # cache "para sempre". index.html e sw.js NUNCA: senão o PC continua
    # rodando a versão velha depois de uma atualização.
    if "/assets/" in arq.as_posix():
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    else:
        resp.headers["Cache-Control"] = "no-cache"
    return resp
