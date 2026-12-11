"""O Conselho: o orquestrador que faz as IAs conversarem.

Analogia: uma reunião de diretoria bem conduzida.

  1. BRIEFING   - a administradora (a "presidente da mesa") lê seu pedido e o
                  histórico, e escreve uma pauta clara para os conselheiros.
  2. RODADA 1   - cada IA responde SOZINHA e em paralelo. Isso evita o
                  "efeito manada": se a primeira opinião fosse pública, as
                  outras tenderiam a concordar com ela.
  3. DEBATE     - cada IA vê as respostas das outras SEM saber quem escreveu
                  ("Conselheiro A, B, C...") e critica/melhora. Anônimo para
                  não haver puxa-saquismo de marca ("o GPT disse, então...").
  4. SÍNTESE    - a administradora junta o melhor de cada um, aponta consensos
                  e divergências e fala com você.

Plugins funcionam em qualquer etapa: se uma IA escreve [[PLUGIN x: y]], o
orquestrador executa e devolve o resultado (até N vezes por resposta).
"""
from __future__ import annotations

import asyncio
import json
import os
import string
from pathlib import Path
from typing import Awaitable, Callable

from . import plugins
from .provedores import Membro, Mensagens, criar_membro, membro_disponivel

Evento = Callable[[dict], Awaitable[None]]


async def _nada(_: dict) -> None:
    return None


