# Instalação no Windows

Dois papéis:

| PC | O que roda | Instalador |
|---|---|---|
| **Servidor** (1 só) | Banco (PostgreSQL) + backend, que também entrega a tela | `instalador\Instalar-Servidor.bat` |
| **Clientes** (quantos quiser) | Só o navegador, em janela de aplicativo | `instalador\Instalar-Cliente.bat` |

Cada pessoa entra com **o próprio login** em qualquer PC. Preferências (tema, página inicial...) ficam no servidor e seguem a pessoa; cada PC aparece como uma **sessão** em *Meu perfil → Sessões*.

## 1. Servidor

**Pré-requisitos:** nenhum além de Windows 10/11 com internet. O instalador baixa sozinho o que faltar pelo **winget** (o instalador de programas que já vem no Windows):

| Programa | Quando é instalado |
|---|---|
| Python 3.12 | se não houver Python 3.11 a 3.13 (prefere o 3.12; versões mais novas, ainda não testadas, e o atalho falso "python" da Microsoft Store são ignorados) |
| PostgreSQL 16 | se não houver nenhum PostgreSQL no PC (serviço do Windows ou algo na porta 5432, como Docker) |
| Node.js LTS | **só** se a tela não vier compilada (ZIP do código-fonte em vez do ZIP da Release) |

**Instalar:**
1. Baixe o ZIP da [Release](https://github.com/msantt/ControleEntrega/releases) mais nova (`ControleEntrega-X.Y.Z.zip`, já traz a tela compilada) e extraia, por exemplo, em `C:\ControleEntrega`.
   *(O ZIP do botão Code → Download ZIP também serve: só demora mais porque instala o Node e compila a tela.)*
2. Duplo clique em `instalador\Instalar-Servidor.bat` e clique **Sim** na janela do Windows pedindo administrador.
3. Responda até 3 perguntas: outros PCs vão usar? dados de demonstração? ligar sozinho com o Windows? E também o email/senha do primeiro admin.
4. O resto é sozinho:
   - instala o que faltar;
   - **cria o usuário e o banco no PostgreSQL com senha aleatória** (sem pgAdmin, sem SQL);
   - gera o `backend\.env`, cria as tabelas e os atalhos, e libera o firewall;
   - **liga o servidor uma vez para conferir** que responde, e só então diz "Pronto".

Se o PostgreSQL **já existia** no PC, ele pede a senha do usuário `postgres` uma única vez (para criar o banco; ela não é gravada). Se o PostgreSQL foi **instalado agora**, a senha do `postgres` é aleatória e fica em `backend\SENHA-POSTGRES.txt` (só administradores leem): guarde num cofre de senhas e apague o arquivo. O sistema não usa essa senha no dia a dia: ele roda com o usuário `controle`, que só manda no banco dele.

Atalhos criados: **ControleEntrega** (Área de Trabalho e Menu Iniciar) e **Parar ControleEntrega** (Menu Iniciar).

Opções pela linha de comando: `Instalar-Servidor.bat -Rede -Demo -IniciarComWindows` (sem perguntas) e `-CompilarTela` (força recompilar a tela, para quem mexeu no frontend).

**Atualizar:** extraia o ZIP novo **por cima** da mesma pasta (o `backend\.env` não vem no ZIP, então é preservado) e rode `Instalar-Servidor.bat` de novo. Ele para o servidor, atualiza tudo, aplica as migrations e confere que subiu; não pede senha do banco de novo.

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
| Instalador: "este Windows nao tem o winget" | Windows antigo: instale o *Instalador de Aplicativo* pela Microsoft Store, ou instale Python/PostgreSQL à mão e rode de novo |
| Instalador: senha do `postgres` incorreta 3 vezes | Esqueceu a senha do PostgreSQL que já existia: redefina pelo `pg_hba.conf` (troque `scram-sha-256` por `trust` em `127.0.0.1`, reinicie o serviço, `ALTER USER postgres PASSWORD '...'`, volte o `pg_hba.conf`) |
| Instalador: "Instalei o X, mas esta janela ainda nao o enxerga" | Raro: o Windows não atualizou o PATH. Feche e rode o instalador de novo |
| Instalador: "Nao consegui criar as tabelas" com `permissao negada para tabela alembic_version` (6.3.0) | O banco já existia com tabelas de outro usuário do PostgreSQL. Atualize para a 6.3.1 e rode o instalador de novo: ele pede a senha do `postgres` e passa as tabelas para o usuário do sistema |
| "Nao consegui atualizar o banco de dados" | PostgreSQL desligado, ou usuário/senha/banco do `DATABASE_URL` não existem |
| Servidor para ao iniciar, log fala de `SECRET_KEY` | `.env` com chave de exemplo/curta: rode `backend\.venv\Scripts\python -m app.scripts.configurar` |
| Outro PC não abre | Servidor instalado sem "outros PCs" (`HOST=127.0.0.1`), firewall bloqueando a 8000, ou rede marcada como *Pública* no Windows |
| Script `.ps1` não executa | Use os `.bat` (eles passam `-ExecutionPolicy Bypass` só para aquele script; o instalador também desbloqueia os arquivos baixados) |
| Tela antiga depois de atualizar | Ctrl+F5 (o service worker atualiza na próxima abertura) |
