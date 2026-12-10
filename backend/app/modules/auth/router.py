from fastapi import APIRouter, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import current_user
from app.core.schemas import Message
from app.modules.auth.models import User
from app.modules.auth.schemas import (AlterarSenhaIn, DefinirSenhaIn, EsqueciSenhaIn, Token, TokenIn, TokenInfo, UserMe)
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])


def _client_ip(request: Request) -> str | None:
    # O IP vem de Request.client.host — o endereço que realmente abriu a conexão
    # TCP com o backend. Não usamos X-Forwarded-For aqui porque qualquer cliente
    # pode inventar esse cabeçalho e falsificar o IP (e furar ou travar o limite
    # de outra pessoa). Atrás de um proxy REVERSO CONFIÁVEL, o certo seria ler o
    # primeiro X-Forwarded-For só se o proxy for de confiança e limpar o resto;
    # no PC da empresa, sem proxy na frente, client.host basta e é o mais seguro.
    return request.client.host if request.client else None


@router.post("/login", response_model=Token)
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """`username` do formulário OAuth2 = o EMAIL."""
    # O IP vai para o service junto com o email, para o limite por IP funcionar.
    # O service checa email E IP antes da senha (ver service.py: não revela
    # qual limite estourou nem se o email existe).
    return Token(access_token=AuthService(db).login(form.username, form.password, client_ip=_client_ip(request)))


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
def esqueci_senha(request: Request, data: EsqueciSenhaIn, db: Session = Depends(get_db)):
    # Mesmo com o IP, a resposta continua sempre igual (ver service.py): o
    # bloqueio de reset nunca aparece na resposta, para não revelar se o email
    # existe nem se aquele IP já pediu reset antes.
    AuthService(db).esqueci_senha(data.email, client_ip=_client_ip(request))
    return Message(message="Se o email estiver cadastrado, enviamos um link para redefinir a senha")


@router.post("/alterar-senha", response_model=Message)
def alterar_senha(data: AlterarSenhaIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    AuthService(db).alterar_senha(user, data.senha_atual, data.nova_senha)
    return Message(message="Senha alterada")
