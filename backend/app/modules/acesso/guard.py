"""Checagem de permissão. Funções puras sobre um objeto com .permissoes (set) e .nivel (int)."""
from app.core.exceptions import Forbidden
from app.modules.acesso.catalogo import NIVEL_MINIMO, TODAS


def calcular_permissoes(is_admin: bool, do_cargo: set[str], concedidas: set[str], negadas: set[str]) -> set[str]:
    """admin = tudo. Senão: permissões do cargo + liberadas individualmente − negadas individualmente
    (negar vence liberar, e sempre vence o cargo)."""
    if is_admin:
        return set(TODAS)
    return ((do_cargo | concedidas) - negadas) & set(TODAS)


def motivo_negado(user, perm: str) -> str | None:
    if perm not in user.permissoes:
        return f"Sem permissão: {TODAS.get(perm, perm)}"
    minimo = NIVEL_MINIMO.get(perm, 0)
    if user.nivel < minimo:
        return f"Esta ação exige cargo de nível {minimo} ou superior (o seu é {user.nivel})"
    return None


def pode(user, perm: str) -> bool:
    return motivo_negado(user, perm) is None


def exigir(user, perm: str) -> None:
    msg = motivo_negado(user, perm)
    if msg:
        raise Forbidden(msg)