def carregar_env(caminho: Path) -> None:
    """Lê um .env simples (CHAVE=valor) sem precisar de biblioteca extra."""
    if not caminho.exists():
        return
    for linha in caminho.read_text("utf-8").splitlines():
        linha = linha.strip()
        if linha and not linha.startswith("#") and "=" in linha:
            k, v = linha.split("=", 1)
            if v.strip():
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class Conselho:
    def __init__(self, config: dict):
        self.config = config
        todos = [criar_membro(c) for c in config["membros"]]
        self.todos = {m.nome: m for m in todos}
        self.ativos = {n: m for n, m in self.todos.items() if membro_disponivel(m)}
        self.rodadas = int(config.get("rodadas_de_debate", 1))
        self.max_plugin = int(config.get("max_chamadas_plugin", 3))
        self.historico: Mensagens = []  # conversa VOCÊ <-> administradora
        self.admin_nome = config.get("administradora", "")
        if self.admin_nome not in self.ativos and self.ativos:
            self.admin_nome = next(iter(self.ativos))

    @classmethod
    def de_arquivo(cls, caminho: str | Path) -> "Conselho":
        caminho = Path(caminho)
        carregar_env(caminho.parent / ".env")
        return cls(json.loads(caminho.read_text("utf-8")))

    # ------------------------------------------------------------ utilidades
    @property
    def admin(self) -> Membro:
        if not self.ativos:
            raise RuntimeError("Nenhuma IA ativa. Preencha pelo menos uma chave no .env (veja .env.example).")
        return self.ativos[self.admin_nome]

    def trocar_admin(self, nome: str) -> None:
        if nome not in self.ativos:
            raise ValueError(f"'{nome}' não está ativa. Ativas: {', '.join(self.ativos)}")
        self.admin_nome = nome

    def conselheiros(self, escolhidos: list[str] | None = None) -> list[Membro]:
        nomes = escolhidos or list(self.ativos)
        return [self.ativos[n] for n in nomes if n in self.ativos and n != self.admin_nome] or [self.admin]

    async def _falar(self, membro: Membro, sistema: str, mensagens: Mensagens, etapa: str, ev: Evento) -> str:
        """Chama a IA e resolve os plugins que ela pedir (loop de ferramentas)."""
        conversa = list(mensagens)
        for _ in range(self.max_plugin + 1):
            texto = await membro.responder(sistema, conversa)
            chamadas = plugins.extrair_chamadas(texto)
            if not chamadas:
                return texto
            resultados = []
            for nome, arg in chamadas:
                saida = plugins.executar(nome, arg)
                await ev({"tipo": "plugin", "etapa": etapa, "membro": membro.nome,
                          "plugin": nome, "argumento": arg, "resultado": saida})
                resultados.append(f"RESULTADO PLUGIN {nome}({arg}):\n{saida}")
            conversa += [{"role": "assistant", "content": texto},
                         {"role": "user", "content": "\n\n".join(resultados) + "\n\nContinue sua resposta."}]
        return texto + "\n(limite de chamadas de plugin atingido)"

    async def _rodada(self, membros: list[Membro], montar: Callable[[Membro], tuple[str, Mensagens]],
                      etapa: str, ev: Evento) -> dict[str, str]:
        async def um(m: Membro):
            sistema, msgs = montar(m)
            await ev({"tipo": "pensando", "etapa": etapa, "membro": m.nome})
            try:
                txt = await self._falar(m, sistema, msgs, etapa, ev)
                await ev({"tipo": "resposta", "etapa": etapa, "membro": m.nome, "texto": txt})
                return m.nome, txt
            except Exception as e:  # uma IA fora do ar não derruba a reunião
                await ev({"tipo": "erro", "etapa": etapa, "membro": m.nome, "texto": f"{type(e).__name__}: {e}"})
                return m.nome, None

        pares = await asyncio.gather(*(um(m) for m in membros))
        return {n: t for n, t in pares if t}

    # --------------------------------------------------------------- prompts
    def _sistema_conselheiro(self, m: Membro) -> str:
        return (
            f"Você é o conselheiro '{m.nome}' num conselho de várias IAs diferentes.\n"
            f"Seu papel/perspectiva: {m.persona}\n"
            "Responda em português do Brasil, direto ao ponto, com raciocínio claro. "
            "Traga ideias que as outras IAs provavelmente NÃO trariam.\n\n" + plugins.manual()
        )

    def _sistema_admin(self) -> str:
        nomes = ", ".join(m.nome for m in self.conselheiros())
        return (
            f"Você é '{self.admin_nome}', a ADMINISTRADORA de um conselho de IAs ({nomes}). "
            "Você é a única que conversa com o usuário. Seu trabalho: entender o que ele quer, "
            "conduzir o conselho e entregar a melhor resposta possível, reunindo as melhores ideias, "
            "sem inventar consenso que não existiu. Fale em português do Brasil, tom descontraído e didático.\n\n"
            + plugins.manual()
        )

    @staticmethod
    def _anonimizar(respostas: dict[str, str], excluir: str | None = None) -> str:
        letras = iter(string.ascii_uppercase)
        return "\n\n".join(f"### Conselheiro {next(letras)}\n{t}"
                           for n, t in respostas.items() if n != excluir)

    # ---------------------------------------------------------------- fluxo
    async def perguntar(self, pergunta: str, ev: Evento = _nada, modo: str = "conselho",
                        escolhidos: list[str] | None = None) -> str:
        admin = self.admin
        self.historico.append({"role": "user", "content": pergunta})

        if modo == "direto":  # só a administradora, sem reunião
            await ev({"tipo": "etapa", "etapa": "direto", "texto": f"{admin.nome} respondendo direto"})
            final = await self._falar(admin, self._sistema_admin(), self.historico, "direto", ev)
            self.historico.append({"role": "assistant", "content": final})
            await ev({"tipo": "final", "membro": admin.nome, "texto": final})
            return final

        membros = self.conselheiros(escolhidos)

        # 1) briefing
        await ev({"tipo": "etapa", "etapa": "briefing", "texto": f"{admin.nome} preparando a pauta"})
        pedido_briefing = self.historico[:-1] + [{"role": "user", "content": (
            f"Mensagem nova do usuário:\n\"\"\"{pergunta}\"\"\"\n\n"
            "Escreva a PAUTA para o conselho: o que exatamente deve ser respondido, contexto relevante "
            "da conversa, restrições e o que seria uma ótima resposta. Seja breve (até 12 linhas). "
            "Não responda a pergunta ainda."
        )}]
        briefing = await self._falar(admin, self._sistema_admin(), pedido_briefing, "briefing", ev)
        await ev({"tipo": "resposta", "etapa": "briefing", "membro": admin.nome, "texto": briefing})

        # 2) rodada independente
        await ev({"tipo": "etapa", "etapa": "rodada1", "texto": "Cada conselheiro pensa sozinho"})
        respostas = await self._rodada(
            membros, lambda m: (self._sistema_conselheiro(m),
                                [{"role": "user", "content": f"PAUTA:\n{briefing}\n\nDê sua melhor resposta."}]),
            "rodada1", ev)
        if not respostas:
            raise RuntimeError("Nenhum conselheiro conseguiu responder (veja os erros).")

        # 3) debate anônimo
        for r in range(1, self.rodadas + 1):
            if len(respostas) < 2:
                break
            etapa = f"debate{r}"
            await ev({"tipo": "etapa", "etapa": etapa, "texto": f"Debate {r}: criticando e melhorando"})
            anteriores = dict(respostas)
            novas = await self._rodada(
                [m for m in membros if m.nome in anteriores],
                lambda m: (self._sistema_conselheiro(m), [{"role": "user", "content": (
                    f"PAUTA:\n{briefing}\n\nSUA resposta anterior:\n{anteriores[m.nome]}\n\n"
                    f"Respostas dos OUTROS conselheiros (anônimas):\n{self._anonimizar(anteriores, m.nome)}\n\n"
                    "1) Aponte erros ou pontos fracos nas outras. 2) Diga o que elas têm de melhor que você não tinha. "
                    "3) Escreva sua resposta FINAL melhorada.")}]),
                etapa, ev)
            respostas.update(novas)

        # 4) síntese
        await ev({"tipo": "etapa", "etapa": "sintese", "texto": f"{admin.nome} reunindo as melhores ideias"})
        pedido_final = self.historico[:-1] + [{"role": "user", "content": (
            f"Mensagem do usuário:\n\"\"\"{pergunta}\"\"\"\n\n"
            f"Pauta que você definiu:\n{briefing}\n\n"
            f"Respostas finais do conselho (anônimas):\n{self._anonimizar(respostas)}\n\n"
            "Agora responda AO USUÁRIO. Junte as melhores ideias numa resposta única e melhor que qualquer "
            "uma isolada. No fim, inclua uma seção curta 'Bastidores do conselho' com: consensos, "
            "divergências relevantes e qual ideia diferente valeu a pena."
        )}]
        final = await self._falar(admin, self._sistema_admin(), pedido_final, "sintese", ev)
        self.historico.append({"role": "assistant", "content": final})
        await ev({"tipo": "final", "membro": admin.nome, "texto": final})
        return final

    def status(self) -> dict:
        return {
            "administradora": self.admin_nome if self.ativos else None,
            "ativos": [{"nome": m.nome, "modelo": m.modelo, "persona": m.persona} for m in self.ativos.values()],
            "inativos": [{"nome": m.nome, "falta": m.chave_env} for n, m in self.todos.items() if n not in self.ativos],
            "plugins": plugins.listar(),
            "rodadas_de_debate": self.rodadas,
        }
