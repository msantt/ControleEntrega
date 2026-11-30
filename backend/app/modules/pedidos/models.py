import enum

from sqlalchemy import Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin


class PedidoStatus(str, enum.Enum):
    """Status DERIVADO dos paletes (ver pedidos/domain.py). Ninguém edita na mão."""
    ABERTO = "ABERTO"
    EM_SEPARACAO = "EM_SEPARACAO"
    EM_TRANSITO = "EM_TRANSITO"
    ENTREGA_PARCIAL = "ENTREGA_PARCIAL"
    ENTREGUE = "ENTREGUE"
    COM_RECUSA = "COM_RECUSA"
    CANCELADO = "CANCELADO"


class Pedido(Base, TimestampMixin):
    __tablename__ = "pedidos"

    id: Mapped[int] = mapped_column(primary_key=True)
    numero: Mapped[str] = mapped_column(String(20), unique=True, index=True)  # nº do pedido (ERP), só A-Z0-9
    cliente_id: Mapped[int] = mapped_column(ForeignKey("clientes.id", ondelete="RESTRICT"), index=True)
    status: Mapped[PedidoStatus] = mapped_column(
        Enum(PedidoStatus, native_enum=False, length=20), default=PedidoStatus.ABERTO, index=True
    )
    observacao: Mapped[str | None] = mapped_column(Text)

    cliente = relationship("Cliente", lazy="joined")
    itens: Mapped[list["PedidoItem"]] = relationship(
        back_populates="pedido", cascade="all, delete-orphan", lazy="selectin"
    )

    @property
    def quantidade_total(self) -> int:
        return sum(i.quantidade for i in self.itens)


class PedidoItem(Base):
    __tablename__ = "pedido_itens"

    id: Mapped[int] = mapped_column(primary_key=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id", ondelete="CASCADE"), index=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("materiais.id", ondelete="RESTRICT"))
    quantidade: Mapped[int] = mapped_column(Integer)

    pedido = relationship("Pedido", back_populates="itens")
    material = relationship("Material", lazy="joined")
