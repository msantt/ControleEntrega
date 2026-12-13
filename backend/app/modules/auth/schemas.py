from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import validar_senha


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CargoResumo(BaseModel):
    id: int
    nome: str
    setor: str
    nivel: int


def _rota_interna(v: str | None) -> str | None:
    # Só rota interna ("/algo"). Barra URL externa ("https://...") e
    # "//site.com" (que o navegador trata como outro domínio): a
    # preferência nunca pode virar um redirecionamento para fora.
    if v in (None, ""):
        return None
    if not v.startswith("/") or v.startswith("//") or ":" in v or "\\" in v:
        raise ValueError("Use uma rota interna do sistema, ex.: /pedidos")
    return v


class Preferencias(BaseModel):
    """O "save" de cada usuário: escolhas pessoais que seguem a PESSOA, em
    qualquer PC em que ela entrar (ficam no banco, não no navegador).

    `extra="forbid"`: chave desconhecida é recusada (422). Sem isso, qualquer
    cliente poderia encher o JSON do usuário com lixo, e um erro de digitação
    ("tem" em vez de "tema") passaria calado. Todo campo tem valor padrão:
    usuário novo, ou preferência criada numa versão futura, já nasce válido.
    """
    model_config = ConfigDict(extra="forbid")

    tema: Literal["sistema", "claro", "escuro"] = "sistema"
    pagina_inicial: str | None = Field(default=None, max_length=100)  # rota do front, ex.: "/pedidos"
    itens_por_pagina: Literal[20, 50, 100] = 20
    densidade: Literal["confortavel", "compacta"] = "confortavel"
    dashboard_dias: Literal[7, 30] = 7
    som_alertas: bool = True  # bipe/alerta sonoro quando chega recusa ao vivo

    _rota = field_validator("pagina_inicial")(_rota_interna)


class PreferenciasUpdate(BaseModel):
    """PATCH parcial: só os campos enviados mudam (mesmas regras de `Preferencias`)."""
    model_config = ConfigDict(extra="forbid")

    tema: Literal["sistema", "claro", "escuro"] | None = None
    pagina_inicial: str | None = Field(default=None, max_length=100)
    itens_por_pagina: Literal[20, 50, 100] | None = None
    densidade: Literal["confortavel", "compacta"] | None = None
    dashboard_dias: Literal[7, 30] | None = None
    som_alertas: bool | None = None

    _rota = field_validator("pagina_inicial")(_rota_interna)


class UserMe(BaseModel):
    id: int
    nome: str
    email: str
    is_admin: bool
    cargo: CargoResumo | None
    nivel: int
    permissoes: list[str]
    preferencias: Preferencias = Preferencias()
    ultimo_login_em: datetime | None = None
    sessao_id: int | None = None  # a sessão DESTE navegador (para a tela marcar "este PC")


class SessaoOut(BaseModel):
    id: int
    dispositivo: str | None
    ip: str | None
    criado_em: datetime
    ultimo_uso_em: datetime
    expira_em: datetime
    atual: bool  # True = é a sessão deste navegador


class EventoMeu(BaseModel):
    codigo: str
    de_status: str | None
    para_status: str
    criado_em: datetime
    dispositivo: str | None
    motivo: str | None


class AcaoMinha(BaseModel):
    acao: str
    alvo: str
    detalhe: str | None
    criado_em: datetime


class PontoDia(BaseModel):
    dia: date
    bipagens: int


class MinhaAtividade(BaseModel):
    """Painel "Minha atividade": o que ESTE usuário fez no período."""
    dias: int
    total_bipagens: int
    por_status: dict[str, int]
    por_dia: list[PontoDia]
    eventos: list[EventoMeu]
    acoes: list[AcaoMinha]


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
