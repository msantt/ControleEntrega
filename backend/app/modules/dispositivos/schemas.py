from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DispositivoIn(BaseModel):
    nome: str = Field(min_length=2, max_length=80)


class DispositivoUpdate(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=80)
    ativo: bool | None = None


class DispositivoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nome: str
    token_prefixo: str
    ativo: bool
    ultimo_uso_em: datetime | None
    created_at: datetime


class DispositivoComToken(BaseModel):
    dispositivo: DispositivoOut
    token: str  # aparece só nesta resposta
