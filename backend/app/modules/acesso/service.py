from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import utcnow
from app.core.exceptions import Conflict, Forbidden, NotFound
from app.modules.acesso import guard
from app.modules.acesso.catalogo import GRUPOS
from app.modules.acesso.models import Cargo, Setor
from app.modules.acesso.repository import AcessoRepository
from app.modules.acesso.schemas import (
    CargoIn,
    CargoOut,
    ConviteIn,
    ConviteOut,
    GrupoPermissoes,
    PermissaoItem,
    SetorOut,
    UsuarioCargo,
    UsuarioDetalhe,
    UsuarioOut,
    UsuarioPermissoesIn,
)
from app.modules.auth.models import User
from app.modules.auth.repository import SessaoRepository, TokenRepository, UserRepository
from app.modules.auth.service import AuthService


def catalogo() -> list[GrupoPermissoes]:
    return [GrupoPermissoes(grupo=g, permissoes=[PermissaoItem(chave=k, descricao=d, nivel_minimo=n) for k, d, n in itens])
            for g, itens in GRUPOS]


def pendencias(u: User) -> list[str]:
    out = []
    if u.ativo and not u.is_admin and not u.cargo:
        out.append("Sem cargo: não consegue fazer nada no sistema")
    if u.email.endswith("@controle.local"):
        out.append("Email provisório (veio da migração): não recebe convite nem recuperação de senha")
    return out


def usuario_out(u: User) -> UsuarioOut:
    c = u.cargo
    return UsuarioOut(
        id=u.id, nome=u.nome, email=u.email, is_admin=u.is_admin, ativo=u.ativo, ultimo_login_em=u.ultimo_login_em,
        status="inativo" if not u.ativo else ("pendente" if u.pendente else "ativo"),
        email_verificado_em=u.email_verificado_em, created_at=u.created_at, pendencias=pendencias(u),
        cargo=UsuarioCargo(id=c.id, nome=c.nome, setor=c.setor.nome, nivel=c.nivel) if c else None,
    )


