from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.core.validators import validar_email, validar_nome_pessoa
from app.modules.acesso.catalogo import TODAS


def _chaves_validas(v: list[str]) -> list[str]:
    desconhecidas = sorted(set(v) - set(TODAS))
    if desconhecidas:
        raise ValueError(f"Permissão desconhecida: {', '.join(desconhecidas)}")
    return sorted(set(v))


# ---------- catálogo ----------
class PermissaoItem(BaseModel):
    chave: str
    descricao: str
    nivel_minimo: int


class GrupoPermissoes(BaseModel):
    grupo: str
    permissoes: list[PermissaoItem]


# ---------- setores ----------
class SetorIn(BaseModel):
    nome: str = Field(min_length=2, max_length=80)


class SetorUpdate(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=80)
    ativo: bool | None = None


class SetorOut(BaseModel):
    id: int
    nome: str
    ativo: bool


# ---------- cargos ----------
class CargoIn(BaseModel):
    nome: str = Field(min_length=2, max_length=80)
    setor_id: int
    nivel: int = Field(ge=1, le=5)


class CargoUpdate(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=80)
    setor_id: int | None = None
    nivel: int | None = Field(default=None, ge=1, le=5)
    ativo: bool | None = None


class CargoPermissoesIn(BaseModel):
    permissoes: list[str]
    _v = field_validator("permissoes")(_chaves_validas)


class CargoOut(BaseModel):
    id: int
    nome: str
    nivel: int
    ativo: bool
    setor: SetorOut
    permissoes: list[str]
    qtd_usuarios: int


# ---------- usuários ----------
class UsuarioCargo(BaseModel):
    id: int
    nome: str
    setor: str
    nivel: int


class UsuarioOut(BaseModel):
    id: int
    nome: str
    email: str
    is_admin: bool
    ativo: bool
    status: str  # pendente | ativo | inativo
    email_verificado_em: datetime | None
    cargo: UsuarioCargo | None
    created_at: datetime
    ultimo_login_em: datetime | None = None
    pendencias: list[str] = []  # dados que precisam ser corrigidos para o acesso funcionar direito


class UsuarioDetalhe(UsuarioOut):
    nivel: int
    permissoes_cargo: list[str]
    concedidas: list[str]
    negadas: list[str]
    efetivas: list[str]


class ConviteIn(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    email: str = Field(max_length=150)
    cargo_id: int | None = None
    is_admin: bool = False
    _nome = field_validator("nome")(validar_nome_pessoa)
    _email = field_validator("email")(validar_email)


class ConviteOut(BaseModel):
    usuario: UsuarioOut
    email_enviado: bool
    email_erro: str | None
    convite_link: str | None  # SÓ no modo console (dev); em smtp nunca é devolvido


class UsuarioUpdate(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=120)
    cargo_id: int | None = None
    ativo: bool | None = None
    is_admin: bool | None = None
    email: str | None = Field(default=None, max_length=150)

    @field_validator("nome")
    @classmethod
    def _nome(cls, v):
        return validar_nome_pessoa(v) if v is not None else v

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        return validar_email(v) if v is not None else v


class UsuarioPermissoesIn(BaseModel):
    concedidas: list[str] = []
    negadas: list[str] = []
    _v = field_validator("concedidas", "negadas")(_chaves_validas)


class AuditoriaOut(BaseModel):
    id: int
    ator: str | None
    acao: str
    alvo: str
    detalhe: str | None
    criado_em: datetime
