"""Dependências HTTP compartilhadas: usuário atual e checagem de permissão."""
from datetime import timedelta

import jwt
from fastapi import Depends, Header
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.database import engine, get_db, utcnow
from app.core.exceptions import Forbidden, Unauthorized
from app.core.security import decode_access_token
from app.modules.acesso import guard
from app.modules.acesso.repository import AcessoRepository
from app.modules.auth.models import Sessao, User
from app.modules.auth.repository import SessaoRepository
from app.modules.dispositivos.models import Dispositivo
from app.modules.dispositivos.service import DispositivoService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


# Atualizar "último uso" a cada requisição seria 1 UPDATE por clique.
# De minuto em minuto basta para a tela de sessões ("ativo há 2 min").
_TOQUE_SESSAO = timedelta(minutes=1)


def user_from_token(token: str, db: Session) -> User:
    """Valida o token e devolve o usuário com permissões e sessão.

    Três checagens, todas contra o banco, a cada requisição:
      1. assinatura/validade do JWT (e que ele tem `jti`);
      2. a SESSÃO desse jti existe, é deste usuário e não foi revogada
         (logout, "sair dos outros PCs", troca de senha) — vale na hora;
      3. o usuário está ativo, e as permissões vêm do cargo atual.
    """
    try:
        payload = decode_access_token(token)
        uid, jti = int(payload["sub"]), str(payload["jti"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise Unauthorized("Sessão inválida ou expirada. Entre novamente") from None
    sessao = SessaoRepository(db).por_jti(jti)
    if not sessao or sessao.user_id != uid or not sessao.ativa:
        raise Unauthorized("Sessão encerrada. Entre novamente")
    user = sessao.user
    if not user or not user.ativo or user.pendente:
        raise Unauthorized("Usuário inexistente ou inativo")
    user.permissoes, user.nivel = AcessoRepository(db).contexto(user)
    user.sessao_id = sessao.id  # atributo só de memória: qual PC fez ESTA requisição
    _tocar_sessao(sessao)
    return user


def _tocar_sessao(sessao: Sessao) -> None:
    """Marca o "último uso" numa conexão própria (autocommit curto), para não
    misturar com a transação da requisição — que pode dar rollback por um
    erro de negócio sem que isso apague o fato de a sessão ter sido usada."""
    agora = utcnow()
    if agora - sessao.ultimo_uso_em < _TOQUE_SESSAO:
        return
    with engine.begin() as conn:
        conn.execute(update(Sessao).where(Sessao.id == sessao.id).values(ultimo_uso_em=agora))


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
