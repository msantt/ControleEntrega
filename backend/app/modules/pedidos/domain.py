"""Regras puras do pedido (sem banco). Fácil de testar."""
from collections.abc import Iterable

from app.modules.pedidos.models import PedidoStatus

NUMERO_RE = r"^[A-Za-z0-9]{1,20}$"  # sem hífen: o hífen separa as partes do código do palete


def calcular_status(status_paletes: Iterable[str]) -> PedidoStatus:
    """Status do pedido a partir dos status dos seus paletes."""
    s = [x for x in status_paletes]
    if not s:
        return PedidoStatus.ABERTO
    vivos = [x for x in s if x != "CANCELADO"]
    if not vivos:
        return PedidoStatus.CANCELADO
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
