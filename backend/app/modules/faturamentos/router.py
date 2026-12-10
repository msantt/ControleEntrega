from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_permission
from app.core.schemas import Message, Page
from app.modules.faturamentos.models import Faturamento
from app.modules.faturamentos.schemas import FaturamentoCancelarIn, FaturamentoCreate, FaturamentoOut
from app.modules.faturamentos.service import FaturamentoService

router = APIRouter(prefix="/faturamentos", tags=["Faturamentos"], dependencies=[Depends(require_permission("pedidos:ver"))])
escrita = Depends(require_permission("nf:criar"))
excluir_perm = Depends(require_permission("nf:excluir"))


def to_out(f: Faturamento) -> FaturamentoOut:
    return FaturamentoOut(numero_nf=f.numero_nf, pedido_numero=f.pedido.numero, cliente_nome=f.pedido.cliente.nome,
                          quantidade=f.quantidade, valor=f.valor, emitido_em=f.emitido_em,
                          status=f.status, motivo_cancelamento=f.motivo_cancelamento)


@router.get("/", response_model=Page[FaturamentoOut])
def listar(skip: int = 0, limit: int = Query(20, le=200), q: str | None = None,
           pedido: str | None = None, db: Session = Depends(get_db)):
    items, total = FaturamentoService(db).listar(skip, limit, q, pedido)
    return Page(items=[to_out(f) for f in items], total=total, skip=skip, limit=limit)


@router.post("/", response_model=FaturamentoOut, status_code=201, dependencies=[escrita])
def criar(data: FaturamentoCreate, db: Session = Depends(get_db)):
    return to_out(FaturamentoService(db).create(data))


@router.get("/{nf}", response_model=FaturamentoOut)
def obter(nf: str, db: Session = Depends(get_db)):
    return to_out(FaturamentoService(db).get(nf))


# POST com verbo no caminho (e não DELETE) de propósito: cancelar não apaga
# a NF, só muda o status para CANCELADA e devolve o saldo ao pedido.
# A permissão é a mesma de excluir (nf:excluir, nível 3), porque estornar
# uma NF é uma ação perigosa: mexe no saldo a faturar do pedido.
@router.post("/{nf}/cancelar", response_model=FaturamentoOut, dependencies=[excluir_perm])
def cancelar(nf: str, data: FaturamentoCancelarIn, db: Session = Depends(get_db)):
    return to_out(FaturamentoService(db).cancelar(nf, data.motivo))


@router.delete("/{nf}", response_model=Message, dependencies=[excluir_perm])
def excluir(nf: str, db: Session = Depends(get_db)):
    FaturamentoService(db).delete(nf)
    return Message(message="NF excluída")
