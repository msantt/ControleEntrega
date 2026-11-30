from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_permission
from app.core.schemas import Message, Page
from app.modules.materiais.schemas import MaterialCreate, MaterialOut, MaterialUpdate
from app.modules.materiais.service import MaterialService

router = APIRouter(prefix="/materiais", tags=["Materiais"], dependencies=[Depends(require_permission("materiais:ver"))])
escrita = Depends(require_permission("materiais:editar"))


@router.get("/", response_model=Page[MaterialOut])
def listar(skip: int = 0, limit: int = Query(20, le=200), q: str | None = None, db: Session = Depends(get_db)):
    items, total = MaterialService(db).listar(skip, limit, q)
    return Page(items=items, total=total, skip=skip, limit=limit)


@router.post("/", response_model=MaterialOut, status_code=201, dependencies=[escrita])
def criar(data: MaterialCreate, db: Session = Depends(get_db)):
    return MaterialService(db).create(data.model_dump())


@router.get("/{codigo}", response_model=MaterialOut)
def obter(codigo: str, db: Session = Depends(get_db)):
    return MaterialService(db).get(codigo)


@router.patch("/{codigo}", response_model=MaterialOut, dependencies=[escrita])
def atualizar(codigo: str, data: MaterialUpdate, db: Session = Depends(get_db)):
    return MaterialService(db).update(codigo, data.model_dump(exclude_unset=True))


@router.delete("/{codigo}", response_model=Message, dependencies=[escrita])
def excluir(codigo: str, db: Session = Depends(get_db)):
    MaterialService(db).delete(codigo)
    return Message(message="Material excluído")
