"""Máquina de estados do palete + divisão de quantidade. Puro, sem banco."""
from app.modules.paletes.models import PaleteStatus as S

TRANSICOES: dict[S, set[S]] = {
    S.AGUARDANDO: {S.SEPARADO, S.CANCELADO},
    S.SEPARADO: {S.CARREGADO, S.AGUARDANDO, S.CANCELADO},
    S.CARREGADO: {S.EM_TRANSITO, S.SEPARADO},
    S.EM_TRANSITO: {S.ENTREGUE, S.RECUSADO},
    S.RECUSADO: {S.DEVOLVIDO},
    S.DEVOLVIDO: {S.AGUARDANDO, S.CANCELADO},  # volta ao estoque para reenvio ou é baixado
    S.ENTREGUE: set(),
    S.CANCELADO: set(),
}

FINAIS = {S.ENTREGUE, S.CANCELADO}


def pode_transitar(de: S, para: S) -> bool:
    return para in TRANSICOES[de]


def dividir_quantidade(total: int, por_palete: int) -> list[int]:
    """5000 em paletes de 1200 -> [1200, 1200, 1200, 1200, 200]."""
    if total <= 0 or por_palete <= 0:
        return []
    cheios, resto = divmod(total, por_palete)
    return [por_palete] * cheios + ([resto] if resto else [])


def montar_codigo(pedido_numero: str, nf: str, sequencia: int) -> str:
    return f"{pedido_numero}-{nf}-{sequencia:03d}"
