from pydantic import BaseModel, ConfigDict, Field, field_validator


class MaterialBase(BaseModel):
    nome: str = Field(min_length=2, max_length=150)
    unidade: str = Field(default="UN", min_length=1, max_length=10)

    @field_validator("unidade")
    @classmethod
    def _un(cls, v: str) -> str:
        return v.strip().upper()


class MaterialCreate(MaterialBase):
    pass


class MaterialUpdate(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=150)
    unidade: str | None = Field(default=None, max_length=10)
    ativo: bool | None = None


class MaterialOut(MaterialBase):
    model_config = ConfigDict(from_attributes=True)
    codigo: str
    ativo: bool
