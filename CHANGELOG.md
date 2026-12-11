# Changelog

Formato: [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) · versões em [SemVer](https://semver.org/lang/pt-BR/).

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
