from sqlalchemy import Boolean, Float, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin


class Cliente(Base, TimestampMixin):
    __tablename__ = "clientes"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str | None] = mapped_column(String(20), unique=True, index=True)
    nome: Mapped[str] = mapped_column(String(150), index=True)
    documento: Mapped[str] = mapped_column(String(14), unique=True)  # CPF/CNPJ só dígitos
    email: Mapped[str | None] = mapped_column(String(150))
    telefone: Mapped[str | None] = mapped_column(String(20))
    endereco: Mapped[str | None] = mapped_column(String(255))
    cidade: Mapped[str | None] = mapped_column(String(100))
    uf: Mapped[str | None] = mapped_column(String(2))
    latitude: Mapped[float | None] = mapped_column(Float)   # para o mapa de despacho
    longitude: Mapped[float | None] = mapped_column(Float)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
