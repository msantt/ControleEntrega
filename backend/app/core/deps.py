"""Dependências HTTP compartilhadas: usuário atual e checagem de permissão."""
import jwt
from fastapi import Depends, Header
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import Forbidden, Unauthorized
from app.core.security import decode_access_token
from app.modules.acesso import guard
from app.modules.acesso.repository import AcessoRepository
from app.modules.auth.models import User
from app.modules.dispositivos.models import Dispositivo
from app.modules.dispositivos.service import DispositivoService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def user_from_token(token: str, db: Session) -> User:
    """Carrega o usuário E suas permissões do banco (a cada requisição): revogar vale na hora."""
    try:
        uid = int(decode_access_token(token).get("sub", ""))
    except (jwt.PyJWTError, ValueError):
        raise Unauthorized("Sessão inválida ou expirada")
    user = db.get(User, uid)
    if not user or not user.ativo or user.pendente:
        raise Unauthorized("Usuário inexistente ou inativo")
    user.permissoes, user.nivel = AcessoRepository(db).contexto(user)
    return user


def current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    return user_from_token(token, db)


def require_permission(perm: str):
    """Ex.: dependencies=[Depends(require_permission("pedidos:criar"))]"""
    def checker(user: User = Depends(current_user)) -> User:
        guard.exigir(user, perm)
        return user
    return checker


def require_any(*perms: str):
    """Passa se tiver QUALQUER uma das permissões."""
    def checker(user: User = Depends(current_user)) -> User:
        if not any(guard.pode(user, p) for p in perms):
            guard.exigir(user, perms[0])
        return user
    return checker


def dispositivo_obrigatorio(x_device_token: str | None = Header(default=None), db: Session = Depends(get_db)) -> Dispositivo:
    """Bipagem só vale vinda de um leitor cadastrado (coletor / app Android) — digitar o código no navegador não registra nada."""
    d = DispositivoService(db).autenticar(x_device_token)
    if not d:
        raise Forbidden("A bipagem só é aceita de um dispositivo de leitura cadastrado e ativo (cabeçalho X-Device-Token)")
    return d
