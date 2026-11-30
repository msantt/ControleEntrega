from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_permission
from app.core.schemas import Message, Page
from app.modules.entregadores.schemas import EntregadorCreate, EntregadorOut, EntregadorUpdate
from app.modules.entregadores.service import EntregadorService

router = APIRouter(prefix="/entregadores", tags=["Entregadores"], dependencies=[Depends(require_permission("entregadores:ver"))])
escrita = Depends(require_permission("entregadores:editar"))


@router.get("/", response_model=Page[EntregadorOut])
def listar(skip: int = 0, limit: int = Query(20, le=200), q: str | None = None, db: Session = Depends(get_db)):
    items, total = EntregadorService(db).listar(skip, limit, q)
    return Page(items=items, total=total, skip=skip, limit=limit)


@router.post("/", response_model=EntregadorOut, status_code=201, dependencies=[escrita])
def criar(data: EntregadorCreate, db: Session = Depends(get_db)):
    return EntregadorService(db).create(data.model_dump())


@router.get("/{codigo}", response_model=EntregadorOut)
def obter(codigo: str, db: Session = Depends(get_db)):
    return EntregadorService(db).get(codigo)


@router.patch("/{codigo}", response_model=EntregadorOut, dependencies=[escrita])
def atualizar(codigo: str, data: EntregadorUpdate, db: Session = Depends(get_db)):
    return EntregadorService(db).update(codigo, data.model_dump(exclude_unset=True))


@router.delete("/{codigo}", response_model=Message, dependencies=[escrita])
def excluir(codigo: str, db: Session = Depends(get_db)):
    EntregadorService(db).delete(codigo)
    return Message(message="Entregador excluído")
