from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_permission
from app.core.schemas import Message, Page
from app.modules.pedidos.models import Pedido, PedidoStatus
from app.modules.pedidos.schemas import ItemOut, PedidoCreate, PedidoOut, PedidoUpdate
from app.modules.pedidos.service import PedidoService

router = APIRouter(prefix="/pedidos", tags=["Pedidos"], dependencies=[Depends(require_permission("pedidos:ver"))])
escrita = Depends(require_permission("pedidos:criar"))
excluir_perm = Depends(require_permission("pedidos:excluir"))


def to_out(p: Pedido) -> PedidoOut:
    return PedidoOut(
        numero=p.numero, status=p.status, observacao=p.observacao, created_at=p.created_at,
        cliente={"codigo": p.cliente.codigo, "nome": p.cliente.nome},
        itens=[ItemOut(material_codigo=i.material.codigo, material_nome=i.material.nome,
                       unidade=i.material.unidade, quantidade=i.quantidade) for i in p.itens],
        quantidade_total=p.quantidade_total,
    )


@router.get("/", response_model=Page[PedidoOut])
def listar(skip: int = 0, limit: int = Query(20, le=200), q: str | None = None,
           status: PedidoStatus | None = None, cliente: str | None = None, db: Session = Depends(get_db)):
    items, total = PedidoService(db).listar(skip, limit, q, status.value if status else None, cliente)
    return Page(items=[to_out(p) for p in items], total=total, skip=skip, limit=limit)


@router.post("/", response_model=PedidoOut, status_code=201, dependencies=[escrita])
def criar(data: PedidoCreate, db: Session = Depends(get_db)):
    return to_out(PedidoService(db).create(data))


@router.get("/{numero}", response_model=PedidoOut)
def obter(numero: str, db: Session = Depends(get_db)):
    return to_out(PedidoService(db).get(numero))


@router.patch("/{numero}", response_model=PedidoOut, dependencies=[escrita])
def atualizar(numero: str, data: PedidoUpdate, db: Session = Depends(get_db)):
    return to_out(PedidoService(db).update(numero, data.model_dump(exclude_unset=True)))


# POST com verbo no caminho (e não DELETE) de propósito: cancelar não apaga
# nada, só muda o status para CANCELADO — é uma ação, não uma exclusão.
# A permissão é a mesma de excluir (pedidos:excluir, nível 3), porque é
# uma ação perigosa: pedido cancelado não pode mais ser faturado nem gerar paletes.
@router.post("/{numero}/cancelar", response_model=PedidoOut, dependencies=[excluir_perm])
def cancelar(numero: str, db: Session = Depends(get_db)):
    return to_out(PedidoService(db).cancelar(numero))


@router.delete("/{numero}", response_model=Message, dependencies=[excluir_perm])
def excluir(numero: str, db: Session = Depends(get_db)):
    PedidoService(db).delete(numero)
    return Message(message="Pedido excluído")
