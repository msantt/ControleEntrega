from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.paletes.models import PaleteStatus


class EventoOut(BaseModel):
    de_status: PaleteStatus | None
    para_status: PaleteStatus
    criado_em: datetime
    usuario: str | None
    entregador_codigo: str | None
    motivo: str | None
    dispositivo: str | None = None


class PaleteOut(BaseModel):
    codigo: str
    sequencia: int
    total_paletes: int           # quantos paletes (não cancelados) a NF tem -> "3 de 5"
    quantidade: int
    status: PaleteStatus
    pedido_numero: str
    nf: str
    cliente_codigo: str
    cliente_nome: str
    entregador_codigo: str | None
    entregador_nome: str | None
    motivo: str | None
    proximos: list[PaleteStatus]
    created_at: datetime
    updated_at: datetime
    eventos: list[EventoOut] | None = None


class GerarPaletesIn(BaseModel):
    quantidade_por_palete: int = Field(gt=0, le=1_000_000)


class ScanIn(BaseModel):
    codigo: str = Field(min_length=3, max_length=50)  # texto lido do QR / código de barras
    para: PaleteStatus
    entregador_codigo: str | None = None  # obrigatório ao CARREGAR
    motivo: str | None = Field(default=None, max_length=500)  # obrigatório ao RECUSAR


class PaleteAtual(BaseModel):
    codigo: str
    sequencia: int
    quantidade: int
    status: PaleteStatus
    posicao: str  # "3/5"


class ResumoFaturamento(BaseModel):
    nf: str
    pedido_numero: str
    faturado: int
    paletizado: int
    a_paletizar: int
    total_paletes: int
    paletes_por_status: dict[str, int]
    quantidade_por_status: dict[str, int]
    entregue: int
    palete_atual: PaleteAtual | None
