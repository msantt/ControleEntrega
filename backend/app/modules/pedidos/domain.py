"""Regras puras do pedido (sem banco). Fácil de testar."""
from collections.abc import Iterable

from app.modules.pedidos.models import PedidoStatus

NUMERO_RE = r"^[A-Za-z0-9]{1,20}$"  # sem hífen: o hífen separa as partes do código do palete


def calcular_status(status_paletes: Iterable[str]) -> PedidoStatus:
    """Status do pedido a partir dos status dos seus paletes.

    Palete cancelado é ignorado: ele já foi baixado e não diz nada sobre
    o andamento do pedido. Se TODOS os paletes foram cancelados, o pedido
    volta a ABERTO (nada em movimento) — e NÃO vira CANCELADO sozinho.

    Por quê: cancelar o pedido é uma decisão explícita (POST
    /pedidos/{n}/cancelar) que exige não ter NF ativa. Se o status
    derivado virasse CANCELADO só porque os paletes foram cancelados, o
    pedido ficaria "cancelado" com NF ainda valendo — exatamente o estado
    inconsistente que a regra de cancelamento existe para impedir (e o
    cancelamento explícito passaria a responder "já está cancelado").
    """
    vivos = [x for x in status_paletes if x != "CANCELADO"]
    if not vivos:
        return PedidoStatus.ABERTO
    if all(x == "ENTREGUE" for x in vivos):
        return PedidoStatus.ENTREGUE
    if any(x in ("RECUSADO", "DEVOLVIDO") for x in vivos):
        return PedidoStatus.COM_RECUSA
    if any(x == "ENTREGUE" for x in vivos):
        return PedidoStatus.ENTREGA_PARCIAL
    if any(x in ("CARREGADO", "EM_TRANSITO") for x in vivos):
        return PedidoStatus.EM_TRANSITO
    if any(x == "SEPARADO" for x in vivos):
        return PedidoStatus.EM_SEPARACAO
    return PedidoStatus.ABERTO
