import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin, utcnow


class PaleteStatus(str, enum.Enum):
    AGUARDANDO = "AGUARDANDO"    # etiqueta gerada, ainda na fábrica
    SEPARADO = "SEPARADO"        # conferido/separado para expedição
    CARREGADO = "CARREGADO"      # no veículo (entregador definido)
    EM_TRANSITO = "EM_TRANSITO"  # veículo saiu
    ENTREGUE = "ENTREGUE"        # cliente recebeu (final)
    RECUSADO = "RECUSADO"        # cliente recusou (exige motivo)
    DEVOLVIDO = "DEVOLVIDO"      # voltou para a fábrica
    CANCELADO = "CANCELADO"      # final


class Palete(Base, TimestampMixin):
    """Unidade rastreável. O código (QR/barras) é {pedido}-{NF}-{seq}, ex.: 45123-9981-003."""
    __tablename__ = "paletes"
    __table_args__ = (UniqueConstraint("faturamento_id", "sequencia", name="uq_palete_fat_seq"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    pedido_id: Mapped[int] = mapped_column(ForeignKey("pedidos.id", ondelete="RESTRICT"), index=True)
    faturamento_id: Mapped[int] = mapped_column(ForeignKey("faturamentos.id", ondelete="RESTRICT"), index=True)
    sequencia: Mapped[int] = mapped_column(Integer)
    quantidade: Mapped[int] = mapped_column(Integer)
    status: Mapped[PaleteStatus] = mapped_column(
        Enum(PaleteStatus, native_enum=False, length=20), default=PaleteStatus.AGUARDANDO, index=True
    )
    entregador_id: Mapped[int | None] = mapped_column(ForeignKey("entregadores.id", ondelete="RESTRICT"), index=True)
    motivo: Mapped[str | None] = mapped_column(Text)  # último motivo de recusa

    pedido = relationship("Pedido", lazy="joined")
    faturamento = relationship("Faturamento", lazy="joined")
    entregador = relationship("Entregador", lazy="joined")
    eventos: Mapped[list["PaleteEvento"]] = relationship(
        back_populates="palete", order_by="PaleteEvento.id", cascade="all, delete-orphan", lazy="select"
    )


class PaleteEvento(Base):
    """Trilha de auditoria: toda bipada/mudança vira uma linha. Nunca é editada."""
    __tablename__ = "palete_eventos"
    # "o que o usuário X fez no período" (Minha atividade / produtividade)
    __table_args__ = (Index("ix_palete_eventos_usuario_criado", "usuario_id", "criado_em"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    palete_id: Mapped[int] = mapped_column(ForeignKey("paletes.id", ondelete="CASCADE"), index=True)
    de_status: Mapped[str | None] = mapped_column(String(20))
    para_status: Mapped[str] = mapped_column(String(20), index=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    entregador_id: Mapped[int | None] = mapped_column(ForeignKey("entregadores.id", ondelete="SET NULL"))
    motivo: Mapped[str | None] = mapped_column(Text)
    dispositivo_id: Mapped[int | None] = mapped_column(ForeignKey("dispositivos.id", ondelete="SET NULL"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    palete = relationship("Palete", back_populates="eventos")
    usuario = relationship("User", lazy="joined")
    entregador = relationship("Entregador", lazy="joined")
    dispositivo = relationship("Dispositivo", lazy="joined")
