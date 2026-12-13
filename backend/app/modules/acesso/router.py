from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_any, require_permission
from app.core.schemas import Message, Page
from app.modules.acesso import service as svc_mod
from app.modules.acesso.schemas import (
    AuditoriaOut,
    CargoIn,
    CargoOut,
    CargoPermissoesIn,
    CargoUpdate,
    ConviteIn,
    ConviteOut,
    GrupoPermissoes,
    SetorIn,
    SetorOut,
    SetorUpdate,
    UsuarioDetalhe,
    UsuarioOut,
    UsuarioPermissoesIn,
    UsuarioUpdate,
)
from app.modules.acesso.service import AcessoService
from app.modules.auth.models import User

ver_acesso = Depends(require_any("usuarios:gerenciar", "cargos:gerenciar"))
gerir_cargos = require_permission("cargos:gerenciar")
gerir_usuarios = require_permission("usuarios:gerenciar")

router = APIRouter(tags=["Acesso"])


@router.get("/acesso/catalogo", response_model=list[GrupoPermissoes], dependencies=[ver_acesso])
def catalogo():
    return svc_mod.catalogo()


@router.get("/acesso/auditoria", response_model=list[AuditoriaOut], dependencies=[ver_acesso])
def auditoria(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    return [AuditoriaOut(id=a.id, ator=a.ator.nome if a.ator else None, acao=a.acao, alvo=a.alvo,
                         detalhe=a.detalhe, criado_em=a.criado_em) for a in AcessoService(db).auditoria(limit)]


# ---------------- setores ----------------
@router.get("/setores", response_model=list[SetorOut], dependencies=[ver_acesso])
def listar_setores(db: Session = Depends(get_db)):
    return AcessoService(db).setores()


@router.post("/setores", response_model=SetorOut, status_code=201)
def criar_setor(data: SetorIn, ator: User = Depends(gerir_cargos), db: Session = Depends(get_db)):
    return AcessoService(db).criar_setor(ator, data.nome)


@router.patch("/setores/{id}", response_model=SetorOut)
def atualizar_setor(id: int, data: SetorUpdate, ator: User = Depends(gerir_cargos), db: Session = Depends(get_db)):
    return AcessoService(db).atualizar_setor(ator, id, data.model_dump(exclude_unset=True))


@router.delete("/setores/{id}", response_model=Message)
def excluir_setor(id: int, ator: User = Depends(gerir_cargos), db: Session = Depends(get_db)):
    AcessoService(db).excluir_setor(ator, id)
    return Message(message="Setor excluído")


# ---------------- cargos ----------------
@router.get("/cargos", response_model=list[CargoOut], dependencies=[ver_acesso])
def listar_cargos(db: Session = Depends(get_db)):
    return AcessoService(db).cargos()


@router.post("/cargos", response_model=CargoOut, status_code=201)
def criar_cargo(data: CargoIn, ator: User = Depends(gerir_cargos), db: Session = Depends(get_db)):
    return AcessoService(db).criar_cargo(ator, data)


@router.patch("/cargos/{id}", response_model=CargoOut)
def atualizar_cargo(id: int, data: CargoUpdate, ator: User = Depends(gerir_cargos), db: Session = Depends(get_db)):
    return AcessoService(db).atualizar_cargo(ator, id, data.model_dump(exclude_unset=True))


@router.put("/cargos/{id}/permissoes", response_model=CargoOut)
def permissoes_do_cargo(id: int, data: CargoPermissoesIn, ator: User = Depends(gerir_cargos), db: Session = Depends(get_db)):
    return AcessoService(db).definir_permissoes_cargo(ator, id, data.permissoes)


@router.delete("/cargos/{id}", response_model=Message)
def excluir_cargo(id: int, ator: User = Depends(gerir_cargos), db: Session = Depends(get_db)):
    AcessoService(db).excluir_cargo(ator, id)
    return Message(message="Cargo excluído")


# ---------------- usuários ----------------
@router.get("/usuarios", response_model=Page[UsuarioOut], dependencies=[Depends(gerir_usuarios)])
def listar_usuarios(skip: int = 0, limit: int = Query(50, le=200), q: str | None = None, status: str | None = None,
                    cargo: int | None = None, db: Session = Depends(get_db)):
    items, total = AcessoService(db).listar_usuarios(skip, limit, q, status, cargo)
    return Page(items=items, total=total, skip=skip, limit=limit)


@router.post("/usuarios", response_model=ConviteOut, status_code=201)
def convidar(data: ConviteIn, ator: User = Depends(gerir_usuarios), db: Session = Depends(get_db)):
    return AcessoService(db).convidar(ator, data)


@router.get("/usuarios/{id}", response_model=UsuarioDetalhe, dependencies=[Depends(gerir_usuarios)])
def detalhe(id: int, db: Session = Depends(get_db)):
    return AcessoService(db).detalhe(id)


@router.patch("/usuarios/{id}", response_model=UsuarioDetalhe)
def atualizar_usuario(id: int, data: UsuarioUpdate, ator: User = Depends(gerir_usuarios), db: Session = Depends(get_db)):
    return AcessoService(db).atualizar_usuario(ator, id, data.model_dump(exclude_unset=True))


@router.put("/usuarios/{id}/permissoes", response_model=UsuarioDetalhe)
def permissoes_do_usuario(id: int, data: UsuarioPermissoesIn, ator: User = Depends(gerir_usuarios),
                          db: Session = Depends(get_db)):
    return AcessoService(db).definir_permissoes_usuario(ator, id, data)


@router.post("/usuarios/{id}/reenviar-convite", response_model=ConviteOut)
def reenviar_convite(id: int, ator: User = Depends(gerir_usuarios), db: Session = Depends(get_db)):
    return AcessoService(db).reenviar_convite(ator, id)


@router.post("/usuarios/{id}/encerrar-sessoes", response_model=Message)
def encerrar_sessoes(id: int, ator: User = Depends(gerir_usuarios), db: Session = Depends(get_db)):
    """Desloga o usuário de TODOS os PCs na hora (não muda senha nem permissões)."""
    n = AcessoService(db).encerrar_sessoes(ator, id)
    return Message(message=f"{n} sessão(ões) encerrada(s)")
