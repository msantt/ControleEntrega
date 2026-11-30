from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin


class Faturamento(Base, TimestampMixin):
    """Nota fiscal emitida para (parte de) um pedido. Um pedido pode ter várias NFs (faturamento parcial)."""
    __tablename__ = "faturamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    numero_nf: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id", ondelete="RESTRICT"), index=True)
    quantidade: Mapped[int] = mapped_column(Integer)  # unidades faturadas nesta NF
    valor: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    emitido_em: Mapped[date] = mapped_column(Date, default=date.today)

    pedido = relationship("Pedido", lazy="joined")
