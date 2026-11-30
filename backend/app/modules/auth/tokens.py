"""Tokens de email (convite / redefinição). Aleatórios, de uso único, com validade, guardados só como hash."""
import hashlib
import secrets
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.core.exceptions import DomainError
from app.modules.auth.models import EmailToken, User
from app.modules.auth.repository import TokenRepository

LINK_INVALIDO = "Link inválido, já usado ou expirado. Peça um novo ao administrador"


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def emitir(db: Session, user: User, tipo: str, validade: timedelta) -> str:
    """Gera um token novo e INVALIDA os anteriores pendentes (só o último link funciona)."""
    repo = TokenRepository(db)
    agora = utcnow()
    repo.invalidar_pendentes(user.id, agora)
    raw = secrets.token_urlsafe(32)
    db.add(EmailToken(user_id=user.id, tipo=tipo, token_hash=_hash(raw), expira_em=agora + validade))
    db.flush()
    return raw


def validar(db: Session, raw: str) -> EmailToken:
    t = TokenRepository(db).by_hash(_hash(raw.strip()))
    if not t or t.usado_em is not None or t.expira_em < utcnow():
        raise DomainError(LINK_INVALIDO)
    return t


def marcar_usado(db: Session, t: EmailToken, agora: datetime) -> None:
    TokenRepository(db).invalidar_pendentes(t.user_id, agora)
