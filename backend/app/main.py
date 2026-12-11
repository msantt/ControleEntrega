"""Ponto de entrada da API. Monta o app FastAPI: middlewares, erros, rotas e o front.

Ordem dos middlewares (o ÚLTIMO adicionado é o MAIS externo, roda primeiro):
  SegurancaMiddleware -> log -> CORS -> FrontendMiddleware -> rotas
"""
import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager

import anyio.to_thread
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import exc as sa_exc
from sqlalchemy import text

import app.models  # noqa: F401  (registra todos os models)
from app import __version__
from app.core.config import get_settings
from app.core.database import POOL_MAXIMO, dsn_libpq, engine
from app.core.events import hub
from app.core.exceptions import DomainError
from app.core.web import FrontendMiddleware, SegurancaMiddleware
from app.modules.acesso.router import router as acesso_router
from app.modules.auth.router import router as auth_router
from app.modules.clientes.router import router as clientes_router
from app.modules.despacho.router import router as despacho_router
from app.modules.dispositivos.router import router as dispositivos_router
from app.modules.entregadores.router import router as entregadores_router
from app.modules.faturamentos.router import router as faturamentos_router
from app.modules.materiais.router import router as materiais_router
from app.modules.paletes.router import router as paletes_router
from app.modules.pedidos.router import router as pedidos_router
from app.modules.relatorios.router import router as relatorios_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("controle_entrega")
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Threads para endpoints "def" = conexões do pool deste processo.
    # Mais threads que conexões só cria fila escondida esperando o pool
    # (com 4 processos, cada um tem 20 conexões; 40 threads ficariam
    # disputando 20 conexões e estourando o timeout no pico).
    anyio.to_thread.current_default_thread_limiter().total_tokens = POOL_MAXIMO
    # Tempo real entre processos: LISTEN/NOTIFY no Postgres (ver core/events.py).
    hub.iniciar(asyncio.get_running_loop(), dsn_libpq(settings.DATABASE_URL))
    dist = settings.frontend_dist_path
    if settings.SERVIR_FRONTEND and not (dist / "index.html").is_file():
        logger.warning("Front não encontrado em %s: rode 'npm run build' na pasta frontend "
                       "(a API funciona, mas a tela não abre por esta porta).", dist)
    logger.info("ControleEntrega %s no ar | processo %s | %s conexões neste processo | %s processo(s) no total",
                __version__, os.getpid(), POOL_MAXIMO, settings.WORKERS)
    yield
    hub.parar()


app = FastAPI(
    title="ControleEntrega API",
    description="Expedição com rastreio por palete: pedido → faturamento (NF) → palete (QR) → despacho em tempo real.",
    version=__version__,
    lifespan=lifespan,
)

# --- middlewares (de dentro para fora) ---
if settings.SERVIR_FRONTEND:
    app.add_middleware(FrontendMiddleware, dist=settings.frontend_dist_path)

app.add_middleware(
    CORSMiddleware,
    # Com o front servido pelo backend (mesma origem), CORS nem entra em
    # jogo. Ele só importa no desenvolvimento (Vite na 5173 -> API na 8000).
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-Request-ID"],  # o front lê o nome do CSV baixado
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    t0 = time.perf_counter()
    response = await call_next(request)
    logger.info("%s %s | %s | %.1fms | rid=%s", request.method, request.url.path, response.status_code,
                (time.perf_counter() - t0) * 1000, getattr(request.state, "request_id", "-"))
    return response


app.add_middleware(SegurancaMiddleware)


# --- erros ---
@app.exception_handler(DomainError)
async def domain_error_handler(_: Request, exc: DomainError):
    headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message}, headers=headers)


@app.exception_handler(sa_exc.TimeoutError)
@app.exception_handler(sa_exc.OperationalError)
async def banco_ocupado(request: Request, exc: Exception):
    """Pool de conexões cheio (pico) ou banco fora do ar: não é bug do código,
    é o servidor sem fôlego. 503 + Retry-After diz ao front "tente de novo
    daqui a pouco" (o React Query já refaz 1 vez) em vez de um 500 genérico."""
    rid = getattr(request.state, "request_id", "-")
    logger.warning("Banco indisponível/ocupado rid=%s em %s %s: %s", rid, request.method, request.url.path,
                   type(exc).__name__)
    return JSONResponse(status_code=503, headers={"Retry-After": "2"},
                        content={"detail": f"Servidor ocupado ou banco indisponível. Tente de novo (código {rid})."})


@app.exception_handler(Exception)
async def erro_inesperado(request: Request, exc: Exception):
    """Bug não previsto: loga o stack trace COMPLETO (com o request-id) e devolve
    uma mensagem genérica. Nunca mandar o traceback para a tela: ele expõe
    caminhos, SQL e versões que só ajudam quem quer atacar."""
    rid = getattr(request.state, "request_id", "-")
    logger.exception("Erro inesperado rid=%s em %s %s", rid, request.method, request.url.path)
    return JSONResponse(status_code=500,
                        content={"detail": f"Erro interno. Informe o código {rid} ao suporte."})


# --- health ---
@app.get("/health", tags=["Health"])
def health():
    """Para o launcher/monitoramento: 200 só se a API E o banco respondem."""
    try:
        with engine.connect() as c:
            c.execute(text("SELECT 1"))
        banco = "ok"
    except Exception as e:  # noqa: BLE001 - health check reporta qualquer falha de conexão
        logger.error("health: banco indisponível: %s", e)
        return JSONResponse(status_code=503, content={"status": "degradado", "banco": "indisponivel",
                                                      "version": __version__})
    return {"status": "online", "banco": banco, "version": __version__}


@app.get("/api", tags=["Health"], include_in_schema=False)
def raiz_api():
    return {"status": "online", "version": __version__, "docs": "/docs"}


for r in (auth_router, acesso_router, clientes_router, entregadores_router, materiais_router, pedidos_router,
          faturamentos_router, relatorios_router, paletes_router, despacho_router, dispositivos_router):
    app.include_router(r)


@app.get("/", tags=["Health"], include_in_schema=False)
def raiz():
    # Sem o build do front, "/" responde como antes (status da API), para
    # quem usa só a API (app Android, testes) e para o launcher antigo.
    return {"status": "online", "version": __version__}
