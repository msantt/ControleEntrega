from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import current_user, dispositivo_obrigatorio, require_permission
from app.core.schemas import Page
from app.modules.acesso import guard
from app.modules.acesso.catalogo import PERM_POR_STATUS
from app.modules.auth.models import User
from app.modules.dispositivos.models import Dispositivo
from app.modules.paletes import domain
from app.modules.paletes.models import Palete, PaleteStatus
from app.modules.paletes.schemas import EventoOut, GerarPaletesIn, PaleteOut, ResumoFaturamento, ScanIn
from app.modules.paletes.service import PaleteService

router = APIRouter(tags=["Paletes"])
ver = Depends(require_permission("paletes:ver"))
gerar_perm = Depends(require_permission("paletes:gerar"))


def to_out(p: Palete, total: int, user: User, com_eventos: bool = False) -> PaleteOut:
    proximos = sorted(domain.TRANSICOES[p.status], key=lambda s: s.value)
    proximos = [s for s in proximos if guard.pode(user, PERM_POR_STATUS[s.value])]  # só o que ESTE usuário pode bipar
    eventos = None
    if com_eventos:
        eventos = [EventoOut(de_status=e.de_status, para_status=e.para_status, criado_em=e.criado_em,
                             usuario=e.usuario.nome if e.usuario else None,
                             entregador_codigo=e.entregador.codigo if e.entregador else None, motivo=e.motivo,
                             dispositivo=e.dispositivo.nome if e.dispositivo else None)
                   for e in p.eventos]
    return PaleteOut(
        codigo=p.codigo, sequencia=p.sequencia, total_paletes=total, quantidade=p.quantidade, status=p.status,
        pedido_numero=p.pedido.numero, nf=p.faturamento.numero_nf,
        cliente_codigo=p.pedido.cliente.codigo, cliente_nome=p.pedido.cliente.nome,
        entregador_codigo=p.entregador.codigo if p.entregador else None,
        entregador_nome=p.entregador.nome if p.entregador else None,
        motivo=p.motivo, proximos=proximos, created_at=p.created_at, updated_at=p.updated_at, eventos=eventos,
    )


def _out_one(svc: PaleteService, p: Palete, user: User, com_eventos=False) -> PaleteOut:
    return to_out(p, svc.totais([p]).get(p.faturamento_id, 0), user, com_eventos)


def _out_many(svc: PaleteService, ps: list[Palete], user: User) -> list[PaleteOut]:
    t = svc.totais(ps)
    return [to_out(p, t.get(p.faturamento_id, 0), user) for p in ps]


@router.get("/paletes/", response_model=Page[PaleteOut], dependencies=[ver])
def listar(skip: int = 0, limit: int = Query(50, le=200), q: str | None = None, status: PaleteStatus | None = None,
           pedido: str | None = None, nf: str | None = None, entregador: str | None = None,
           db: Session = Depends(get_db), user: User = Depends(current_user)):
    svc = PaleteService(db)
    items, total = svc.listar(skip, limit, q, status.value if status else None, pedido, nf, entregador)
    return Page(items=_out_many(svc, items, user), total=total, skip=skip, limit=limit)


@router.post("/paletes/scan", response_model=PaleteOut)
def scan(data: ScanIn, db: Session = Depends(get_db), user: User = Depends(current_user),
         dispositivo: Dispositivo = Depends(dispositivo_obrigatorio)):
    """Bipagem: SÓ o app/coletor cadastrado chama isto (token do aparelho + login do operador).
    Manda o código lido + para qual status o palete vai."""
    svc = PaleteService(db)
    p = svc.transicionar(data.codigo, data.para, user, data.entregador_codigo, data.motivo, dispositivo)
    return _out_one(svc, p, user, com_eventos=True)


@router.get("/paletes/{codigo}", response_model=PaleteOut, dependencies=[ver])
def obter(codigo: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    svc = PaleteService(db)
    return _out_one(svc, svc.get(codigo), user, com_eventos=True)


@router.get("/faturamentos/{nf}/resumo", response_model=ResumoFaturamento, dependencies=[ver])
def resumo(nf: str, db: Session = Depends(get_db)):
    return PaleteService(db).resumo(nf)


@router.get("/faturamentos/{nf}/paletes", response_model=list[PaleteOut], dependencies=[ver])
def paletes_da_nf(nf: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    svc = PaleteService(db)
    return _out_many(svc, svc.do_faturamento(nf), user)


@router.post("/faturamentos/{nf}/paletes", response_model=list[PaleteOut], status_code=201, dependencies=[gerar_perm])
def gerar(nf: str, data: GerarPaletesIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Gera os paletes (e códigos) da quantidade ainda não paletizada da NF."""
    svc = PaleteService(db)
    return _out_many(svc, svc.gerar(nf, data.quantidade_por_palete), user)
