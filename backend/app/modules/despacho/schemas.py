from datetime import datetime

from pydantic import BaseModel

from app.modules.paletes.models import PaleteStatus


class CardPalete(BaseModel):
    codigo: str
    sequencia: int
    pedido_numero: str
    nf: str
    cliente_nome: str
    quantidade: int
    entregador_nome: str | None
    motivo: str | None
    updated_at: datetime


class Coluna(BaseModel):
    status: PaleteStatus
    total: int        # nº de paletes nesse status
    quantidade: int   # soma de unidades nesse status
    paletes: list[CardPalete]


class MapaDespacho(BaseModel):
    colunas: list[Coluna]
    atualizado_em: datetime


class PontoFabrica(BaseModel):
    nome: str
    latitude: float
    longitude: float


class ClienteGeo(BaseModel):
    id: int
    codigo: str | None
    nome: str
    cidade: str | None
    uf: str | None
    latitude: float | None
    longitude: float | None
    contagem: dict[str, int]  # nº de paletes por status
    quantidade: int           # unidades somadas
    situacao: str             # problema | em_rota | na_fabrica | entregue  (define a cor no mapa)


class GeoDespacho(BaseModel):
    fabrica: PontoFabrica | None
    clientes: list[ClienteGeo]          # com coordenada: vão para o mapa
    sem_localizacao: list[ClienteGeo]   # sem coordenada: aparecem numa lista ao lado
    atualizado_em: datetime


class PontoSerie(BaseModel):
    dia: str
    entregues: int
    recusados: int


class ResumoDespacho(BaseModel):
    total_paletes: int
    paletes_por_status: dict[str, int]
    quantidade_por_status: dict[str, int]
    pedidos_por_status: dict[str, int]
    serie: list[PontoSerie]


class EventoFeed(BaseModel):
    codigo: str
    de_status: str | None
    para_status: str
    criado_em: datetime
    usuario: str | None
    pedido_numero: str
    nf: str
    cliente_nome: str
    dispositivo: str | None = None
    motivo: str | None
