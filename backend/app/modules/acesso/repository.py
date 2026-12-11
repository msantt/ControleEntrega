from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.modules.acesso.catalogo import NIVEL_ADMIN, TODAS
from app.modules.acesso.guard import calcular_permissoes
from app.modules.acesso.models import AcessoAuditoria, Cargo, CargoPermissao, Setor, UsuarioPermissao
from app.modules.auth.models import User


class AcessoRepository:
    def __init__(self, db: Session):
        self.db = db

    # ---- contexto de permissões (usado em TODA requisição autenticada) ----
    def permissoes_cargo(self, cargo_id: int | None) -> set[str]:
        if cargo_id is None:
            return set()
        return set(self.db.scalars(select(CargoPermissao.permissao).where(CargoPermissao.cargo_id == cargo_id)))

    def overrides(self, user_id: int) -> tuple[set[str], set[str]]:
        rows = self.db.execute(
            select(UsuarioPermissao.permissao, UsuarioPermissao.concedida).where(UsuarioPermissao.user_id == user_id)
        ).all()
        return {p for p, c in rows if c}, {p for p, c in rows if not c}

    def contexto(self, user: User) -> tuple[set[str], int]:
        """(permissões efetivas, nível). Admin = tudo. Cargo inativo/ausente = só exceções individuais, nível 0."""
        if user.is_admin:
            return set(TODAS), NIVEL_ADMIN
        cargo = user.cargo
        ativo = cargo is not None and cargo.ativo and cargo.setor.ativo
        base = self.permissoes_cargo(cargo.id) if ativo else set()
        conc, neg = self.overrides(user.id)
        return calcular_permissoes(False, base, conc, neg), (cargo.nivel if ativo else 0)

    # ---- setores ----
    def setor(self, id_: int) -> Setor | None:
        return self.db.get(Setor, id_)

    def setores(self) -> list[Setor]:
        return list(self.db.scalars(select(Setor).order_by(Setor.nome)))

    def setor_por_nome(self, nome: str) -> Setor | None:
        return self.db.scalar(select(Setor).where(func.lower(Setor.nome) == nome.strip().lower()))

    # ---- cargos ----
    def cargo(self, id_: int) -> Cargo | None:
        return self.db.get(Cargo, id_)

    def cargos(self) -> list[Cargo]:
        return list(self.db.scalars(select(Cargo).join(Setor).order_by(Setor.nome, Cargo.nivel, Cargo.nome)).unique())

    def perms_por_cargo(self) -> dict[int, list[str]]:
        out: dict[int, list[str]] = {}
        stmt = select(CargoPermissao.cargo_id, CargoPermissao.permissao).order_by(CargoPermissao.permissao)
        for cid, p in self.db.execute(stmt):
            out.setdefault(cid, []).append(p)
        return out

    def usuarios_por_cargo(self) -> dict[int, int]:
        rows = self.db.execute(select(User.cargo_id, func.count()).where(User.cargo_id.is_not(None)).group_by(User.cargo_id))
        return {cid: n for cid, n in rows}

    def definir_permissoes_cargo(self, cargo_id: int, perms: set[str]) -> None:
        self.db.execute(delete(CargoPermissao).where(CargoPermissao.cargo_id == cargo_id))
        self.db.add_all(CargoPermissao(cargo_id=cargo_id, permissao=p) for p in sorted(perms))
        self.db.flush()

    # ---- exceções individuais ----
    def definir_overrides(self, user_id: int, concedidas: set[str], negadas: set[str]) -> None:
        self.db.execute(delete(UsuarioPermissao).where(UsuarioPermissao.user_id == user_id))
        self.db.add_all(UsuarioPermissao(user_id=user_id, permissao=p, concedida=True) for p in sorted(concedidas))
        self.db.add_all(UsuarioPermissao(user_id=user_id, permissao=p, concedida=False) for p in sorted(negadas))
        self.db.flush()

    # ---- admins ----
    def admins_ativos(self) -> int:
        return self.db.scalar(select(func.count()).where(
            User.is_admin.is_(True), User.ativo.is_(True), User.password_hash.is_not(None))) or 0

    # ---- auditoria ----
    def registrar(self, ator: User | None, acao: str, alvo: str, detalhe: str | None = None) -> None:
        self.db.add(AcessoAuditoria(ator_id=ator.id if ator else None, acao=acao, alvo=alvo, detalhe=detalhe))

    def auditoria(self, limit: int) -> list[AcessoAuditoria]:
        return list(self.db.scalars(select(AcessoAuditoria).order_by(AcessoAuditoria.id.desc()).limit(limit)).unique())
