# 🏛️ Conselho de IAs

Várias IAs (Claude, GPT, Gemini, Llama, DeepSeek, Mistral, Ollama local...) numa mesma
"sala de reunião". **Você escolhe uma delas para ser a administradora**: só ela conversa com você,
ela convoca as outras, faz elas debaterem e te entrega as melhores ideias reunidas.

![demo](screenshot-demo.png)

## Rodando em 3 passos

```bash
pip install -r requirements.txt
```

```bash
cp .env.example .env   # preencha SÓ as chaves que você tem
```

```bash
python main.py         # abre http://localhost:8765
```

Sem chave nenhuma? `python main.py --demo` roda com IAs falsas (offline, custo zero) pra você ver o fluxo.
Prefere terminal? `python main.py --cli` (comandos `/admin gemini`, `/direto <msg>`, `/status`).

## Como funciona (a reunião)

```
 você ──► ADMINISTRADORA ──1. pauta──► conselheiros (em paralelo, sem ver os outros)
                                         │ 2. rodada independente
                                         ▼
                                 3. debate ANÔNIMO ("Conselheiro A, B, C...")
                                         │   cada um critica e melhora
                                         ▼
 você ◄── 4. síntese + "Bastidores" ◄── ADMINISTRADORA
```

Por que assim:
- **Rodada independente**: se todo mundo visse a primeira opinião, as outras iam concordar (efeito manada).
  Igual júri: cada jurado escreve o voto antes de discutir.
- **Debate anônimo**: sem nome, nenhuma IA "puxa o saco" de outra por marca. Vale o argumento.
- **Uma administradora só**: você não lê 7 textões; lê 1, com consensos e divergências no final.

## Peças do código

| Arquivo | Papel | Analogia |
|---|---|---|
| `conselho/provedores.py` | Traduz o pedido para a API de cada empresa | Adaptador de tomada |
| `conselho/conselho.py` | Conduz briefing → rodada → debate → síntese | Presidente da mesa |
| `conselho/plugins.py` | Ferramentas que qualquer IA pode usar | Caixa de ferramentas da sala |
| `conselho/servidor.py` + `web/` | Interface web ao vivo (WebSocket) | A sala com janela de vidro |
| `config.json` | Quem participa, modelo, persona, rodadas | Lista de convidados |

**Quem entra na reunião:** toda IA do `config.json` cuja chave existe no `.env`. Sem chave = fica de fora
(aparece apagada na interface). Na interface dá pra tirar/colocar conselheiros por pergunta clicando nos nomes.

**Duas famílias de API cobrem tudo:** Claude usa o SDK `anthropic`; o resto usa o SDK `openai`, porque Gemini,
Groq, DeepSeek, OpenRouter e Ollama copiaram o formato da OpenAI. Para adicionar uma IA nova compatível,
basta um bloco novo no `config.json` com `base_url` — zero código.

> Os nomes de modelo no `config.json` (ex.: `gpt-5`, `gemini-2.5-pro`) mudam com o tempo. Se uma IA der erro
> de "model not found", troque pelo nome atual na documentação do provedor.

## Plugins

Cada empresa tem um formato próprio de *tool calling*. Pra um plugin funcionar em TODAS, o conselho usa um
protocolo de texto que qualquer modelo entende:

```
[[PLUGIN calculadora: (1200*4)+200]]
```

O orquestrador acha isso, executa em Python e devolve `RESULTADO PLUGIN ...` pra IA continuar.
Vêm prontos: `calculadora` (segura, sem `eval`), `data_hora`, `buscar_web`, `memoria_salvar`, `memoria_ler`.

Criar o seu:

```python
@plugin("clima", "temperatura de uma cidade. Ex: [[PLUGIN clima: Salvador]]")
def clima(cidade: str) -> str:
    ...
```

## Testes

```bash
python -m pytest -q
```

## Próximos passos possíveis
- Plugins via **MCP** (aí qualquer servidor MCP vira plugin automaticamente).
- Votação com pesos (ex.: o "engenheiro" vale mais em pergunta de código).
- Custo por reunião (somar tokens de cada provedor).
