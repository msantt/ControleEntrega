"""Service base para cadastros simples (cliente, entregador, material).
Regras específicas ficam nas subclasses; HTTP não aparece aqui."""
from typing import Generic, TypeVar

from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, NotFound

T = TypeVar("T")


class CrudService(Generic[T]):
    repo_cls: type
    label = "Registro"
    duplicate_msg = "Já existe um registro com esses dados"

    def __init__(self, db: Session):
        self.db = db
        self.repo = self.repo_cls(db)

    def get(self, codigo: str) -> T:
        obj = self.repo.get_by_codigo(codigo)
        if not obj:
            raise NotFound(f"{self.label} '{codigo}' não encontrado")
        return obj

    def listar(self, skip: int, limit: int, q: str | None, **filters):
        return self.repo.list(skip=skip, limit=limit, q=q, **filters)

    def create(self, data: dict) -> T:
        try:
            obj = self.repo.add(self.repo.model(**data))
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflict(self.duplicate_msg) from None
        return obj

    def update(self, codigo: str, data: dict) -> T:
        obj = self.get(codigo)
        colunas = inspect(self.repo.model).columns
        for k, v in data.items():
            if v is None and not colunas[k].nullable:
                continue  # ex.: PATCH {"nome": null} não pode apagar campo obrigatório
            setattr(obj, k, v)
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflict(self.duplicate_msg) from None
        return obj

    def delete(self, codigo: str) -> None:
        obj = self.get(codigo)
        try:
            self.repo.delete(obj)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise Conflict(f"{self.label} está em uso (pedidos/paletes vinculados) e não pode ser excluído; desative-o") from None
