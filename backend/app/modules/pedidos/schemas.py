from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.pedidos.domain import NUMERO_RE
from app.modules.pedidos.models import PedidoStatus


class ItemIn(BaseModel):
    material_codigo: str
    quantidade: int = Field(gt=0, le=10_000_000)


class PedidoCreate(BaseModel):
    numero: str = Field(pattern=NUMERO_RE)
    cliente_codigo: str
    observacao: str | None = Field(default=None, max_length=1000)
    itens: list[ItemIn] = Field(min_length=1)

    @field_validator("numero")
    @classmethod
    def _num(cls, v: str) -> str:
        return v.upper()


class PedidoUpdate(BaseModel):
    observacao: str | None = Field(default=None, max_length=1000)


class ItemOut(BaseModel):
    material_codigo: str
    material_nome: str
    unidade: str
    quantidade: int


class ClienteResumo(BaseModel):
    codigo: str
    nome: str


class PedidoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    numero: str
    status: PedidoStatus
    cliente: ClienteResumo
    observacao: str | None
    itens: list[ItemOut]
    quantidade_total: int
    created_at: datetime
