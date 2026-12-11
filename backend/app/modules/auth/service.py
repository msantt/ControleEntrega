import logging
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import utcnow
from app.core.email import EmailError, send_email
from app.core.exceptions import DomainError, NotFound, TooManyRequests, Unauthorized
from app.core.ratelimit import login_ip_limiter, login_limiter, reset_ip_limiter, reset_limiter
from app.core.security import create_access_token, hash_password, novo_jti, token_expira_em, verify_password
from app.modules.acesso import guard
from app.modules.acesso.repository import AcessoRepository
from app.modules.auth import dispositivo, tokens
from app.modules.auth.atividade import AtividadeRepository
from app.modules.auth.models import Sessao, User
from app.modules.auth.repository import SessaoRepository, UserRepository
from app.modules.auth.schemas import (
    AcaoMinha,
    CargoResumo,
    EventoMeu,
    MinhaAtividade,
    PontoDia,
    Preferencias,
    PreferenciasUpdate,
    SessaoOut,
    TokenInfo,
    UserMe,
)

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
        self.sessoes = SessaoRepository(db)

    # ---------- login ----------
    def login(self, email: str, password: str, client_ip: str | None = None,
              user_agent: str | None = None, nome_dispositivo: str | None = None) -> str:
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
        return self._abrir_sessao(user, client_ip, user_agent, nome_dispositivo)

    def _abrir_sessao(self, user: User, ip: str | None, user_agent: str | None, nome: str | None) -> str:
        """Cada login vira uma linha em `sessoes` (o "crachá" daquele PC) e o
        token leva o jti dela. É isso que distingue cada usuário EM CADA PC."""
        agora, expira = utcnow(), token_expira_em()
        jti = novo_jti()
        self.sessoes.limpar_antigas(agora - timedelta(days=30))
        self.db.add(Sessao(user_id=user.id, jti=jti, ip=ip, user_agent=(user_agent or "")[:300] or None,
                           dispositivo=dispositivo.descrever(user_agent, nome), criado_em=agora,
                           ultimo_uso_em=agora, expira_em=expira))
        user.ultimo_login_em = agora
        self.db.commit()
        return create_access_token(str(user.id), jti, expira)

    def me(self, user: User) -> UserMe:
        c = user.cargo
        return UserMe(
            id=user.id, nome=user.nome, email=user.email, is_admin=user.is_admin,
            cargo=CargoResumo(id=c.id, nome=c.nome, setor=c.setor.nome, nivel=c.nivel) if c else None,
            nivel=user.nivel, permissoes=sorted(p for p in user.permissoes if guard.pode(user, p)),
            preferencias=self.preferencias(user), ultimo_login_em=user.ultimo_login_em,
            sessao_id=getattr(user, "sessao_id", None),
        )

    # ---------- sessões (cada PC/navegador logado) ----------
    def logout(self, user: User) -> None:
        """Sai SÓ deste PC: revoga a sessão do token usado na requisição."""
        s = self.sessoes.get(user.sessao_id) if getattr(user, "sessao_id", None) else None
        if s and s.revogada_em is None:
            s.revogada_em = utcnow()
            self.db.commit()

    def listar_sessoes(self, user: User) -> list[SessaoOut]:
        atual = getattr(user, "sessao_id", None)
        return [SessaoOut(id=s.id, dispositivo=s.dispositivo, ip=s.ip, criado_em=s.criado_em,
                          ultimo_uso_em=s.ultimo_uso_em, expira_em=s.expira_em, atual=s.id == atual)
                for s in self.sessoes.ativas_do_usuario(user.id, utcnow())]

    def revogar_sessao(self, user: User, sessao_id: int) -> None:
        s = self.sessoes.get(sessao_id)
        # Sessão de OUTRO usuário responde 404 (e não 403): não confirma que o id existe.
        if not s or s.user_id != user.id:
            raise NotFound("Sessão não encontrada")
        if s.revogada_em is None:
            s.revogada_em = utcnow()
            self.db.commit()

    def revogar_outras(self, user: User) -> int:
        """"Sair de todos os outros PCs" (ex.: esqueceu logado no PC da portaria)."""
        n = self.sessoes.revogar_do_usuario(user.id, utcnow(), exceto_id=getattr(user, "sessao_id", None))
        self.db.commit()
        return n

    # ---------- preferências (o "save" do usuário) ----------
    def preferencias(self, user: User) -> Preferencias:
        """Lê o JSON salvo e completa com os padrões. Se uma versão antiga
        salvou algo que hoje não vale mais, o campo inválido é descartado
        (volta ao padrão) em vez de quebrar o login do usuário."""
        salvo = dict(user.preferencias or {})
        validos = {}
        for campo in Preferencias.model_fields:
            if campo in salvo:
                try:
                    Preferencias(**{campo: salvo[campo]})
                    validos[campo] = salvo[campo]
                except ValueError:
                    pass
        return Preferencias(**validos)

    def atualizar_preferencias(self, user: User, data: PreferenciasUpdate) -> Preferencias:
        atual = self.preferencias(user).model_dump()
        mudou = data.model_dump(exclude_unset=True)
        # Revalida o conjunto inteiro (não só o pedaço enviado): o que vai
        # para o banco é sempre um objeto Preferencias completo e válido.
        novo = Preferencias(**{**atual, **mudou})
        # Atribui um dict NOVO: o SQLAlchemy só percebe mudança em coluna
        # JSON quando o objeto é trocado (mutar o dict no lugar passaria batido).
        user.preferencias = novo.model_dump()
        self.db.commit()
        return novo

    # ---------- minha atividade ----------
    def atividade(self, user: User, dias: int) -> MinhaAtividade:
        repo = AtividadeRepository(self.db)
        desde = utcnow() - timedelta(days=dias)
        por_status = repo.bipagens_por_status(user.id, desde)
        serie = repo.bipagens_por_dia(user.id, dias)
        return MinhaAtividade(
            dias=dias, total_bipagens=sum(por_status.values()), por_status=por_status,
            por_dia=[PontoDia(dia=d, bipagens=n) for d, n in serie],
            eventos=[EventoMeu(codigo=e.palete.codigo, de_status=e.de_status, para_status=e.para_status,
                               criado_em=e.criado_em, dispositivo=e.dispositivo.nome if e.dispositivo else None,
                               motivo=e.motivo) for e in repo.eventos_recentes(user.id, 20)],
            acoes=[AcaoMinha(acao=a.acao, alvo=a.alvo, detalhe=a.detalhe, criado_em=a.criado_em)
                   for a in repo.acoes_recentes(user.id, 20)],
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
        # Redefiniu a senha pelo link = pode ser que alguém tenha a senha
        # antiga. Derruba TODAS as sessões: quem estava logado com ela sai.
        self.sessoes.revogar_do_usuario(user.id, agora)
        self.acesso.registrar(user, "senha_definida", user.email, f"via {t.tipo}")
        self.db.commit()
        login_limiter.reset(user.email)

    def alterar_senha(self, user: User, atual: str, nova: str) -> None:
        if not user.password_hash or not verify_password(atual, user.password_hash):
            raise DomainError("Senha atual incorreta")
        user.password_hash = hash_password(nova)
        # Trocou a senha: derruba os OUTROS PCs (este continua logado). Antes,
        # tokens antigos valiam até expirar — limite conhecido, agora resolvido.
        n = self.sessoes.revogar_do_usuario(user.id, utcnow(), exceto_id=getattr(user, "sessao_id", None))
        self.acesso.registrar(user, "senha_alterada", user.email, f"{n} outra(s) sessão(ões) encerrada(s)" if n else None)
        self.db.commit()
