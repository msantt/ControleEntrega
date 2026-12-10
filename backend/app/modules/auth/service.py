import logging
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import utcnow
from app.core.email import EmailError, send_email
from app.core.exceptions import DomainError, TooManyRequests, Unauthorized
from app.core.ratelimit import login_ip_limiter, login_limiter, reset_ip_limiter, reset_limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.modules.acesso import guard
from app.modules.acesso.repository import AcessoRepository
from app.modules.auth import tokens
from app.modules.auth.models import User
from app.modules.auth.repository import UserRepository
from app.modules.auth.schemas import CargoResumo, TokenInfo, UserMe

# Log de segurança: só avisos de bloqueio, nunca senha nem token.
logger = logging.getLogger("controle_entrega.auth")

_DUMMY = hash_password("senha-falsa-para-igualar-o-tempo")  # evita revelar se o email existe pelo tempo de resposta


def _mascarar_email(email: str) -> str:
    # Mascara o email no log: mostra só o começo + o domínio, para investigar
    # um bloqueio sem expor o endereço inteiro em log (ex.: "ma***@t.com").
    # Email curto demais vira "***@domínio" em vez de quebrar o fatiamento.
    local, _, dominio = email.partition("@")
    inicio = local[:2] if len(local) >= 2 else "***"
    return f"{inicio}***@{dominio}" if dominio else f"{inicio}***"


