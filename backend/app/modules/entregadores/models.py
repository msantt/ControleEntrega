from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin


class Entregador(Base, TimestampMixin):
    __tablename__ = "entregadores"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str | None] = mapped_column(String(20), unique=True, index=True)
    nome: Mapped[str] = mapped_column(String(150), index=True)
    cpf: Mapped[str] = mapped_column(String(11), unique=True)
    telefone: Mapped[str | None] = mapped_column(String(20))
    placa: Mapped[str | None] = mapped_column(String(10))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
