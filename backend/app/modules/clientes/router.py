from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_permission
from app.core.schemas import Message, Page
from app.modules.clientes.schemas import ClienteCreate, ClienteOut, ClienteUpdate
from app.modules.clientes.service import ClienteService

router = APIRouter(prefix="/clientes", tags=["Clientes"], dependencies=[Depends(require_permission("clientes:ver"))])
escrita = Depends(require_permission("clientes:editar"))


@router.get("/", response_model=Page[ClienteOut])
def listar(skip: int = 0, limit: int = Query(20, le=200), q: str | None = None, db: Session = Depends(get_db)):
    items, total = ClienteService(db).listar(skip, limit, q)
    return Page(items=items, total=total, skip=skip, limit=limit)


@router.post("/", response_model=ClienteOut, status_code=201, dependencies=[escrita])
def criar(data: ClienteCreate, db: Session = Depends(get_db)):
    return ClienteService(db).create(data.model_dump())


@router.get("/{codigo}", response_model=ClienteOut)
def obter(codigo: str, db: Session = Depends(get_db)):
    return ClienteService(db).get(codigo)


@router.patch("/{codigo}", response_model=ClienteOut, dependencies=[escrita])
def atualizar(codigo: str, data: ClienteUpdate, db: Session = Depends(get_db)):
    return ClienteService(db).update(codigo, data.model_dump(exclude_unset=True))


@router.delete("/{codigo}", response_model=Message, dependencies=[escrita])
def excluir(codigo: str, db: Session = Depends(get_db)):
    ClienteService(db).delete(codigo)
    return Message(message="Cliente excluído")
