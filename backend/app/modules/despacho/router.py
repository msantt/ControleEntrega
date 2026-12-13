import asyncio

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, get_db
from app.core.deps import require_permission, user_from_token
from app.core.events import hub
from app.core.exceptions import DomainError
from app.modules.acesso import guard
from app.modules.despacho.schemas import EventoFeed, GeoDespacho, MapaDespacho, ResumoDespacho
from app.modules.despacho.service import DespachoService

router = APIRouter(prefix="/despacho", tags=["Despacho"])
ver = Depends(require_permission("despacho:ver"))


@router.get("/mapa", response_model=MapaDespacho, dependencies=[ver])
def mapa(limite: int = Query(30, ge=1, le=200), db: Session = Depends(get_db)):
    return DespachoService(db).mapa(limite)


@router.get("/geo", response_model=GeoDespacho, dependencies=[ver])
def geo(dias: int = Query(7, ge=1, le=90), db: Session = Depends(get_db)):
    """Clientes no mapa com o status dos paletes de cada um (cor = pior situação)."""
    return DespachoService(db).geo(dias)


@router.get("/resumo", response_model=ResumoDespacho, dependencies=[ver])
def resumo(dias: int = Query(7, ge=1, le=90), db: Session = Depends(get_db)):
    return DespachoService(db).resumo(dias)


@router.get("/eventos", response_model=list[EventoFeed], dependencies=[ver])
def eventos(limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return DespachoService(db).feed(limit)


def _autenticar_ws(token: str) -> None:
    with SessionLocal() as db:
        user = user_from_token(token, db)
        guard.exigir(user, "despacho:ver")


@router.websocket("/ws")
async def ws(websocket: WebSocket, token: str = ""):
    """Tempo real: o servidor EMPURRA cada mudança de status. Navegador não manda header
    no WebSocket, por isso o JWT vem na query (?token=)."""
    try:
        # Banco é síncrono: roda numa thread. Chamado direto aqui (dentro do
        # event loop), um pool cheio congelava o SERVIDOR INTEIRO: o loop
        # ficava parado esperando conexão, e as threads que iam devolver
        # conexões precisavam do loop para terminar — deadlock de 30 s.
        await run_in_threadpool(_autenticar_ws, token)
    except DomainError:
        await websocket.close(code=4401)
        return

    await websocket.accept()
    fila = hub.subscribe()
    recv = asyncio.ensure_future(websocket.receive_text())  # só para detectar desconexão
    try:
        while True:
            get = asyncio.ensure_future(fila.get())
            done, _ = await asyncio.wait({get, recv}, return_when=asyncio.FIRST_COMPLETED)
            if recv in done:
                get.cancel()
                recv.result()  # levanta WebSocketDisconnect se o cliente saiu
                recv = asyncio.ensure_future(websocket.receive_text())  # ignora mensagens do cliente
            if get in done:
                await websocket.send_json(get.result())
    except WebSocketDisconnect:
        pass
    finally:
        recv.cancel()
        hub.unsubscribe(fila)
