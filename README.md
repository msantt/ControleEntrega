<div align="center">

# ControleEntrega

**Expedição com rastreio por palete, do pedido à entrega, em tempo real.**

`Pedido → Nota fiscal → Palete (QR) → Bipagem → Despacho ao vivo`

[![CI](https://github.com/msantt/ControleEntrega/actions/workflows/ci.yml/badge.svg)](https://github.com/msantt/ControleEntrega/actions/workflows/ci.yml)
[![Instalador Windows](https://github.com/msantt/ControleEntrega/actions/workflows/instalador-windows.yml/badge.svg)](https://github.com/msantt/ControleEntrega/actions/workflows/instalador-windows.yml)
![versão](https://img.shields.io/badge/vers%C3%A3o-6.3.0-ff7a1a)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)

<img src="docs/img/telas/despacho-ao-vivo.png" alt="Tela de Despacho: cada palete é um card que troca de coluna sozinho quando alguém bipa" width="900">

*Despacho ao vivo: quando um coletor bipa, o card do palete pisca e troca de coluna em todas as telas abertas.*

Por [@msantt](https://github.com/msantt) · [Instalação](INSTALACAO.md) · [Novidades](CHANGELOG.md)

</div>

---

## Sumário

1. [O que é](#o-que-é)
2. [Telas](#telas)
3. [Como funciona](#como-funciona)
4. [Arquitetura](#arquitetura)
5. [Modelo de dados](#modelo-de-dados): conceitual e lógico
6. [Instalar no Windows](#instalar-no-windows)
7. [Desenvolver](#desenvolver)
8. [Configuração (`.env`)](#configuração-env)
9. [Acesso, login e segurança](#acesso-login-e-segurança)
10. [Relatórios](#relatórios)
11. [Qualidade: testes, CI e estresse](#qualidade-testes-ci-e-estresse)
12. [Limites conhecidos](#limites-conhecidos)

---

## O que é

Numa expedição, o pedido sai do PCP, é faturado em uma ou mais notas, vira vários paletes, e cada palete passa por separação, carregamento, transporte e entrega. Quando isso vive em planilha, ninguém sabe ao certo **onde está cada palete** nem **quem mexeu nele**.

O ControleEntrega dá um **código único a cada palete** (vai no QR) e registra cada leitura do coletor. O status do pedido é **calculado** a partir dos paletes, ninguém digita na mão, e todas as telas de Despacho se atualizam sozinhas.

| | |
|---|---|
| 📦 **Rastreio por palete** | `45123-9981-003` = pedido 45123, NF 9981, palete 3. Histórico completo de cada bipada: quem, quando, em qual coletor, com qual motivo. |
| ⚡ **Tempo real** | Despacho em quadro e em mapa, atualizado por WebSocket. Funciona com vários processos no servidor. |
| 🧾 **Faturamento parcial** | Várias NFs por pedido, nunca acima do saldo. Cancelar a NF devolve o saldo, e nada some do histórico. |
| 👥 **Cada um na sua etapa** | Setor → cargo (nível 1–4) → permissões, com exceções por pessoa. O servidor confere a cada ação. |
| 💻 **Sessão por PC** | Cada login é uma sessão com o nome do PC. Dá para encerrar um PC na hora; preferências seguem a pessoa. |
| 📊 **Relatórios** | Faturamento, entregas por entregador, paletes parados e produtividade, todos com CSV que abre no Excel. |
| 🪟 **Instalação em 1 clique** | O instalador põe Python e PostgreSQL, cria o banco com senha aleatória e confere se o sistema subiu. Testado num Windows real no CI. |

---

## Telas

<table>
<tr>
<td width="50%"><img src="docs/img/telas/dashboard.png" alt="Dashboard"><br><b>Dashboard</b>: pedidos e paletes por status, entregas do período.</td>
<td width="50%"><img src="docs/img/telas/despacho.png" alt="Despacho em quadro"><br><b>Despacho</b>: um card por palete, uma coluna por etapa.</td>
</tr>
<tr>
<td><img src="docs/img/telas/pedido-detalhe.png" alt="Detalhe do pedido"><br><b>Pedido</b>: NFs, paletes e o histórico de cada bipada.</td>
<td><img src="docs/img/telas/bipagem.png" alt="Bipagem ao vivo"><br><b>Bipagem</b>: o que os coletores estão lendo agora.</td>
</tr>
<tr>
<td><img src="docs/img/telas/relatorio-faturamento.png" alt="Relatório de faturamento"><br><b>Relatório de faturamento</b> por NF, cliente ou dia, com CSV.</td>
<td><img src="docs/img/telas/relatorio-produtividade.png" alt="Relatório de produtividade"><br><b>Produtividade</b>: bipagens por pessoa e etapa.</td>
</tr>
<tr>
<td><img src="docs/img/telas/admin-usuarios.png" alt="Administração de usuários"><br><b>Usuários</b>: convite por link, cargo, exceções de permissão.</td>
<td><img src="docs/img/telas/admin-auditoria.png" alt="Auditoria"><br><b>Auditoria</b>: toda mudança de acesso fica registrada.</td>
</tr>
<tr>
<td><img src="docs/img/telas/perfil-preferencias.png" alt="Preferências"><br><b>Meu perfil</b>: tema, densidade e página inicial, salvos no servidor.</td>
<td><img src="docs/img/telas/despacho-escuro.png" alt="Despacho no tema escuro"><br><b>Tema escuro</b>, escolhido por pessoa.</td>
</tr>
</table>

<p align="center"><img src="docs/img/telas/celular.png" alt="Dashboard no celular" width="260"><br><i>Também funciona no celular e pode ser instalado como app (PWA).</i></p>

---

## Como funciona

<img src="docs/img/fluxo-palete.png" alt="Fluxo do palete: do pedido à entrega, com a máquina de estados e as permissões de cada passo">

1. **Pedido** `45123`: cliente + itens (materiais e quantidades). Quem cria: PCP.
2. **Nota fiscal** `9981`: quanto do pedido foi faturado. Pode ser parcial; o sistema barra passar do saldo. NF cancelada (com motivo) devolve o saldo ao pedido.
3. **Gerar paletes**: "1.200 por palete" → `45123-9981-001 … 005` (4 × 1.200 + 1 × 200). O código vai no QR/código de barras.
4. **Bipagem**: o coletor lê o código e o palete anda **só pelas setas** da máquina de estados. Cada seta exige uma permissão (`paletes:separar`, `paletes:entregar`...).
5. **Despacho** (quadro e mapa): todas as telas abertas recebem a bipada na hora. Cada leitura vira uma linha em `palete_eventos`.

**Nada some.** Cancelar palete, recusar e devolver exigem motivo. Pedido só cancela sem NF nem palete ativo; NF só cancela sem palete ativo, e vira `CANCELADA` em vez de ser apagada.

<details>
<summary><b>Mapa de despacho (geográfico)</b></summary>

Em **Operação → Despacho → aba Mapa**: um círculo por cliente, colorido pelo **pior caso** entre os paletes dele (🔴 recusa/devolução › 🔵 a caminho › 🟠 ainda na fábrica › 🟢 entregue; entregues somem após 7 dias). Atualiza ao vivo.

- Cada cliente precisa de **latitude/longitude**: em *Cadastros → Clientes*, edite o cliente e **clique no mapa** para marcar. Cliente sem coordenada aparece em "Sem localização".
- Fábrica e rotas pontilhadas dos paletes em trânsito: defina `FABRICA_NOME`, `FABRICA_LAT`, `FABRICA_LNG` no `.env` (Google Maps: clique direito no local → copiar coordenadas).
- Tiles do OpenStreetMap (grátis, com atribuição). Para uso pesado troque o provedor em `frontend/src/shared/map/leaflet.js` (`TILE_URL`).
</details>

<details>
<summary><b>Bipagem: só por dispositivo cadastrado</b></summary>

- O navegador **não** registra leituras. Quem bipa é o **app Android / coletor** cadastrado em *Administração → Dispositivos de bipagem*.
- Cada aparelho tem um token (`dsp_…`, mostrado uma vez, guardado só como hash). Cada leitura leva o token do aparelho **e** o login do operador, então o histórico mostra *quem* e *em qual aparelho*.
- Perdeu o aparelho? **Bloquear** ou **Novo token** vale na hora. Contrato da API para o app: [`docs/app-android.md`](docs/app-android.md).
- Limite honesto: quem extrair o token e tiver login de operador consegue bipar de fora. Por isso: HTTPS, bloqueio rápido e nível 3+ para gerenciar aparelhos.
</details>

---

## Arquitetura

<img src="docs/img/arquitetura.png" alt="Arquitetura: PCs da empresa falam com o servidor (vários processos FastAPI), que usa o PostgreSQL para dados, tempo real e limites de login">

- **Um servidor por empresa.** Os outros PCs só abrem o navegador (ou o app instalado). O backend também entrega a tela compilada: mesma porta, sem CORS.
- **Vários processos** (`WORKERS`): cada um é uma cópia completa do backend. Para o tempo real funcionar entre eles, o evento passa pelo **`LISTEN/NOTIFY` do PostgreSQL**, como num rádio: quem bipa fala no canal e todos os processos ouvem e repassam às suas telas.
- **Corridas resolvidas no banco**: travas por linha (`SELECT … FOR UPDATE`), sempre na mesma ordem (pedido primeiro, depois palete). Dois coletores no mesmo palete: um ganha, o outro recebe 409.

**Camadas** (dependência numa via só): `router` (só HTTP) → `service` (regras) → `repository` (só SQL) → `models`.

```
backend/app/
├── core/          config, banco, segurança, hub de eventos (LISTEN/NOTIFY), limites de login
├── modules/
│   ├── auth/  acesso/  dispositivos/              ← quem é e o que pode
│   ├── clientes/  entregadores/  materiais/       ← cadastros
│   ├── pedidos/  faturamentos/                    ← pedido e NF
│   ├── paletes/       máquina de estados (domain.py), geração de códigos, bipagem
│   ├── despacho/      leitura: quadro, mapa, resumo, WebSocket
│   └── relatorios/
└── scripts/       configurar (.env), preparar_banco, seed

frontend/src/
├── shared/        cliente da API, componentes, WebSocket (useLive)
└── features/<x>/  api.js (dados) · use*.js (lógica da tela) · *Page.jsx (visual)
```

---

## Modelo de dados

### Conceitual: o negócio

O que existe no mundo real e como se relaciona, sem pensar em tabela. É o desenho para conversar com quem usa o sistema.

<img src="docs/img/modelo-conceitual.png" alt="Modelo conceitual: Cliente faz Pedido, Pedido é faturado em Nota Fiscal, NF gera Palete, Palete registra Eventos; Setor agrupa Cargo, Cargo concede Permissão, Usuário abre Sessão">

### Lógico: as tabelas

Como isso vira PostgreSQL: 18 tabelas, chaves primárias (PK) e estrangeiras (→). As linhas mostram o caminho principal; as outras ligações aparecem como `→ tabela` na coluna.

<img src="docs/img/modelo-logico.png" alt="Modelo lógico: 18 tabelas do PostgreSQL agrupadas em Operação, Acesso e Segurança">

> O modelo lógico é **gerado dos models do SQLAlchemy**, não desenhado à mão, então não envelhece calado. As migrations ficam em `backend/alembic/versions/`, e o CI confere que models e migrations batem (`alembic check`).

<details>
<summary><b>Atualizar os diagramas</b></summary>

Os diagramas são páginas HTML em [`docs/diagramas/`](docs/diagramas) (abra no navegador para ver e editar). Para gerar os PNGs de novo:

```bash
cd backend && .venv/bin/python ../docs/diagramas/gerar_modelo_logico.py   # relê as tabelas
cd .. && node docs/diagramas/render.cjs                                     # todos os PNGs em docs/img/
```
O `render.cjs` usa o Playwright (`npm i -D playwright && npx playwright install chromium`).
</details>

---

## Instalar no Windows

> Passo a passo completo e problemas comuns: **[`INSTALACAO.md`](INSTALACAO.md)**.

1. Baixe o ZIP da [Release](https://github.com/msantt/ControleEntrega/releases) mais nova e extraia (ex.: `C:\ControleEntrega`).
   Sem Release publicada ainda? Use **Code → Download ZIP** nesta página: funciona igual, só demora um pouco mais porque o instalador baixa o Node.js e compila a tela.
2. Duplo clique em `instalador\Instalar-Servidor.bat` e clique **Sim** no aviso de administrador.
3. Responda até 3 perguntas (outros PCs vão usar? dados de demonstração? ligar com o Windows?).

O instalador faz o resto: instala **Python** e **PostgreSQL** se faltarem (pelo `winget`), **cria o banco com senha aleatória**, gera o `.env`, cria as tabelas e os atalhos, libera o firewall e **liga o servidor uma vez para conferir** antes de dizer "Pronto". Rodar de novo = atualizar.

Nos outros PCs: `instalador\Instalar-Cliente.bat` cria um atalho que abre o sistema em janela própria.

---

## Desenvolver

**Banco**
```bash
docker compose up -d        # ou um PostgreSQL local (ajuste o DATABASE_URL)
```

**Backend**
```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python -m app.scripts.configurar      # gera o .env (SECRET_KEY aleatória, banco, admin)
alembic upgrade head
python -m app.scripts.seed --demo     # admin + dados de exemplo (pedido 45123 / NF 9981)
uvicorn app.main:app --reload         # API + documentação em http://localhost:8000/docs
pytest                                # usa o banco controle_test (crie: CREATE DATABASE controle_test)
ruff check .
```

**Frontend**
```bash
cd frontend
cp .env.example .env
npm install && npm run dev            # http://localhost:5173 (recarrega sozinho, fala com a API na 8000)
npm run build                         # gera frontend/dist, que o backend serve em http://localhost:8000
```

---

## Configuração (`.env`)

O instalador gera o `backend/.env`; o modelo comentado é o [`backend/.env.example`](backend/.env.example).

| Variável | Para quê | Padrão |
|---|---|---|
| `DATABASE_URL` | conexão com o PostgreSQL | gerada pelo instalador |
| `SECRET_KEY` | assina os logins (chave fraca é recusada) | aleatória |
| `HOST` / `PORT` | onde o servidor escuta (`0.0.0.0` = rede) | `127.0.0.1` / `8000` |
| `WORKERS` | processos do servidor (1 por núcleo, até ~4) | 1; o instalador sugere no modo rede |
| `DB_MAX_CONEXOES` | conexões no total, divididas entre os processos | 80 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | duração do login | 480 |
| `EMAIL_MODE` | `console` (link aparece na tela) ou `smtp` (`SMTP_*`) | `console` |
| `FABRICA_NOME` / `_LAT` / `_LNG` | ponto da fábrica no mapa | vazio |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | primeiro administrador (seed) | perguntado na instalação |

---

## Acesso, login e segurança

**Modelo:** `Setor → Cargo (nível 1–4) → permissões padrão` + **exceções por pessoa** (Herdar / Liberar / Negar; negar sempre vence). Admin tem tudo. São 26 permissões em 6 grupos (`modules/acesso/catalogo.py`); o banco guarda só *quem tem qual*. Ações perigosas exigem também **nível mínimo** (excluir pedido/NF e cancelar palete = 3; gerenciar usuários = 3; gerenciar cargos = 4).

| Painel | Para quem | Conteúdo |
|---|---|---|
| **Operação** | todo usuário | Dashboard, Despacho, Bipagem, Pedidos/NF/paletes, Relatórios |
| **Cadastros** | quem tem `clientes/entregadores/materiais:ver` | Clientes, Entregadores, Materiais |
| **Administração** | admin ou `usuarios/cargos/dispositivos:gerenciar` | Usuários, Cargos, Setores, Dispositivos, Auditoria |

O menu aparece sozinho conforme as permissões, mas **quem barra é o servidor**: esconder o menu é só conforto.

<details>
<summary><b>Entrada de usuários e email</b></summary>

1. Admin abre **Administração → Usuários → Convidar** (nome, email, cargo).
2. O sistema gera um link de uso único (48 h). Ninguém recebe senha por email.
3. A pessoa abre o link, cria a senha → email **verificado** → entra.
4. "Esqueci minha senha" funciona igual (link de 60 min).

`EMAIL_MODE=console` não envia nada: o link aparece na tela para copiar. `smtp` envia de verdade (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_STARTTLS`). Para testar sem enviar nada real: [Mailpit](https://mailpit.axllent.org).

Trocar o email de alguém (é o login): links pendentes no email antigo morrem na hora; conta não ativada recebe o convite no novo email; conta ativa passa a entrar pelo novo email (mesma senha). Tudo vai para a Auditoria.
</details>

<details>
<summary><b>Sessões por PC e preferências (o "save" de cada usuário)</b></summary>

- **Sessão por PC**: cada login grava uma linha em `sessoes` (PC/navegador, IP, último uso). O token carrega o `jti` da sessão e o servidor confere a cada requisição, por isso *Sair*, *Encerrar sessão* e *Sair de todos os outros* valem **na hora**. Trocar a senha encerra as outras sessões; desativar o usuário encerra todas.
- **Nome do PC**: em *Meu perfil → Este computador* dá para chamar o PC de "Balcão 2".
- **Preferências** (tema, densidade, página inicial, itens por página, período do dashboard, bipe): coluna `users.preferencias` (JSONB), validada pelo Pydantic. Campo desconhecido é recusado; ausente cai no padrão, então preferência nova não quebra usuário antigo. `GET/PATCH /auth/me/preferencias`.
- **Minha atividade**: `GET /auth/me/atividade?dias=30`.
</details>

<details>
<summary><b>Regras de segurança implementadas</b></summary>

- Permissões lidas do banco a cada requisição: tirar uma permissão ou desativar alguém vale **na hora**.
- Quem não é admin não concede o que não pode exercer, não mexe em admins, não edita a si mesmo e não atribui cargo acima do seu nível. Nunca fica sem admin ativo.
- Bloqueio após 5 erros de senha/15 min por email e 20/15 min por IP; reset: 3/15 min por email e 10/15 min por IP. Contado **no banco** (`tentativas_limite`, só o hash do email/IP), então vale para todos os processos. A mensagem não revela qual limite estourou nem se o email existe.
- Senhas com bcrypt; tokens de convite, reset e dispositivo guardados só como hash.
- Cabeçalhos de segurança, `X-Request-ID` em toda resposta (aparece nas mensagens de erro para achar no log), `/health` confere o banco, banco fora do ar responde **503** com aviso em vez de travar.
- Instalação: a senha do superusuário do PostgreSQL nunca vai para o `.env`; o sistema roda com um usuário que só manda no próprio banco.
</details>

---

## Relatórios

Menu **Relatórios** ou `/relatorios/*` na API. Todos aceitam `de`/`ate` (padrão: últimos 30 dias, máx. 366) e `formato=csv` (abre no Excel com acento certo, totais no rodapé).

| Relatório | Endpoint | Permissão |
|---|---|---|
| Faturamento por NF / cliente / dia | `/relatorios/faturamento` | `pedidos:ver` |
| Entregas por entregador (entregue, recusado, taxa, tempo médio) | `/relatorios/entregas` | `despacho:ver` |
| Paletes parados há mais de N horas | `/relatorios/paletes-parados?horas=24` | `paletes:ver` |
| Produtividade (bipagens por pessoa/etapa) | `/relatorios/produtividade` | `relatorios:equipe` (nível 3) |

```bash
curl "http://localhost:8000/relatorios/faturamento?de=2026-12-01&ate=2026-12-31&agrupar=cliente" -H "Authorization: Bearer $TOKEN"
curl "http://localhost:8000/relatorios/faturamento?de=2026-12-01&ate=2026-12-31&formato=csv" -H "Authorization: Bearer $TOKEN"
```
NF cancelada aparece como `CANCELADA` com valor zerado (estorno não é faturamento), sem sumir do relatório.

---

## Qualidade: testes, CI e estresse

| Verificação | Onde | O que garante |
|---|---|---|
| **Mais de 120 testes** (pytest, PostgreSQL real) | `backend/tests/` | regras, permissões, corridas, vários processos, instalação do banco |
| **CI** a cada push | `.github/workflows/ci.yml` | testes + lint (ruff) + models × migrations (`alembic check`) + build do front |
| **Instalador num Windows real** | `.github/workflows/instalador-windows.yml` | instala do zero, atualiza, abre com vários processos, faz login e encerra |
| **Estresse** contra o servidor de verdade | `backend/estresse/estresse.py` | corridas, carga, telas ao vivo e volume |

O teste de estresse achou 4 bugs de corrida e um travamento de ~30 s no pico (todos corrigidos na 6.1.1 e transformados em testes). Resultados numa máquina de 4 núcleos:

| Cenário | O que faz | Resultado |
|---|---|---|
| `corrida` | 6 disputas no mesmo instante (mesmo palete, saldo da NF, cancelar × faturar...) | 6/6 ✔ com 1 e com 4 processos |
| `carga` | 40 usuários navegando e bipando por 30 s | 0 erros; 72 req/s (1 processo) → **146 req/s** (4) |
| `ao-vivo` | 40 telas de Despacho + 5 bipagens/s | bipagem p95 1,6 s → **0,48 s**; **0 eventos perdidos** de 5.680 |
| `volume` | 20 mil paletes | tela mais lenta: 56 ms |

<table>
<tr>
<td width="50%"><img src="docs/img/telas/estresse-corridas.png" alt="Corridas antes e depois da correção"></td>
<td width="50%"><img src="docs/img/telas/estresse-pico.png" alt="Pico ao vivo antes e depois da correção"></td>
</tr>
</table>

```bash
cd backend   # servidor apontando para um banco de TESTE (o script cria dados)
python -m estresse.estresse --email admin@... --senha ... --cenarios corrida,carga,ao-vivo,volume
python -m estresse.estresse --email admin@... --senha ... --cenarios ao-vivo --telas 40 --bipadas 5
```

---

## Limites conhecidos

- **Bloqueio por email**: alguém pode travar UMA conta por 15 min errando a senha 5 vezes de propósito. O limite por IP impede varrer muitas contas, não isso.
- **Tempo real**: se a conexão de escuta do PostgreSQL cair, as telas recebem um `resync` e recarregam tudo (nada fica velho), mas o evento exato daquele intervalo não é reenviado.
- **Conexões**: cada processo abre até `DB_MAX_CONEXOES / WORKERS`. O PostgreSQL aceita 100 por padrão: não suba `WORKERS` além do número de núcleos sem olhar isso.
- **Sem HTTPS embutido**: na rede interna funciona em HTTP; para expor fora da empresa, ponha um proxy (Caddy/Nginx/IIS) com certificado na frente.
- **App Android não incluído**: só o contrato da API ([`docs/app-android.md`](docs/app-android.md)).
- **Uma empresa por instalação** (de propósito): cada empresa tem o próprio servidor e banco.

---

<div align="center">

Histórico de versões: [`CHANGELOG.md`](CHANGELOG.md) · Instalação: [`INSTALACAO.md`](INSTALACAO.md)

</div>
