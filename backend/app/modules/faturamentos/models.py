import enum
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, Enum, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin


class FaturamentoStatus(str, enum.Enum):
    """Status da NF. ATIVA vale; CANCELADA foi estornada.

    Por que a NF tem status próprio em vez de só existir ou não: excluir
    a NF apagaria o registro do que foi faturado. Cancelar mantém a NF
    no histórico (com motivo) e devolve o saldo ao pedido, sem apagar nada.
    """
    ATIVA = "ATIVA"
    CANCELADA = "CANCELADA"


class Faturamento(Base, TimestampMixin):
    """Nota fiscal emitida para (parte de) um pedido. Um pedido pode ter várias NFs (faturamento parcial)."""
    __tablename__ = "faturamentos"

    id: Mapped[int] = mapped_column(primary_key=True)
    numero_nf: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id", ondelete="RESTRICT"), index=True)
    quantidade: Mapped[int] = mapped_column(Integer)  # unidades faturadas nesta NF
    valor: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    emitido_em: Mapped[date] = mapped_column(Date, default=date.today)
    # Status da NF (migration 0005). NF cancelada não gera palete e não
    # conta no saldo faturado do pedido — o saldo volta.
    status: Mapped[FaturamentoStatus] = mapped_column(
        Enum(FaturamentoStatus, native_enum=False, length=20), default=FaturamentoStatus.ATIVA, index=True
    )
    # Motivo do cancelamento, quando houver. Sem motivo, depois ninguém
    # sabe por que a NF foi estornada.
    motivo_cancelamento: Mapped[str | None] = mapped_column(Text)

    pedido = relationship("Pedido", lazy="joined")
