"""Hash de senha (bcrypt) e JWT. Sem acesso a banco aqui."""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.core.config import get_settings


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode()[:72], hashed.encode())
    except ValueError:
        return False


def create_access_token(subject: str) -> str:
    """O token só diz QUEM é (id). O que a pessoa pode fazer é lido do banco a cada requisição,
    então tirar uma permissão vale na hora."""
    s = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(minutes=s.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": subject, "exp": exp}, s.SECRET_KEY, algorithm=s.ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Levanta jwt.PyJWTError se inválido/expirado."""
    s = get_settings()
    return jwt.decode(token, s.SECRET_KEY, algorithms=[s.ALGORITHM])
