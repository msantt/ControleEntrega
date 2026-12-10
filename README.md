# ControleEntrega v6

Expedição com rastreio por **palete**: `Pedido → Faturamento (NF) → Palete (QR) → Despacho em tempo real`.

> Por [@msantt](https://github.com/msantt)

## O que mudou da v2

| Antes | Agora |
|---|---|
| MongoDB (migração pela metade) | **PostgreSQL** + SQLAlchemy 2 + **Alembic** (migrations versionadas) |
| `crud.py` único com tudo | Módulos por domínio, cada um com `models / schemas / repository / service / router` |
| JS vanilla (1500 linhas, funções duplicadas) | **React** (Vite) organizado em Model / Presenter / View |
| Usuário fixo `admin` no código, senha do banco hardcoded | Login por **email + senha** (bcrypt), convite por link, **cargos por setor e nível**, permissões por pessoa, segredos só no `.env` |
| GETs públicos (qualquer um lia CPFs) | Tudo exige login |
| Status do pedido digitado à mão | Status **derivado** dos paletes |

## Fluxo

1. **Pedido** `45123` (cliente + itens).
2. **Faturamento (NF)** `9981` com a quantidade faturada (pode ser parcial; o sistema barra passar do saldo). NF cancelada (com motivo) devolve o saldo ao pedido, e a quantidade pode ser faturada de novo.
3. **Gerar paletes**: informa "1200 un. por palete" → `45123-9981-001 … 005` (4×1200 + 1×200).
   O código `{pedido}-{NF}-{seq}` é o que vai no QR/código de barras. O resumo da NF mostra
   faturado, paletizado, entregue e o **palete atual (ex.: 3/5 • 1.200 un.)**.
4. **Bipagem** (leitor USB ou câmera) move o palete pela máquina de estados:

```
AGUARDANDO → SEPARADO → CARREGADO(entregador) → EM_TRANSITO → ENTREGUE
                                                     └→ RECUSADO(motivo) → DEVOLVIDO → AGUARDANDO
```

**Cancelamentos (o que não some no histórico):** cancelar palete e devolver palete exigem motivo (mín. 3 caracteres), igual à recusa — ao devolver sem repetir o motivo, vale o motivo da recusa. Pedido só cancela se não tiver NF ativa nem palete ativo; NF só cancela se não tiver palete ativo, e o cancelamento marca a NF como CANCELADA (com motivo) em vez de apagá-la. Pedido cancelado não pode ser faturado nem gerar paletes, e NF cancelada não gera paletes.

5. **Mapa de despacho** (WebSocket): o card muda de coluna sozinho. Toda bipada fica em `palete_eventos` (auditoria).

### Relatório de faturamento

`GET /relatorios/faturamento` — uma linha por NF no período, com faturado, paletizado, entregue, recusado, valor e status. NF cancelada aparece com status `CANCELADA` e valor zerado (o estorno não é faturamento), sem sumir do relatório. Permissão: a mesma de leitura de faturamentos (`pedidos:ver`).

```bash
# JSON (padrão): dezembro, só do cliente CLI0001, uma linha por cliente
curl "http://localhost:8000/relatorios/faturamento?de=2026-12-01&ate=2026-12-31&cliente_codigo=CLI0001&agrupar=cliente" -H "Authorization: Bearer $TOKEN"

# CSV (mesmos campos, para abrir na planilha; totais no rodapé, como comentário # TOTAIS:)
curl "http://localhost:8000/relatorios/faturamento?de=2026-12-01&ate=2026-12-31&formato=csv" -H "Authorization: Bearer $TOKEN"
```

Filtros: `de`/`ate` (data de emissão da NF, inclusivos), `cliente_codigo`, `status=ATIVA|CANCELADA`. `agrupar=nf` (padrão, uma linha por NF), `cliente` ou `dia`. O final da resposta traz os totais: quantidade de NFs, valor total, entregues, recusados e canceladas. Código em `backend/app/modules/relatorios/` (router → service → repository, no padrão do repo) e testes em `backend/tests/test_relatorio_faturamento.py`.

## Arquitetura (MVP = Model · View · Presenter)

```
backend/app/
├── core/        config, database, security, deps, events (hub WebSocket), repository/service base
└── modules/
    ├── auth/  acesso/  clientes/  entregadores/  materiais/
    ├── pedidos/  faturamentos/
    ├── paletes/     ← máquina de estados (domain.py), geração de códigos, bipagem
    └── despacho/    ← leitura: mapa, resumo, feed, WebSocket
```
Cada módulo: `router` (só HTTP) → `service` (regras) → `repository` (só SQL) → `models`.
Dependência em uma via: `pedidos ← faturamentos ← paletes ← despacho`.

```
frontend/src/
├── shared/      api client, UI base, WebSocket (useLive)
└── features/<x>/  api.js (Model) · use*.js (Presenter) · *Page.jsx (View)
```

## Rodando

**Banco**
```bash
docker compose up -d        # ou use um Postgres local e ajuste o DATABASE_URL
# usuário/senha diferentes: DB_USER=root DB_PASSWORD=password
```
**Backend**
```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env        # edite SECRET_KEY, ADMIN_EMAIL e ADMIN_PASSWORD
alembic upgrade head
python -m app.scripts.seed --demo     # admin + dados de exemplo (pedido 45123 / NF 9981)
uvicorn app.main:app --reload         # docs em http://localhost:8000/docs
pytest                                # usa o banco controle_test no MESMO usuário/senha do seu DATABASE_URL (crie: CREATE DATABASE controle_test)
```
**Frontend**
```bash
cd frontend
cp .env.example .env
npm install && npm run dev            # http://localhost:5173
```

### Launcher sem janelas de cmd (Windows, PC da empresa)

No PC da empresa, em vez do `iniciar.ps1` (que abre janelas de cmd e ainda usa o `uvicorn app:app` legado), use o launcher: duplo clique no atalho `ControleEntrega` da Área de Trabalho (criado uma vez com `Criar-Atalho-Desktop.ps1`). Ele sobe o backend v6 (`app.main:app`, `127.0.0.1:8000`) e o frontend (`npm run preview`, porta 5173) com `pythonw.exe`, sem nenhuma janela, e abre o navegador em `http://localhost:5173`. Logs em `logs/`; para parar, `Parar-ControleEntrega.ps1`. Detalhes e pré-requisitos em [`LAUNCHER.md`](LAUNCHER.md).

## Painéis
| Painel | Para quem | Conteúdo |
|---|---|---|
| **Operação** (padrão) | todo usuário | Dashboard, Despacho, Bipagem (acompanhamento ao vivo + consulta), Pedidos/NF/paletes |
| **Cadastros** | quem tem `clientes/entregadores/materiais:ver` | Clientes, Entregadores, Materiais |
| **Administração** | admin ou quem tem `usuarios/cargos/dispositivos:gerenciar` | Usuários, Cargos, Setores, Dispositivos de bipagem, Auditoria |

O painel aparece **sozinho** conforme as permissões do cargo (a lista fica em `frontend/src/app/paineis.js`); quem só tem permissões do dia a dia vê só a Operação. O backend barra de qualquer jeito: esconder o menu é só conforto.

## Mapa de despacho (geográfico)
Em **Operação → Despacho → aba Mapa**: um círculo por cliente, colorido pelo **pior caso** entre os paletes dele (🔴 recusa/devolução › 🔵 a caminho › 🟠 ainda na fábrica › 🟢 entregue; entregues somem após 7 dias). Atualiza **ao vivo** quando o app bipa.
- Cada cliente precisa de **latitude/longitude**: em Cadastros → Clientes, edite o cliente e **clique no mapa** para marcar (ou digite). Cliente sem coordenada aparece numa lista "Sem localização" ao lado do mapa.
- Para ver a fábrica e as rotas pontilhadas dos paletes em trânsito, defina no `.env`: `FABRICA_NOME`, `FABRICA_LAT`, `FABRICA_LNG` (no Google Maps: clique direito no local → copiar coordenadas).
- Os mapas usam tiles do OpenStreetMap (grátis, com atribuição). Para uso pesado/produção troque o provedor em `frontend/src/shared/map/leaflet.js` (`TILE_URL`).

## Bipagem: só por dispositivo
- O navegador **não** registra leituras (sem campo de código, sem câmera). Quem bipa é o **app Android / coletor** cadastrado em *Administração → Dispositivos de bipagem*.
- Cada aparelho tem um token (`dsp_…`, mostrado uma vez, guardado como hash). Cada leitura leva o token do aparelho **e** o login do operador → o histórico registra *quem* e *em qual aparelho*.
- Perdeu o aparelho? **Bloquear** ou **Novo token** vale na hora. Contrato da API para o app: [`docs/app-android.md`](docs/app-android.md).
- Limite honesto: o token fica no aparelho; quem extrair o token e tiver login de operador consegue bipar de fora. Por isso: HTTPS, bloqueio rápido e nível 3+ para gerenciar aparelhos.

## Dados do usuário
O admin edita nome, **email (é o login)**, cargo, situação e permissões na Administração. Trocar o email: links pendentes enviados ao email antigo morrem na hora; se a conta ainda não foi ativada, o convite é reenviado ao novo email; se já estava ativa, o login passa a ser o novo email (mesma senha) e fica na Auditoria.
Nome precisa de nome + sobrenome (só letras), email é validado e normalizado (minúsculas), cargo é obrigatório para quem não é admin. Usuários com dado faltando aparecem com ⚠️ na lista (ex.: sem cargo, ou email provisório `@controle.local` vindo da migração).

## Acesso por responsabilidade
**Modelo:** `Setor → Cargo (com nível 1–4) → permissões padrão` + **exceções por pessoa** (Herdar / Liberar / Negar; negar sempre vence). Admin tem tudo.
A lista de permissões (24, em 5 grupos) fica no código (`modules/acesso/catalogo.py`); o banco guarda só *quem tem qual*.
Ações perigosas exigem **nível mínimo** além da permissão (ex.: excluir pedido/NF e cancelar palete = nível 3; gerenciar usuários = 3; gerenciar cargos = 4).

**Fluxo de entrada**
1. Admin abre **Administração → Usuários → Convidar** (nome, email, cargo).
2. O sistema gera um link de uso único (48h). Ninguém recebe senha por email, só o link.
3. A pessoa abre o link, cria a senha → o email fica **verificado** → entra.
4. "Esqueci minha senha" e 🔑 "alterar senha" funcionam igual (link de 60 min).

**Email (`EMAIL_MODE` no `.env`)**
- `console` (padrão, bom p/ dev): não envia nada; o link aparece na tela do convite para você copiar.
- `smtp`: envia de verdade (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_STARTTLS`). Se falhar, o usuário é criado mesmo assim e a tela avisa para reenviar. Para testar sem enviar nada real, use o [Mailpit](https://mailpit.axllent.org).

**Regras de segurança já implementadas**
- Permissões são lidas do banco a cada requisição: tirar uma permissão ou desativar o usuário vale **na hora**.
- Quem não é admin não concede o que não pode exercer, não mexe em admins, não edita a si mesmo e não atribui cargo de nível maior que o seu.
- Nunca fica sem admin ativo. Tudo que muda acesso vai para a aba **Auditoria**.
- Bloqueio após 5 erros de senha/15 min por email e 20 falhas/15 min por IP (login), e após 3 pedidos de reset/15 min por email e 10 pedidos/15 min por IP (reset) — tudo em memória (1 processo), com mensagem genérica que não revela qual limite estourou nem se o email existe. Login certo reseta o contador do email. Tentativa bloqueada é registrada em log com o email mascarado e o IP, sem senha.
- Cargos-padrão criados pelo seed: Auxiliar/Analista/Coordenador de Expedição, Analista/Coordenador de PCP, Faturista, Coordenador de Faturamento, Entregador, Gerente de Logística. Edite à vontade na aba Cargos.

**Migração 0002 (quem já tinha a v3):** `username` vira `username@controle.local`; admins continuam admins; **operador/entregador ficam sem cargo** (sem permissões) até você atribuir um.

## Limites conhecidos (honestidade)
- Bloqueio de login e hub de tempo real são em memória (1 processo). Trocar a senha **não** derruba tokens já emitidos (expiram em `ACCESS_TOKEN_EXPIRE_MINUTES`); desativar o usuário derruba na hora.
- O bloqueio por email continua existindo: alguém pode travar UMA conta por 15 min errando a senha 5 vezes de propósito. O limite por IP (20 falhas/15 min) não impede isso, mas impede varrer muitas contas e muitos resets do mesmo lugar — e em produção os limiters devem ir para Redis, com a mesma interface.
- Tempo real usa um hub **em memória**: funciona com 1 processo. Para vários workers, trocar por Postgres `LISTEN/NOTIFY` ou Redis (a interface `publish/subscribe` já isola isso).
- O app Android **não está incluído**: só o contrato da API (`docs/app-android.md`).
- Não existe mapa geográfico ainda (o "mapa" é o quadro por etapas). Próximo passo natural: lat/lng no cliente + Leaflet.
- Não há migração de dados do Mongo (o zip não tinha dados). Se tiver, dá para escrever um script `mongo → postgres`.
