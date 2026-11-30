from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_permission
from app.modules.auth.models import User
from app.modules.dispositivos.schemas import DispositivoComToken, DispositivoIn, DispositivoOut, DispositivoUpdate
from app.modules.dispositivos.service import DispositivoService

router = APIRouter(prefix="/dispositivos", tags=["Dispositivos de bipagem"])
gerenciar = require_permission("dispositivos:gerenciar")


@router.get("/", response_model=list[DispositivoOut])
def listar(db: Session = Depends(get_db), _: User = Depends(gerenciar)):
    return DispositivoService(db).listar()


@router.post("/", response_model=DispositivoComToken, status_code=201)
def criar(data: DispositivoIn, db: Session = Depends(get_db), ator: User = Depends(gerenciar)):
    d, token = DispositivoService(db).criar(data.nome, ator)
    return DispositivoComToken(dispositivo=d, token=token)


@router.patch("/{id}", response_model=DispositivoOut)
def atualizar(id: int, data: DispositivoUpdate, db: Session = Depends(get_db), ator: User = Depends(gerenciar)):
    return DispositivoService(db).atualizar(id, data.model_dump(exclude_unset=True), ator)


@router.post("/{id}/novo-token", response_model=DispositivoComToken)
def novo_token(id: int, db: Session = Depends(get_db), ator: User = Depends(gerenciar)):
    d, token = DispositivoService(db).novo_token(id, ator)
    return DispositivoComToken(dispositivo=d, token=token)


@router.delete("/{id}", status_code=204)
def excluir(id: int, db: Session = Depends(get_db), ator: User = Depends(gerenciar)):
    DispositivoService(db).excluir(id, ator)
    return Response(status_code=204)
