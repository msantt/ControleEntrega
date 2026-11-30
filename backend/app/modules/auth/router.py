from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import current_user
from app.core.schemas import Message
from app.modules.auth.models import User
from app.modules.auth.schemas import (AlterarSenhaIn, DefinirSenhaIn, EsqueciSenhaIn, Token, TokenIn, TokenInfo, UserMe)
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """`username` do formulário OAuth2 = o EMAIL."""
    return Token(access_token=AuthService(db).login(form.username, form.password))


@router.get("/me", response_model=UserMe)
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return AuthService(db).me(user)


# O token do link vai no CORPO (POST), nunca na URL: URL aparece em logs de servidor/proxy.
@router.post("/token/validar", response_model=TokenInfo)
def validar_token(data: TokenIn, db: Session = Depends(get_db)):
    return AuthService(db).info_token(data.token)


@router.post("/definir-senha", response_model=Message)
def definir_senha(data: DefinirSenhaIn, db: Session = Depends(get_db)):
    AuthService(db).definir_senha(data.token, data.password)
    return Message(message="Senha definida. Agora é só entrar")


@router.post("/esqueci-senha", response_model=Message)
def esqueci_senha(data: EsqueciSenhaIn, db: Session = Depends(get_db)):
    AuthService(db).esqueci_senha(data.email)
    return Message(message="Se o email estiver cadastrado, enviamos um link para redefinir a senha")


@router.post("/alterar-senha", response_model=Message)
def alterar_senha(data: AlterarSenhaIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    AuthService(db).alterar_senha(user, data.senha_atual, data.nova_senha)
    return Message(message="Senha alterada")
