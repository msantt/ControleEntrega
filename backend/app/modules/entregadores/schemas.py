from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import is_valid_cpf, only_digits


class EntregadorBase(BaseModel):
    nome: str = Field(min_length=2, max_length=150)
    cpf: str
    telefone: str | None = Field(default=None, max_length=20)
    placa: str | None = Field(default=None, max_length=10)

    @field_validator("cpf")
    @classmethod
    def _cpf(cls, v: str) -> str:
        if not is_valid_cpf(v):
            raise ValueError("CPF inválido")
        return only_digits(v)

    @field_validator("placa")
    @classmethod
    def _placa(cls, v):
        return v.upper().replace("-", "") if v else v


class EntregadorCreate(EntregadorBase):
    pass


class EntregadorUpdate(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=150)
    cpf: str | None = None
    telefone: str | None = None
    placa: str | None = None
    ativo: bool | None = None

    @field_validator("cpf")
    @classmethod
    def _cpf(cls, v):
        if v is None:
            return v
        if not is_valid_cpf(v):
            raise ValueError("CPF inválido")
        return only_digits(v)


class EntregadorOut(EntregadorBase):
    model_config = ConfigDict(from_attributes=True)
    codigo: str
    ativo: bool
