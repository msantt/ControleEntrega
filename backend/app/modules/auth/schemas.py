from pydantic import BaseModel, Field, field_validator

from app.core.validators import validar_senha


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CargoResumo(BaseModel):
    id: int
    nome: str
    setor: str
    nivel: int


class UserMe(BaseModel):
    id: int
    nome: str
    email: str
    is_admin: bool
    cargo: CargoResumo | None
    nivel: int
    permissoes: list[str]


class TokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class TokenInfo(BaseModel):
    email: str
    nome: str
    tipo: str


class DefinirSenhaIn(TokenIn):
    password: str = Field(max_length=72)

    _v = field_validator("password")(validar_senha)


class EsqueciSenhaIn(BaseModel):
    email: str = Field(max_length=150)


class AlterarSenhaIn(BaseModel):
    senha_atual: str = Field(max_length=72)
    nova_senha: str = Field(max_length=72)

    _v = field_validator("nova_senha")(validar_senha)
