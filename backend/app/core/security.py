"""Hash de senha (bcrypt) e JWT. Sem acesso a banco aqui."""
import secrets
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import get_settings


def hash_password(plain: str) -> str:
    # bcrypt só usa os primeiros 72 bytes; cortamos explicitamente para o
    # comportamento ser o mesmo em todas as versões da lib.
    return bcrypt.hashpw(plain.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode()[:72], hashed.encode())
    except ValueError:  # hash corrompido/legado: trata como senha errada, nunca como erro 500
        return False


def novo_jti() -> str:
    """Id único do token (JWT ID). 128 bits aleatórios: impossível de adivinhar."""
    return secrets.token_hex(16)


def token_expira_em() -> datetime:
    return datetime.now(UTC) + timedelta(minutes=get_settings().ACCESS_TOKEN_EXPIRE_MINUTES)


def create_access_token(subject: str, jti: str, expira_em: datetime | None = None) -> str:
    """O token só diz QUEM é (sub = id do usuário) e QUAL sessão (jti).
    O que a pessoa pode fazer é lido do banco a cada requisição, então tirar
    uma permissão vale na hora; e a sessão também é conferida, então sair /
    revogar vale na hora."""
    s = get_settings()
    exp = expira_em or token_expira_em()
    payload = {"sub": subject, "jti": jti, "iat": datetime.now(UTC), "exp": exp}
    return jwt.encode(payload, s.SECRET_KEY, algorithm=s.ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Levanta jwt.PyJWTError se inválido/expirado. `require` barra token
    antigo (sem jti) — de antes das sessões —, que não teria como ser revogado."""
    s = get_settings()
    return jwt.decode(token, s.SECRET_KEY, algorithms=[s.ALGORITHM], options={"require": ["sub", "jti", "exp"]})
