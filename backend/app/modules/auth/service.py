from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import utcnow
from app.core.email import EmailError, send_email
from app.core.exceptions import DomainError, Unauthorized
from app.core.ratelimit import login_limiter, reset_limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.modules.acesso import guard
from app.modules.acesso.repository import AcessoRepository
from app.modules.auth import tokens
from app.modules.auth.models import User
from app.modules.auth.repository import UserRepository
from app.modules.auth.schemas import CargoResumo, TokenInfo, UserMe

_DUMMY = hash_password("senha-falsa-para-igualar-o-tempo")  # evita revelar se o email existe pelo tempo de resposta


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
    def login(self, email: str, password: str) -> str:
        chave = email.strip().lower()
        login_limiter.check(chave)
        user = self.users.get_by_email(chave)
        ok = False
        if user and user.ativo and user.password_hash and not user.pendente:
            ok = verify_password(password, user.password_hash)
        else:
            verify_password(password, _DUMMY)
        if not ok:
            login_limiter.fail(chave)
            raise Unauthorized("Email ou senha inválidos")  # mesma mensagem para qualquer causa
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

    def esqueci_senha(self, email: str) -> None:
        """Sempre responde igual (não revela se o email existe). Limita pedidos por email para não virar spam."""
        chave = email.strip().lower()
        if reset_limiter.blocked(chave):
            return
        reset_limiter.fail(chave)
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
