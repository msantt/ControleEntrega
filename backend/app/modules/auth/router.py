from fastapi import APIRouter, Depends, Query, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import current_user
from app.core.schemas import Message
from app.modules.auth.models import User
from app.modules.auth.schemas import (
    AlterarSenhaIn,
    DefinirSenhaIn,
    EsqueciSenhaIn,
    MinhaAtividade,
    Preferencias,
    PreferenciasUpdate,
    SessaoOut,
    Token,
    TokenIn,
    TokenInfo,
    UserMe,
)
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])


def _client_ip(request: Request) -> str | None:
    # O IP vem de Request.client.host — o endereço que realmente abriu a conexão
    # TCP com o backend. Não usamos X-Forwarded-For aqui porque qualquer cliente
    # pode inventar esse cabeçalho e falsificar o IP (e furar ou travar o limite
    # de outra pessoa). Atrás de um proxy REVERSO CONFIÁVEL, o certo seria ler o
    # primeiro X-Forwarded-For só se o proxy for de confiança e limpar o resto;
    # no servidor da rede interna, sem proxy na frente, client.host basta e é o mais seguro.
    return request.client.host if request.client else None


@router.post("/login", response_model=Token)
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """`username` do formulário OAuth2 = o EMAIL. `client_id` (opcional) =
    nome deste computador, só para a pessoa reconhecer a sessão depois."""
    # O IP vai para o service junto com o email, para o limite por IP funcionar.
    # O service checa email E IP antes da senha (ver service.py: não revela
    # qual limite estourou nem se o email existe).
    token = AuthService(db).login(form.username, form.password, client_ip=_client_ip(request),
                                  user_agent=request.headers.get("user-agent"), nome_dispositivo=form.client_id)
    return Token(access_token=token)


@router.post("/logout", response_model=Message)
def logout(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Sai só deste PC: o token usado aqui para de valer na hora."""
    AuthService(db).logout(user)
    return Message(message="Sessão encerrada")


@router.get("/me", response_model=UserMe)
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return AuthService(db).me(user)


# ---------- o "save" de cada usuário ----------
@router.get("/me/preferencias", response_model=Preferencias)
def minhas_preferencias(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return AuthService(db).preferencias(user)


@router.patch("/me/preferencias", response_model=Preferencias)
def salvar_preferencias(data: PreferenciasUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Salva só os campos enviados. Vale em qualquer PC em que a pessoa entrar."""
    return AuthService(db).atualizar_preferencias(user, data)


@router.get("/me/atividade", response_model=MinhaAtividade)
def minha_atividade(dias: int = Query(30, ge=1, le=90), user: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    """O que EU fiz no período: bipagens por tipo e por dia, últimas leituras e ações de acesso."""
    return AuthService(db).atividade(user, dias)


# ---------- sessões: em quais PCs estou logado ----------
@router.get("/sessoes", response_model=list[SessaoOut])
def minhas_sessoes(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return AuthService(db).listar_sessoes(user)


@router.delete("/sessoes/{sessao_id}", response_model=Message)
def encerrar_sessao(sessao_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    AuthService(db).revogar_sessao(user, sessao_id)
    return Message(message="Sessão encerrada")


@router.post("/sessoes/encerrar-outras", response_model=Message)
def encerrar_outras(user: User = Depends(current_user), db: Session = Depends(get_db)):
    n = AuthService(db).revogar_outras(user)
    return Message(message=f"{n} sessão(ões) encerrada(s) nos outros dispositivos")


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