@dataclass
class ResultadoEmail:
    link: str
    enviado: bool
    erro: str | None


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)
        self.acesso = AcessoRepository(db)

    # ---------- login ----------
    def login(self, email: str, password: str, client_ip: str | None = None) -> str:
        chave = email.strip().lower()
        # Checa os DOIS limites ANTES de verificar a senha, e com a mesma resposta
        # para os dois casos: se checássemos a senha primeiro, o tempo de resposta
        # (ou um erro diferente) revelaria se o email existe ou se está bloqueado.
        # E checar antes também evita gastar bcrypt — que é lento de propósito —
        # com um pedido que já vai ser recusado.
        if login_limiter.blocked(chave) or (client_ip and login_ip_limiter.blocked(client_ip)):
            # Loga o bloqueio para investigação, com o email mascarado e o IP.
            # Nunca loga a senha, nem diz na resposta qual limite estourou.
            logger.warning("login bloqueado por limite de tentativas ip=%s email=%s", client_ip, _mascarar_email(chave))
            raise TooManyRequests("Muitas tentativas. Aguarde alguns minutos e tente de novo")
        user = self.users.get_by_email(chave)
        ok = False
        if user and user.ativo and user.password_hash and not user.pendente:
            ok = verify_password(password, user.password_hash)
        else:
            verify_password(password, _DUMMY)
        if not ok:
            # Falha conta nos DOIS limiters: no do email (protege a conta) e no
            # do IP (protege contra varredura de muitas contas do mesmo lugar).
            login_limiter.fail(chave)
            if client_ip:
                login_ip_limiter.fail(client_ip)
            raise Unauthorized("Email ou senha inválidos")  # mesma mensagem para qualquer causa
        # Sucesso reseta SÓ o contador do email: a pessoa provou que sabe a senha,
        # então não faz sentido manter a conta travada. O contador do IP não é
        # resetado — ele mede o comportamento daquele IP, não de uma conta só.
        login_limiter.reset(chave)
        return create_access_token(str(user.id))

    def me(self, user: User) -> UserMe:
        c = user.cargo
        return UserMe(
            id=user.id, nome=user.nome, email=user.email, is_admin=user.is_admin,
            cargo=CargoResumo(id=c.id, nome=c.nome, setor=c.setor.nome, nivel=c.nivel) if c else None,
            nivel=user.nivel, permissoes=sorted(p for p in user.permissoes if guard.pode(user, p)),
        )

    # ---------- emails com link ----------
    def _link(self, raw: str) -> str:
        return f"{get_settings().FRONTEND_URL.rstrip('/')}/definir-senha?token={raw}"

    def _enviar(self, user: User, raw: str, assunto: str, corpo: str) -> ResultadoEmail:
        link = self._link(raw)
        try:
            send_email(user.email, assunto, corpo.format(nome=user.nome.split()[0], link=link))
            return ResultadoEmail(link, True, None)
        except EmailError as e:
            return ResultadoEmail(link, False, str(e))

    def emitir_convite(self, user: User) -> ResultadoEmail:
        s = get_settings()
        raw = tokens.emitir(self.db, user, "convite", timedelta(hours=s.INVITE_EXPIRE_HOURS))
        self.db.commit()  # o token precisa estar salvo ANTES de o link sair por email
        return self._enviar(user, raw, "Seu acesso ao ControleEntrega",
                            "Olá, {nome}!\n\nVocê foi convidado(a) para o ControleEntrega.\n"
                            "Clique no link abaixo para criar sua senha e confirmar seu email:\n\n{link}\n\n"
                            f"O link vale por {s.INVITE_EXPIRE_HOURS} horas e só funciona uma vez.")

    def esqueci_senha(self, email: str, client_ip: str | None = None) -> None:
        """Sempre responde igual (não revela se o email existe). Limita pedidos por email para não virar spam."""
        chave = email.strip().lower()
        # Mesma ideia do login: checa email E IP antes de fazer qualquer coisa,
        # e se estiver bloqueado volta em silêncio — responder 429 aqui revelaria
        # que aquele email/IP já pediu reset antes, ou seja, que ele existe/é usado.
        # Por isso o bloqueio de reset nunca aparece na resposta: a API sempre
        # devolve a mesma mensagem, e o log (mascarado) é o único registro.
        if reset_limiter.blocked(chave) or (client_ip and reset_ip_limiter.blocked(client_ip)):
            logger.warning("reset de senha bloqueado por limite de tentativas ip=%s email=%s", client_ip, _mascarar_email(chave))
            return
        # Conta o pedido nos DOIS limiters mesmo antes de saber se o email existe:
        # se só contássemos quando o email existe, um atacante poderia testar
        # quais emails estão cadastrados vendo quais pedidos contam para o limite.
        reset_limiter.fail(chave)
        if client_ip:
            reset_ip_limiter.fail(client_ip)
        user = self.users.get_by_email(chave)
        if not user or not user.ativo or user.pendente:
            return
        s = get_settings()
        raw = tokens.emitir(self.db, user, "reset", timedelta(minutes=s.RESET_EXPIRE_MINUTES))
        self.db.commit()
        self._enviar(user, raw, "Redefinir sua senha - ControleEntrega",
                     "Olá, {nome}!\n\nRecebemos um pedido para redefinir sua senha. Use o link:\n\n{link}\n\n"
                     f"Vale por {s.RESET_EXPIRE_MINUTES} minutos e só funciona uma vez. "
                     "Se não foi você, ignore este email.")

    # ---------- uso do link ----------
    def info_token(self, raw: str) -> TokenInfo:
        t = tokens.validar(self.db, raw)
        return TokenInfo(email=t.user.email, nome=t.user.nome, tipo=t.tipo)

    def definir_senha(self, raw: str, senha: str) -> None:
        t = tokens.validar(self.db, raw)
        user, agora = t.user, utcnow()
        if not user.ativo:
            raise DomainError("Usuário inativo. Fale com o administrador")
        user.password_hash = hash_password(senha)
        if user.email_verificado_em is None:
            user.email_verificado_em = agora  # abrir o link enviado ao email PROVA que a pessoa tem acesso a ele
        tokens.marcar_usado(self.db, t, agora)
        self.acesso.registrar(user, "senha_definida", user.email, f"via {t.tipo}")
        self.db.commit()
        login_limiter.reset(user.email)

    def alterar_senha(self, user: User, atual: str, nova: str) -> None:
        if not user.password_hash or not verify_password(atual, user.password_hash):
            raise DomainError("Senha atual incorreta")
        user.password_hash = hash_password(nova)
        self.acesso.registrar(user, "senha_alterada", user.email)
        self.db.commit()
