# Changelog

Formato: [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) · versões em [SemVer](https://semver.org/lang/pt-BR/).

## [6.3.1] - 2026-12-14

### Corrigido
- **Instalação parava em "Nao consegui criar as tabelas"** com `permissão negada para tabela alembic_version` quando o banco `controle_entrega` já existia com tabelas de **outro usuário** do PostgreSQL (tentativa anterior, pgAdmin ou o próprio `postgres`). O instalador trocava o dono do banco, mas não o das tabelas, e quando o `.env` já conectava dizia "nada a fazer" sem conferir se o usuário conseguia alterá-las. Agora o `preparar_banco` confere se o usuário do `.env` é dono de tudo no schema `public`; se não for, pede a senha do `postgres` uma vez e passa schema, tabelas, views, sequências e tipos para ele, sem mudar a senha do banco nem apagar dados.
- `tests/test_preparar_banco.py`: banco existente com tabelas de outro usuário e `.env` que conecta mas não manda nas tabelas (os dois falhavam com o mesmo erro antes da correção).

## [6.3.0] - 2026-12-11

Instalação em **1 clique**: antes era preciso instalar Python, Node e PostgreSQL à mão e criar o banco com SQL no pgAdmin.

### Adicionado
- `Instalar-Servidor` instala sozinho pelo **winget** o que faltar: Python 3.12, PostgreSQL 16 e, só se a tela não vier compilada, Node.js. Ignora o atalho falso "python" da Microsoft Store.
- `app/scripts/preparar_banco.py`: cria o usuário `controle` e o banco com senha aleatória e grava o `DATABASE_URL`. Se o banco já conecta (atualização), não mexe. Se já havia PostgreSQL, pede a senha do `postgres` uma vez e não a grava.
- PostgreSQL instalado agora ganha senha de superusuário aleatória, guardada em `backend\SENHA-POSTGRES.txt` legível só por administradores.
- Instalador se reabre como administrador sozinho (UAC), desbloqueia os arquivos do ZIP baixado, para o servidor antes de atualizar e **liga o servidor uma vez para conferir o `/health`** antes de dizer "Pronto".
- Workflow **Release** (`.github/workflows/release.yml`): ZIP com a tela já compilada (`frontend/dist` + marca `.versao`), sem `.env`/`.venv`/`node_modules`. Disparo por tag `vX.Y.Z` ou manual.
- `-CompilarTela` força recompilar; pergunta "ligar com o Windows" no modo rede.
- `tests/test_preparar_banco.py`: cria, não mexe no que funciona, pede senha, senha errada, PostgreSQL desligado.
- Workflow **Instalador Windows**: instala do zero num Windows real (PowerShell 5.1), roda de novo, abre pelo launcher com vários processos e confere o "Parar"; testa a instalação silenciosa do PostgreSQL pelo winget. `-SemPerguntas` no instalador.

### Corrigido
- **Vários processos no Windows não subiam pelo launcher**: com `WORKERS` > 1, os processos-filho do `pythonw.exe` morriam em loop antes de escrever qualquer log. A caixa-preta no CI do Windows mostrou o motivo: o uvicorn repassa o número do **stdin** do pai para cada filho, que o reabre com `os.fdopen()`; sob o `pythonw` esse handle não existe no filho (`OSError: [WinError 6]`). O launcher agora sobe o servidor por `app.scripts.servidor`, que zera o stdin antes de chamar o uvicorn. E, como os filhos do `pythonw` nascem sem stdout/stderr, cada processo grava direto em `logs\backend.log` (`backend/logging-servidor.json`).
- Serviço do PostgreSQL **desativado** não ligava pelo instalador (agora fica Automático antes de iniciar).
- O instalador aceitava **qualquer Python 3.11+** e pegava versões novas ainda não testadas (no runner do Windows, o 3.15). Agora usa só 3.11 a 3.13, prefere o 3.12, instala o 3.12 se não houver nenhum e recria um `.venv` antigo feito com versão fora da faixa.

## [6.2.0] - 2026-12-11

Servidor pronto para **vários processos** (`WORKERS`). Medido na mesma máquina de 4 núcleos: carga mista de 72 → 146 req/s; bipagem no pico (40 telas + 5 bipagens/s) de p95 1,6 s → 0,48 s; 0 eventos perdidos.

### Adicionado
- `WORKERS` no `.env`: o launcher sobe o uvicorn com `--workers`; o instalador no modo rede sugere 1 por par de núcleos (até 4).
- Tempo real via **`LISTEN/NOTIFY` do Postgres**: cada processo escuta o canal `controle_eventos` numa thread própria; um evento publicado em qualquer processo chega às telas de todos. Se a escuta cair, reconecta sozinha e manda `resync` para as telas recarregarem.
- Bloqueio de login/reset **no banco** (tabela `tentativas_limite`, migration 0007): o limite vale para todos os processos e sobrevive a reinício. Só o hash sha256 do email/IP é gravado.
- `DB_MAX_CONEXOES` (padrão 80): orçamento total de conexões dividido entre os processos, para não estourar o `max_connections` do Postgres.
- Estresse `ao-vivo` confere se alguma tela perdeu evento.
- `tests/test_multiprocesso.py`: limiter compartilhado entre instâncias e NOTIFY de outra conexão chegando ao WebSocket.

### Alterado
- `DB_POOL_SIZE`/`DB_MAX_OVERFLOW` agora são opcionais (calculados a partir de `DB_MAX_CONEXOES / WORKERS`).
- Threads do servidor = tamanho do pool do processo (nunca mais threads esperando conexão que não existe).
- `Parar-ControleEntrega.ps1` derruba a árvore inteira de processos (pai + workers), não só quem ouve na porta.

## [6.1.1] - 2026-12-11

Achados do teste de estresse (`backend/estresse/`), todos reproduzidos contra o servidor real antes de corrigir.

### Corrigido
- **Pedido preso em `ENTREGA_PARCIAL`** com todos os paletes entregues: dois coletores entregando os últimos paletes no mesmo instante recalculavam o status vendo um ao outro "em trânsito" (12 de 15 pedidos no estresse). A bipagem agora trava o pedido antes do palete.
- **NF emitida em pedido cancelado**: a trava do pedido devolvia a cópia já carregada na memória, com o status antigo (14 de 25). `get_for_update` agora relê o pedido do banco.
- **NF cancelada com palete ativo**: cancelar/excluir NF não travava nada; gerar paletes ao mesmo tempo passava (29 de 30). Agora travam o pedido e releem a NF.
- **Servidor congelando ~30 s no pico**: o WebSocket consultava o banco dentro do event loop; com o pool de conexões cheio, o servidor inteiro parava (76 erros 500 com 20 telas ao vivo). A autenticação do WebSocket roda numa thread.
- Pool de conexões menor que o número de threads do servidor (15 × 40): agora 10 + 30, configurável (`DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`).
- Pool cheio ou banco fora do ar respondem **503 + Retry-After** com mensagem clara, em vez de 500.

### Alterado
- Tempo real: as telas juntam os eventos de ~1 s numa recarga só (com sorteio entre telas) em vez de recarregar tudo a cada bipagem. Bipagem no pico: de 0,8 s para 34 ms (p50). O destaque do palete continua instantâneo.
- Reconexão do WebSocket com sorteio, para as telas não voltarem todas juntas quando o servidor reinicia.
- "Último uso" do dispositivo gravado no máximo 1×/min (antes, toda bipagem do mesmo coletor disputava a mesma linha do banco).
- Ordem de travas documentada: **pedido primeiro, palete depois**, em todo o sistema.

### Adicionado
- `backend/estresse/estresse.py`: corridas, carga mista, telas ao vivo (WebSocket) e volume, com ✔/✘ por cenário.
- `tests/test_concorrencia.py`: as corridas viraram testes de regressão (confirmado que falham sem as correções).

## [6.1.0] - 2026-12-11

### Adicionado
- **Sessões por PC**: tabela `sessoes`; o JWT carrega o `jti` da sessão e o backend a confere a cada requisição. Logout real (`POST /auth/logout`), lista de sessões, encerrar uma sessão ou todas as outras; admin encerra as sessões de um usuário (auditado).
- **Preferências por usuário** (`users.preferencias`, JSONB validado): tema claro/escuro/sistema, densidade, página inicial, itens por página, período do dashboard, bipe de alerta.
- **Meu perfil**: dados, preferências, sessões e dispositivos, minha atividade, nome deste computador. Menu do usuário com avatar.
- **Relatórios**: entregas por entregador, paletes parados, produtividade da equipe (nova permissão `relatorios:equipe`), além do de faturamento; todos com CSV. Tela *Relatórios*.
- Coluna *Último login* e botão *Encerrar sessões* em Usuários.
- **Instalação**: backend serve a tela (`frontend/dist`), `app.scripts.configurar` gera o `.env`, instaladores `Instalar-Servidor` e `Instalar-Cliente`, PWA (manifesto, ícones, service worker).
- Cabeçalhos de segurança, `X-Request-ID`, handler de erro 500 sem vazar detalhes, `/health` checa o banco.
- CI (GitHub Actions): pytest com Postgres, ruff, build do front. `ruff` + `pyproject.toml`, `.editorconfig`, `.gitattributes`.

### Alterado
- Launcher: um processo só (sem `npm run preview`), aplica migrations, lê `HOST`/`PORT` do `.env`, não sobe duas vezes, mostra erros em janela.
- Trocar a senha encerra as outras sessões; redefinir pela tela de link e desativar o usuário encerram todas.
- `SECRET_KEY` de exemplo ou curta (< 32) impede o servidor de subir.
- Datas "de hoje" e agrupamentos por dia no fuso `America/Sao_Paulo`.

### Corrigido
- Pedido com todos os paletes cancelados voltava como `CANCELADO` sozinho; agora volta a `ABERTO` (cancelar pedido é ação explícita).
- Valores monetários saíam como texto no JSON; agora são números.
- N+1 nas consultas de paletes/despacho (itens do pedido carregados sem necessidade).
- Filtros de data do front usavam UTC (perdiam um dia à noite).

### Removido
- Código legado da v2 (`backend/main.py`, `app.py`, `routers/`, `frontend/js`, `iniciar.ps1`...), `Criar-Atalho-Desktop.ps1` (o instalador cria os atalhos) e `LAUNCHER.md` (virou `INSTALACAO.md`).

### Atenção ao atualizar
- Migration `0006`: todos precisam **entrar de novo uma vez**.
- Cargos de nível 3+ com `despacho:ver` recebem `relatorios:equipe` automaticamente.

## [6.0.0]
- PostgreSQL + Alembic, módulos por domínio, React, cargos/níveis/permissões, convites, dispositivos de bipagem, mapa de despacho, relatório de faturamento.
