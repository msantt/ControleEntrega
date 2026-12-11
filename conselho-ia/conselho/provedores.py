"""Adaptadores: cada IA fala um "dialeto" de API diferente.

Pense num tradutor de tomada: o conselho só conhece UMA tomada,
`await membro.responder(sistema, mensagens) -> str`. Cada adaptador converte
esse formato único para a API real da empresa (Anthropic, OpenAI, Google...).

- AnthropicProvedor: SDK oficial `anthropic` (Claude).
- OpenAICompatProvedor: SDK `openai`, que serve para TODO mundo que copiou o
  formato da OpenAI: OpenAI, Gemini (endpoint compatível), Groq, DeepSeek,
  OpenRouter, Ollama, LM Studio...
- EcoProvedor: IA falsa, offline, para testar o sistema sem gastar 1 centavo.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

Mensagens = list[dict]  # [{"role": "user"|"assistant", "content": "..."}]


@dataclass
class Membro:
    nome: str
    provedor: str
    modelo: str
    persona: str = ""
    chave_env: str | None = None
    base_url: str | None = None
    base_url_env: str | None = None
    local: bool = False
    _cliente: object = field(default=None, repr=False)

    async def responder(self, sistema: str, mensagens: Mensagens) -> str:  # pragma: no cover - sobrescrito
        raise NotImplementedError


class AnthropicProvedor(Membro):
    async def responder(self, sistema: str, mensagens: Mensagens) -> str:
        import anthropic

        if self._cliente is None:
            self._cliente = anthropic.AsyncAnthropic(api_key=os.environ.get(self.chave_env or "ANTHROPIC_API_KEY"))
        # beta.messages: necessário para `fallbacks` (se o modelo recusar por
        # política, a própria API refaz a chamada num modelo reserva).
        resp = await self._cliente.beta.messages.create(
            model=self.modelo,
            max_tokens=16000,
            system=sistema,
            messages=mensagens,
            thinking={"type": "adaptive"},
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if resp.stop_reason == "refusal":
            return "(recusei responder a este pedido)"
        return "".join(b.text for b in resp.content if b.type == "text").strip()


class OpenAICompatProvedor(Membro):
    async def responder(self, sistema: str, mensagens: Mensagens) -> str:
        from openai import AsyncOpenAI

        if self._cliente is None:
            base = os.environ.get(self.base_url_env) if self.base_url_env else self.base_url
            chave = "ollama" if self.local else os.environ.get(self.chave_env or "")
            self._cliente = AsyncOpenAI(api_key=chave, base_url=base)
        resp = await self._cliente.chat.completions.create(
            model=self.modelo,
            messages=[{"role": "system", "content": sistema}, *mensagens],
        )
        return (resp.choices[0].message.content or "").strip()


class EcoProvedor(Membro):
    """IA de mentira: devolve texto previsível. Útil para testes e demo offline."""

    async def responder(self, sistema: str, mensagens: Mensagens) -> str:
        ultima = mensagens[-1]["content"] if mensagens else ""
        if "[[PLUGIN" not in ultima and "calcular" in ultima.lower() and "RESULTADO PLUGIN" not in ultima:
            return "Vou conferir a conta. [[PLUGIN calculadora: 2**10]]"
        return f"[{self.nome}] ({self.persona or 'sem persona'}) analisei: {ultima[:160]}"


PROVEDORES = {
    "anthropic": AnthropicProvedor,
    "openai_compat": OpenAICompatProvedor,
    "eco": EcoProvedor,
}


def criar_membro(cfg: dict) -> Membro:
    classe = PROVEDORES[cfg["provedor"]]
    campos = {k: v for k, v in cfg.items() if k in Membro.__dataclass_fields__ and not k.startswith("_")}
    return classe(**campos)


def membro_disponivel(m: Membro) -> bool:
    """Uma IA só entra no conselho se a chave (ou URL local) existir no ambiente."""
    if m.provedor == "eco":
        return True
    return bool(m.chave_env and os.environ.get(m.chave_env))