class AcessoService:
    """Setores, cargos e usuários. `ator` = quem está fazendo a ação (para auditoria e anti-escalada)."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = AcessoRepository(db)
        self.users = UserRepository(db)

    # ================= regras de segurança =================
    def _nao_exercivel(self, ator: User, perms: set[str]) -> list[str]:
        """Permissões que o ator NÃO poderia exercer ele mesmo (ninguém concede o que não tem)."""
        return sorted(p for p in perms if not guard.pode(ator, p))

    def _checar_escalada(self, ator: User, perms: set[str]) -> None:
        if ator.is_admin:
            return
        extra = self._nao_exercivel(ator, perms)
        if extra:
            raise Forbidden(f"Você não pode conceder permissões que você mesmo não pode exercer: {', '.join(extra)}")

    def _checar_alvo(self, ator: User, alvo: User) -> None:
        if ator.is_admin:
            return
        if alvo.is_admin:
            raise Forbidden("Só administradores podem alterar administradores")
        if alvo.id == ator.id:
            raise Forbidden("Você não pode alterar o seu próprio acesso")
        _, nivel_alvo = self.repo.contexto(alvo)
        if nivel_alvo > ator.nivel:
            raise Forbidden("Você não pode alterar alguém de nível superior ao seu")

    def _checar_cargo(self, ator: User, cargo: Cargo) -> None:
        if ator.is_admin:
            return
        if cargo.nivel > ator.nivel:
            raise Forbidden("Você não pode atribuir um cargo de nível superior ao seu")
        self._checar_escalada(ator, set(self.repo.permissoes_cargo(cargo.id)))

    def _garantir_admin(self) -> None:
        self.db.flush()
        if self.repo.admins_ativos() < 1:
            self.db.rollback()
            raise Conflict("Operação bloqueada: o sistema precisa manter pelo menos um administrador ativo")

    # ================= setores =================
    def setores(self) -> list[SetorOut]:
        return [SetorOut(id=s.id, nome=s.nome, ativo=s.ativo) for s in self.repo.setores()]

    def criar_setor(self, ator: User, nome: str) -> SetorOut:
        if self.repo.setor_por_nome(nome):
            raise Conflict("Já existe um setor com esse nome")
        s = Setor(nome=nome.strip())
        self.db.add(s)
        self.db.flush()
        self.repo.registrar(ator, "setor_criado", s.nome)
        self.db.commit()
        return SetorOut(id=s.id, nome=s.nome, ativo=s.ativo)

    def atualizar_setor(self, ator: User, id_: int, data: dict) -> SetorOut:
        s = self.repo.setor(id_) or self._404("Setor")
        if "nome" in data and data["nome"]:
            outro = self.repo.setor_por_nome(data["nome"])
            if outro and outro.id != s.id:
                raise Conflict("Já existe um setor com esse nome")
            s.nome = data["nome"].strip()
        if data.get("ativo") is not None:
            s.ativo = data["ativo"]
        self.repo.registrar(ator, "setor_alterado", s.nome, str(data))
        self.db.commit()
        return SetorOut(id=s.id, nome=s.nome, ativo=s.ativo)

    def excluir_setor(self, ator: User, id_: int) -> None:
        s = self.repo.setor(id_) or self._404("Setor")
        try:
            self.db.delete(s)
            self.repo.registrar(ator, "setor_excluido", s.nome)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflict("Setor tem cargos vinculados; mova ou exclua os cargos antes (ou desative o setor)") from None

    # ================= cargos =================
    def _cargo_out(self, c: Cargo, perms: dict, qtd: dict) -> CargoOut:
        return CargoOut(id=c.id, nome=c.nome, nivel=c.nivel, ativo=c.ativo,
                        setor=SetorOut(id=c.setor.id, nome=c.setor.nome, ativo=c.setor.ativo),
                        permissoes=perms.get(c.id, []), qtd_usuarios=qtd.get(c.id, 0))

    def cargos(self) -> list[CargoOut]:
        perms, qtd = self.repo.perms_por_cargo(), self.repo.usuarios_por_cargo()
        return [self._cargo_out(c, perms, qtd) for c in self.repo.cargos()]

    def _cargo_out_um(self, c: Cargo) -> CargoOut:
        return self._cargo_out(c, {c.id: sorted(self.repo.permissoes_cargo(c.id))}, self.repo.usuarios_por_cargo())

    def criar_cargo(self, ator: User, data: CargoIn) -> CargoOut:
        if not self.repo.setor(data.setor_id):
            raise NotFound("Setor não encontrado")
        if not ator.is_admin and data.nivel > ator.nivel:
            raise Forbidden("Você não pode criar cargo de nível superior ao seu")
        c = Cargo(nome=data.nome.strip(), setor_id=data.setor_id, nivel=data.nivel)
        self.db.add(c)
        try:
            self.db.flush()
        except IntegrityError:
            self.db.rollback()
            raise Conflict("Já existe esse cargo nesse setor") from None
        self.repo.registrar(ator, "cargo_criado", c.nome, f"nível {c.nivel}")
        self.db.commit()
        self.db.refresh(c)
        return self._cargo_out_um(c)

    def atualizar_cargo(self, ator: User, id_: int, data: dict) -> CargoOut:
        c = self.repo.cargo(id_) or self._404("Cargo")
        if not ator.is_admin and c.nivel > ator.nivel:
            raise Forbidden("Você não pode alterar cargo de nível superior ao seu")
        if data.get("nivel") and not ator.is_admin and data["nivel"] > ator.nivel:
            raise Forbidden("Você não pode elevar um cargo acima do seu nível")
        if data.get("setor_id") and not self.repo.setor(data["setor_id"]):
            raise NotFound("Setor não encontrado")
        for k in ("nome", "setor_id", "nivel", "ativo"):
            if data.get(k) is not None:
                setattr(c, k, data[k].strip() if k == "nome" else data[k])
        try:
            self.db.flush()
        except IntegrityError:
            self.db.rollback()
            raise Conflict("Já existe esse cargo nesse setor") from None
        self.repo.registrar(ator, "cargo_alterado", c.nome, str(data))
        self.db.commit()
        self.db.refresh(c)
        return self._cargo_out_um(c)

    def definir_permissoes_cargo(self, ator: User, id_: int, perms: list[str]) -> CargoOut:
        c = self.repo.cargo(id_) or self._404("Cargo")
        if not ator.is_admin and c.nivel > ator.nivel:
            raise Forbidden("Você não pode alterar cargo de nível superior ao seu")
        novas, antigas = set(perms), self.repo.permissoes_cargo(c.id)
        self._checar_escalada(ator, novas - antigas)  # só vale para o que está sendo ADICIONADO
        self.repo.definir_permissoes_cargo(c.id, novas)
        self.repo.registrar(ator, "cargo_permissoes", c.nome,
                            f"+{sorted(novas - antigas)} -{sorted(antigas - novas)}")
        self.db.commit()
        return self._cargo_out_um(c)

    def excluir_cargo(self, ator: User, id_: int) -> None:
        c = self.repo.cargo(id_) or self._404("Cargo")
        if not ator.is_admin and c.nivel > ator.nivel:
            raise Forbidden("Você não pode excluir cargo de nível superior ao seu")
        try:
            self.db.delete(c)
            self.repo.registrar(ator, "cargo_excluido", c.nome)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflict("Há usuários com esse cargo; troque o cargo deles antes (ou desative o cargo)") from None

    # ================= usuários =================
    def usuario(self, id_: int) -> User:
        u = self.users.get(id_)
        if not u:
            raise NotFound("Usuário não encontrado")
        return u

    def listar_usuarios(self, skip, limit, q, status, cargo_id):
        items, total = self.users.list_filtered(skip, limit, q, status, cargo_id)
        return [usuario_out(u) for u in items], total

    def detalhe(self, id_: int) -> UsuarioDetalhe:
        u = self.usuario(id_)
        perms, nivel = self.repo.contexto(u)
        conc, neg = self.repo.overrides(u.id)
        base = self.repo.permissoes_cargo(u.cargo_id)
        return UsuarioDetalhe(**usuario_out(u).model_dump(), nivel=nivel, permissoes_cargo=sorted(base),
                              concedidas=sorted(conc), negadas=sorted(neg), efetivas=sorted(perms))

    def _convite_out(self, u: User, res) -> ConviteOut:
        return ConviteOut(usuario=usuario_out(u), email_enviado=res.enviado, email_erro=res.erro,
                          convite_link=res.link if get_settings().EMAIL_MODE == "console" else None)

    def convidar(self, ator: User, data: ConviteIn) -> ConviteOut:
        if data.is_admin and not ator.is_admin:
            raise Forbidden("Só administradores podem criar administradores")
        email = data.email.strip().lower()
        if self.users.get_by_email(email):
            raise Conflict("Já existe um usuário com esse email")
        if data.cargo_id is None and not data.is_admin:
            raise Conflict("Escolha um cargo para o usuário (sem cargo ele não teria nenhuma permissão)")
        cargo = None
        if data.cargo_id is not None:
            cargo = self.repo.cargo(data.cargo_id) or self._404("Cargo")
            if not cargo.ativo:
                raise Conflict("Cargo inativo")
            self._checar_cargo(ator, cargo)
        u = User(email=email, nome=data.nome.strip(), is_admin=data.is_admin, cargo_id=cargo.id if cargo else None)
        self.db.add(u)
        self.db.flush()
        self.repo.registrar(ator, "usuario_convidado", email, f"cargo={cargo.nome if cargo else '-'} admin={data.is_admin}")
        res = AuthService(self.db).emitir_convite(u)  # faz commit
        self.db.refresh(u)
        return self._convite_out(u, res)

    def reenviar_convite(self, ator: User, id_: int) -> ConviteOut:
        u = self.usuario(id_)
        self._checar_alvo(ator, u)
        if not u.pendente:
            raise Conflict("Este usuário já ativou a conta. Para trocar a senha, ele pode usar 'Esqueci minha senha'")
        if not u.ativo:
            raise Conflict("Usuário inativo")
        self.repo.registrar(ator, "convite_reenviado", u.email)
        res = AuthService(self.db).emitir_convite(u)
        return self._convite_out(u, res)

    def atualizar_usuario(self, ator: User, id_: int, data: dict) -> UsuarioDetalhe:
        u = self.usuario(id_)
        self._checar_alvo(ator, u)
        mudancas = []
        if data.get("nome"):
            u.nome = data["nome"].strip()
            mudancas.append("nome")
        if data.get("email") and data["email"] != u.email:
            novo = data["email"]
            outro = self.users.get_by_email(novo)
            if outro and outro.id != u.id:
                raise Conflict("Já existe um usuário com esse email")
            antigo, u.email = u.email, novo
            TokenRepository(self.db).invalidar_pendentes(u.id, utcnow())  # links já enviados ao email antigo morrem
            mudancas.append(f"email {antigo} -> {novo}")
        if "cargo_id" in data and data["cargo_id"] != u.cargo_id:
            if data["cargo_id"] is None:
                u.cargo_id = None
            else:
                cargo = self.repo.cargo(data["cargo_id"]) or self._404("Cargo")
                if not cargo.ativo:
                    raise Conflict("Cargo inativo")
                self._checar_cargo(ator, cargo)
                u.cargo_id = cargo.id
            mudancas.append(f"cargo={data['cargo_id']}")
        if data.get("ativo") is not None and data["ativo"] != u.ativo:
            if not data["ativo"] and u.id == ator.id:
                raise Conflict("Você não pode desativar a si mesmo")
            u.ativo = data["ativo"]
            if not u.ativo:
                # Desativar já barrava na próxima requisição (deps confere
                # `ativo`); revogar as sessões deixa isso explícito na tela
                # de sessões e não depende de ninguém lembrar dessa regra.
                SessaoRepository(self.db).revogar_do_usuario(u.id, utcnow())
            mudancas.append(f"ativo={u.ativo}")
        if data.get("is_admin") is not None and data["is_admin"] != u.is_admin:
            if not ator.is_admin:
                raise Forbidden("Só administradores podem promover ou rebaixar administradores")
            u.is_admin = data["is_admin"]
            mudancas.append(f"admin={u.is_admin}")
        self._garantir_admin()
        self.repo.registrar(ator, "usuario_alterado", u.email, ", ".join(mudancas) or "sem mudanças")
        self.db.commit()
        self.db.refresh(u)
        return self.detalhe(u.id)

    def definir_permissoes_usuario(self, ator: User, id_: int, data: UsuarioPermissoesIn) -> UsuarioDetalhe:
        u = self.usuario(id_)
        self._checar_alvo(ator, u)
        conc, neg = set(data.concedidas), set(data.negadas)
        if conc & neg:
            raise Conflict(f"Permissão marcada como liberada e negada ao mesmo tempo: {', '.join(sorted(conc & neg))}")
        antes_c, _ = self.repo.overrides(u.id)
        self._checar_escalada(ator, conc - antes_c)  # só o que está sendo ADICIONADO
        self.repo.definir_overrides(u.id, conc, neg)
        self.repo.registrar(ator, "usuario_permissoes", u.email, f"liberadas={sorted(conc)} negadas={sorted(neg)}")
        self.db.commit()
        return self.detalhe(u.id)

    def encerrar_sessoes(self, ator: User, id_: int) -> int:
        """Derruba todos os logins de um usuário (ex.: celular perdido, PC
        compartilhado esquecido logado). Mesmas regras de alvo das outras
        ações: ninguém mexe em quem é de nível acima nem em admin."""
        u = self.usuario(id_)
        self._checar_alvo(ator, u)
        n = SessaoRepository(self.db).revogar_do_usuario(u.id, utcnow())
        self.repo.registrar(ator, "sessoes_encerradas", u.email, f"{n} sessão(ões)")
        self.db.commit()
        return n

    def auditoria(self, limit: int):
        return self.repo.auditoria(limit)

    def _404(self, o: str):
        raise NotFound(f"{o} não encontrado")
