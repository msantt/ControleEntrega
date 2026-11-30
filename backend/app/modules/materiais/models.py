from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin


class Material(Base, TimestampMixin):
    """O que é produzido/expedido (antes 'Encomenda'). A QUANTIDADE não fica aqui:
    ela vive nos itens do pedido e nos paletes."""
    __tablename__ = "materiais"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str | None] = mapped_column(String(20), unique=True, index=True)
    nome: Mapped[str] = mapped_column(String(150), unique=True)
    unidade: Mapped[str] = mapped_column(String(10), default="UN")
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
