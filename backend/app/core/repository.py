"""Repositório base: o ÚNICO lugar onde existe SQL genérico de CRUD/listagem."""
from typing import Generic, TypeVar

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.busca import ESCAPE, padrao_busca

T = TypeVar("T")


class BaseRepository(Generic[T]):
    model: type[T]
    prefix: str | None = None          # ex.: "CLI" -> CLI0001
    search_fields: tuple[str, ...] = ()  # colunas usadas na busca livre `q`

    def __init__(self, db: Session):
        self.db = db

    def get(self, id_: int) -> T | None:
        return self.db.get(self.model, id_)

    def get_by_codigo(self, codigo: str) -> T | None:
        return self.db.scalar(select(self.model).where(self.model.codigo == codigo.strip().upper()))

    def list(self, skip: int = 0, limit: int = 20, q: str | None = None, **filters) -> tuple[list[T], int]:
        stmt = select(self.model)
        for col, val in filters.items():
            if val is not None:
                stmt = stmt.where(getattr(self.model, col) == val)
        if q:
            # Busca livre com `padrao_busca` (ver app/core/busca.py): `%` e `_`
            # digitados pelo usuário são texto literal, não curinga — sem o
            # escape, buscar por `%` devolveria a tabela inteira. Vale para
            # todos os cadastros que usam este `list`: clientes, materiais,
            # entregadores e usuários (cada um com seus `search_fields`).
            like = padrao_busca(q)
            stmt = stmt.where(or_(*[getattr(self.model, f).ilike(like, escape=ESCAPE) for f in self.search_fields]))
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        items = self.db.scalars(stmt.order_by(self.model.id.desc()).offset(skip).limit(limit)).all()
        return list(items), total

    def add(self, obj: T) -> T:
        self.db.add(obj)
        self.db.flush()  # gera o id
        if self.prefix and getattr(obj, "codigo", None) is None:
            obj.codigo = f"{self.prefix}{obj.id:04d}"  # código derivado do id: sem corrida
        return obj

    def delete(self, obj: T) -> None:
        self.db.delete(obj)
        self.db.flush()
