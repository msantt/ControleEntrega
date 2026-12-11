from datetime import date
from decimal import Decimal

from app.core.tipos import Dinheiro

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.faturamentos.models import FaturamentoStatus
from app.modules.pedidos.domain import NUMERO_RE


class FaturamentoCreate(BaseModel):
    numero_nf: str = Field(pattern=NUMERO_RE)
    pedido_numero: str
    quantidade: int = Field(gt=0, le=10_000_000)
    valor: Decimal | None = Field(default=None, ge=0)
    emitido_em: date | None = None

    @field_validator("numero_nf")
    @classmethod
    def _nf(cls, v: str) -> str:
        return v.upper()


class FaturamentoCancelarIn(BaseModel):
    # Motivo obrigatório: cancelar NF sem motivo some no histórico e
    # ninguém consegue explicar o estorno depois.
    motivo: str = Field(min_length=3, max_length=500)


class FaturamentoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    numero_nf: str
    pedido_numero: str
    cliente_nome: str
    quantidade: int
    valor: Dinheiro | None
    emitido_em: date
    status: FaturamentoStatus
    motivo_cancelamento: str | None = None
