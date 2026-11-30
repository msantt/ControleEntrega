from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.validators import is_valid_cpf_or_cnpj, only_digits


class ClienteBase(BaseModel):
    nome: str = Field(min_length=2, max_length=150)
    documento: str
    email: str | None = Field(default=None, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    telefone: str | None = Field(default=None, max_length=20)
    endereco: str | None = Field(default=None, max_length=255)
    cidade: str | None = Field(default=None, max_length=100)
    uf: str | None = Field(default=None, min_length=2, max_length=2)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def _par(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Informe latitude e longitude juntas (ou nenhuma)")
        return self

    @field_validator("documento")
    @classmethod
    def _doc(cls, v: str) -> str:
        if not is_valid_cpf_or_cnpj(v):
            raise ValueError("CPF/CNPJ inválido")
        return only_digits(v)

    @field_validator("uf")
    @classmethod
    def _uf(cls, v):
        return v.upper() if v else v

    @field_validator("nome")
    @classmethod
    def _nome(cls, v: str) -> str:
        return v.strip()


class ClienteCreate(ClienteBase):
    pass


class ClienteUpdate(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=150)
    documento: str | None = None
    email: str | None = Field(default=None, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    telefone: str | None = None
    endereco: str | None = None
    cidade: str | None = None
    uf: str | None = Field(default=None, min_length=2, max_length=2)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    ativo: bool | None = None

    @model_validator(mode="after")
    def _par(self):
        enviados = {"latitude", "longitude"} & self.model_fields_set
        if enviados and (len(enviados) != 2 or (self.latitude is None) != (self.longitude is None)):
            raise ValueError("Informe latitude e longitude juntas (ou as duas vazias para remover)")
        return self

    @field_validator("documento")
    @classmethod
    def _doc(cls, v):
        if v is None:
            return v
        if not is_valid_cpf_or_cnpj(v):
            raise ValueError("CPF/CNPJ inválido")
        return only_digits(v)


class ClienteOut(ClienteBase):
    model_config = ConfigDict(from_attributes=True)
    codigo: str
    ativo: bool
