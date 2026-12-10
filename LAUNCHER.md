# Launcher ControleEntrega — sem janelas de cmd

Recomendação para a Injeplast: **não criar um .exe com PyInstaller agora**. O app já é Python + Node; o que abre as abas feias de cmd é o `iniciar.ps1` atual, que usa `uvicorn app:app` (legado) e `Start-Process powershell -NoExit`.

O launcher aqui usa `pythonw.exe` (Python sem console) + atalho na Área de Trabalho. Duplo clique abre o sistema no navegador, sem nenhuma janela de cmd. Ele sobe direto o backend v6 (`app.main:app`), então não depende da limpeza P0 — os arquivos legados ainda presentes no repo não são usados pelo launcher. O `iniciar.ps1` legado continua no repo, mas o launcher não o usa.

## O que há na raiz do repo

- `ControleEntrega.pyw` — launcher principal. Inicia o backend v6 (`app.main:app`, porta 8000) e o frontend (porta 5173) sem console, espera o backend responder e abre `http://localhost:5173` no navegador. Logs em `logs/launcher.log`, `logs/backend.log` e `logs/frontend.log`, na raiz do repo.
- `iniciar_oculto.ps1` — alternativa em PowerShell, mesma ideia, para quem prefere `.ps1`. Chama o `.pyw` com `pythonw.exe`.
- `Parar-ControleEntrega.ps1` — para backend e frontend (mata os processos nas portas 8000 e 5173).
- `Criar-Atalho-Desktop.ps1` — cria o atalho na Área de Trabalho apontando para o `.pyw`, com o `logo.ico` do repo.

## Como instalar (PC da empresa, Windows)

1. No PC, com o repo já clonado (ex.: `C:\ControleEntrega`), Python 3.12, Node 20 e PostgreSQL rodando, e `backend/.env` + `backend/.venv` prontos, rodar uma vez:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements-dev.txt
   alembic upgrade head
   python -m app.scripts.seed --demo
   cd ..\frontend
   npm install
   npm run build
   ```
   O `npm run build` é necessário porque o launcher usa `npm run preview` (frontend já compilado), não o `vite dev`. Se `frontend/dist/` não existir, o launcher cai para `npm run dev` e registra o aviso no log.
2. Duplo clique em `Criar-Atalho-Desktop.ps1` (botão direito → Executar com PowerShell). Ele cria `ControleEntrega` na Área de Trabalho.
3. Duplo clique no atalho. Sem cmd, sem PowerShell visível. O navegador abre em `http://localhost:5173` quando o backend estiver pronto (até ~30 s na primeira vez).

## Como parar

Duplo clique em `Parar-ControleEntrega.ps1` (ou feche o `pythonw.exe` no Gerenciador de Tarefas). Sem console, não há janela para fechar — por isso o script de parada existe, e os logs ficam em `logs/` na raiz do repo.

## Se o navegador não abrir

1. Abrir `logs/launcher.log` e `logs/backend.log` na raiz do repo.
2. Causas mais comuns: PostgreSQL parado, `.env` faltando, porta 8000/5173 já em uso, ou `frontend/dist/` inexistente (rodar `npm run build`).
3. Não esconder o console sem log: sem log, uma falha vira tela preta sem explicação — é o maior risco deste tipo de launcher.

## Por que não PyInstaller agora

PyInstaller `--noconsole --onefile` empacotaria o backend num `.exe` único, mas exige `.spec` manual para Alembic, imports dinâmicos e `.env`, e cada ajuste vira rebuild de 1–2 dias de trabalho. Só vale se a Injeplast exigir "um arquivo só, sem Python instalado". Fase 2, depois do relatório.

## O que NÃO fazer

- Não rodar `uvicorn app:app` (legado v1, CORS `*`, sem paletes/NF/despacho).
- Não usar `--reload` no uso diário.
- Não commitar `.env` nem `logs/` (`logs/` já está no `.gitignore`).
- Não expor a porta 8000 para fora do PC sem autenticação — o launcher usa `127.0.0.1` de propósito.
