import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import app.models  # noqa: F401  (registra todos os models)
from app.core.config import get_settings
from app.core.events import hub
from app.core.exceptions import DomainError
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

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("controle_entrega")


@asynccontextmanager
async def lifespan(_: FastAPI):
    hub.bind_loop(asyncio.get_running_loop())
    yield


app = FastAPI(
    title="ControleEntrega API",
    description="Expedição com rastreio por palete: pedido → faturamento (NF) → palete (QR) → despacho em tempo real.",
    version="3.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(DomainError)
async def domain_error_handler(_: Request, exc: DomainError):
    headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message}, headers=headers)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    t0 = time.perf_counter()
    response = await call_next(request)
    logger.info("%s %s | %s | %.1fms", request.method, request.url.path, response.status_code,
                (time.perf_counter() - t0) * 1000)
    return response


@app.get("/", tags=["Health"])
def health():
    return {"status": "online", "version": app.version}


for r in (auth_router, acesso_router, clientes_router, entregadores_router, materiais_router, pedidos_router,
          faturamentos_router, relatorios_router, paletes_router, despacho_router, dispositivos_router):
    app.include_router(r)
