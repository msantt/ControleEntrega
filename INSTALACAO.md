# Instalação no Windows

Dois papéis:

| PC | O que roda | Instalador |
|---|---|---|
| **Servidor** (1 só) | Banco (PostgreSQL) + backend, que também entrega a tela | `instalador\Instalar-Servidor.bat` |
| **Clientes** (quantos quiser) | Só o navegador, em janela de aplicativo | `instalador\Instalar-Cliente.bat` |

Cada pessoa entra com **o próprio login** em qualquer PC. Preferências (tema, página inicial...) ficam no servidor e seguem a pessoa; cada PC aparece como uma **sessão** em *Meu perfil → Sessões*.

## 1. Servidor

**Pré-requisitos** (instale uma vez):
1. [Python 3.11+](https://www.python.org/downloads/) — marque **"Add python.exe to PATH"**.
2. [Node.js 20 LTS](https://nodejs.org/) — só para compilar a tela; não fica rodando.
3. [PostgreSQL 16](https://www.postgresql.org/download/windows/) — anote a senha do usuário `postgres`.
   Crie o banco (pgAdmin ou `psql -U postgres`):
   ```sql
   CREATE USER controle WITH PASSWORD 'uma-senha-boa';
   CREATE DATABASE controle_entrega OWNER controle;
   ```
   *(Alternativa: Docker Desktop + `docker compose up -d db` na pasta do projeto.)*

**Instalar:**
1. Baixe o projeto (botão *Code → Download ZIP* do GitHub, na branch desejada) e extraia, por exemplo, em `C:\ControleEntrega`.
2. Duplo clique em `instalador\Instalar-Servidor.bat`. Ele pergunta:
   - se **outros PCs** vão usar (libera a porta 8000 no firewall — rode *como Administrador* para isso);
   - se quer **dados de demonstração**;
   - dados do banco e do **primeiro admin** (gera o `backend\.env` com uma `SECRET_KEY` aleatória).
3. No fim ele mostra o endereço para os outros PCs (ex.: `http://192.168.0.10:8000`) e cria os atalhos:
   - **ControleEntrega** (Área de Trabalho e Menu Iniciar) — abre o sistema;
   - **Parar ControleEntrega** (Menu Iniciar) — encerra o servidor.

Opções pela linha de comando: `Instalar-Servidor.bat -Rede -Demo -IniciarComWindows`.

**Atualizar:** baixe a versão nova por cima (o `backend\.env` não vem no ZIP, então é preservado) e rode `Instalar-Servidor.bat` de novo. As migrations do banco são aplicadas sozinhas — o launcher também as aplica a cada abertura.

> Depois da 6.1 todo mundo precisa **entrar de novo uma vez** (os tokens antigos não tinham sessão).

**Vários processos (6.2):** no modo rede o instalador grava `WORKERS` no `backend\.env` (1 processo para cada 2 núcleos, até 4); só este PC usa 1. Para mudar, edite `WORKERS=` e reabra o sistema. Mais processos = mais bipagens e telas ao mesmo tempo (no teste: o dobro de requisições por segundo com 4). O atalho **Parar ControleEntrega** encerra todos os processos juntos.

## 2. Clientes (outros PCs)

1. Copie a pasta `instalador` (e o `logo.ico`, se quiser o ícone) para o PC, ou abra a pasta do servidor pela rede.
2. Duplo clique em `Instalar-Cliente.bat` e informe o endereço do servidor.
3. Pronto: atalho **ControleEntrega** que abre em janela própria (Edge/Chrome em modo app).

Sem instalar nada: abra o endereço no Edge/Chrome e use **⋯ → Aplicativos → Instalar este site como aplicativo**. O sistema é um PWA (manifesto + ícones), então vira um "programa" com ícone e janela própria.

Dica: em *Meu perfil → Este computador* dê um nome ao PC (ex.: "Balcão 2") para reconhecê-lo na lista de sessões.

## Como funciona o launcher (`ControleEntrega.pyw`)

Roda com `pythonw.exe` (sem janela de console):
1. Se o sistema já está no ar, só abre a janela.
2. `alembic upgrade head` (banco na versão do código).
3. Sobe `uvicorn app.main:app` em `HOST:PORT` do `backend\.env` (`127.0.0.1` = só este PC; `0.0.0.0` = rede).
4. Espera o `/health` e abre `http://localhost:PORT` em janela de app.

Qualquer erro vira uma **janela de aviso** com o caminho do log. Logs em `logs\launcher.log` e `logs\backend.log`.

## Problemas comuns

| Sintoma | Causa provável |
|---|---|
| "Nao consegui atualizar o banco de dados" | PostgreSQL desligado, ou usuário/senha/banco do `DATABASE_URL` não existem |
| Servidor para ao iniciar, log fala de `SECRET_KEY` | `.env` com chave de exemplo/curta: rode `backend\.venv\Scripts\python -m app.scripts.configurar` |
| Outro PC não abre | Servidor instalado sem "outros PCs" (`HOST=127.0.0.1`), firewall bloqueando a 8000, ou rede marcada como *Pública* no Windows |
| Script `.ps1` não executa | Use os `.bat` (eles passam `-ExecutionPolicy Bypass` só para aquele script) |
| Tela antiga depois de atualizar | Ctrl+F5 (o service worker atualiza na próxima abertura) |
