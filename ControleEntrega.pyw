# ControleEntrega.pyw - launcher sem console (rodar com pythonw.exe)
#
# Duplo clique no atalho "ControleEntrega" (criado pelo instalador) e:
#   1. se o sistema JA esta rodando, so abre a janela (nao sobe 2 vezes);
#   2. aplica as migrations do banco (alembic upgrade head) - atualizar o
#      sistema vira "baixar a versao nova + duplo clique";
#   3. sobe o backend (FastAPI), que tambem serve a tela (frontend/dist):
#      1 processo, 1 porta, sem Node rodando no dia a dia;
#   4. espera o /health responder e abre o sistema em janela de app
#      (Edge/Chrome --app) ou no navegador padrao.
# Se algo falhar, aparece uma JANELA com o erro e o caminho do log: sem
# console, falha silenciosa vira "nao abre e ninguem sabe por que".
#
# Host/porta vem do backend/.env (HOST/PORT, gravados pelo instalador):
#   HOST=127.0.0.1 -> so este PC usa;  HOST=0.0.0.0 -> outros PCs da rede tambem.
#
# NOTA: arquivo em ASCII puro de proposito, igual aos .ps1 do launcher.
# O PowerShell 5.1 le scripts sem BOM como ANSI/Windows-1252, e acentos
# em UTF-8 quebravam o parser - por isso nada de acento aqui.
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
DIST = ROOT / "frontend" / "dist"
LOGS = ROOT / "logs"
LOGS.mkdir(exist_ok=True)
# So existe no Windows; em outro SO passar creationflags != 0 levanta ValueError.
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} | {msg}\n"
    try:
        with open(LOGS / "launcher.log", "a", encoding="utf-8") as f:
            f.write(line)
    except OSError:
        pass


def aviso(titulo, texto, erro=True):
    """Janela de mensagem do Windows (MessageBox). Fora do Windows, so loga."""
    log(f"{titulo}: {texto}")
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, texto, titulo, 0x10 if erro else 0x40)
        except Exception:
            pass


def ler_env():
    out = {}
    env = BACKEND / ".env"
    if env.exists():
        for linha in env.read_text(encoding="utf-8-sig").splitlines():
            linha = linha.strip()
            if linha and not linha.startswith("#") and "=" in linha:
                k, v = linha.split("=", 1)
                out[k.strip()] = v.split(" #")[0].strip()
    return out


def find_pythonw():
    # Prefere o pythonw do venv do backend (tem as dependencias instaladas).
    for candidate in (BACKEND / ".venv" / "Scripts" / "pythonw.exe", ROOT / ".venv" / "Scripts" / "pythonw.exe",
                      BACKEND / ".venv" / "bin" / "python"):
        if candidate.exists():
            return str(candidate)
    return sys.executable.replace("python.exe", "pythonw.exe")


def health(url):
    try:
        with urllib.request.urlopen(url + "health", timeout=2) as r:
            return json.loads(r.read().decode()).get("status") == "online"
    except Exception:
        return False


def abrir_janela(url):
    """Abre como 'aplicativo' (janela propria, sem barra de endereco) se achar
    Edge ou Chrome; senao, navegador padrao."""
    candidatos = [
        shutil.which("msedge"), shutil.which("chrome"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
    ]
    for exe in candidatos:
        if exe and os.path.isfile(exe):
            subprocess.Popen([exe, f"--app={url}"], creationflags=CREATE_NO_WINDOW)
            return
    webbrowser.open(url)


def main():
    env = ler_env()
    if not env:
        aviso("ControleEntrega", "Arquivo backend\\.env nao encontrado.\nRode o instalador: instalador\\Instalar-Servidor.bat")
        return
    host, port = env.get("HOST", "127.0.0.1"), env.get("PORT", "8000")
    # WORKERS = processos do servidor (1 por nucleo de CPU, ate uns 4).
    # Com mais de 1, o tempo real e o bloqueio de login passam pelo Postgres.
    workers = env.get("WORKERS", "1")
    workers = workers if workers.isdigit() and int(workers) >= 1 else "1"
    local = f"http://127.0.0.1:{port}/"
    abrir = f"http://localhost:{port}/"

    if health(local):
        log("Ja estava rodando: so abrindo a janela.")
        abrir_janela(abrir)
        return

    if not (DIST / "index.html").exists():
        aviso("ControleEntrega", "A tela do sistema ainda nao foi compilada (frontend\\dist).\n"
              "Rode o instalador de novo: instalador\\Instalar-Servidor.bat")
        return

    pythonw = find_pythonw()
    log(f"Iniciando ControleEntrega | python={pythonw} host={host} port={port} workers={workers}")

    # Migrations: o banco sempre na versao do codigo (atualizacao sem passo manual).
    with open(LOGS / "backend.log", "a", encoding="utf-8") as blog:
        mig = subprocess.run([pythonw, "-m", "alembic", "upgrade", "head"], cwd=str(BACKEND), stdout=blog,
                             stderr=subprocess.STDOUT, creationflags=CREATE_NO_WINDOW)
    if mig.returncode != 0:
        aviso("ControleEntrega - erro no banco", "Nao consegui atualizar o banco de dados.\n"
              "O PostgreSQL esta ligado? A senha no backend\\.env esta certa?\n\nDetalhes em: " + str(LOGS / "backend.log"))
        return

    backend_log = open(LOGS / "backend.log", "a", encoding="utf-8")  # noqa: SIM115 - fica aberto enquanto o servidor roda
    backend = subprocess.Popen(
        # --log-config: cada processo grava direto em logs/backend.log. Sem isso, com WORKERS > 1,
        # os processos-filho do pythonw nascem SEM stdout (None) e o log do uvicorn morre em
        # sys.stdout.isatty() -> filhos caindo em loop (pego no teste do instalador no Windows).
        [pythonw, "-m", "uvicorn", "app.main:app", "--host", host, "--port", port, "--proxy-headers",
         "--log-config", "logging-servidor.json",
         *(["--workers", workers] if workers != "1" else [])],
        cwd=str(BACKEND), stdout=backend_log, stderr=subprocess.STDOUT, creationflags=CREATE_NO_WINDOW,
    )
    log(f"Backend PID {backend.pid}")

    for _ in range(60):
        if health(local):
            break
        if backend.poll() is not None:
            aviso("ControleEntrega", "O servidor parou ao iniciar.\nDetalhes em: " + str(LOGS / "backend.log"))
            return
        time.sleep(1)
    else:
        aviso("ControleEntrega", "O servidor nao respondeu em 60 s.\nDetalhes em: " + str(LOGS / "backend.log"))
        return

    abrir_janela(abrir)
    log("Sistema no ar. Launcher aguardando o servidor (feche pelo Parar-ControleEntrega).")
    try:
        backend.wait()
    except KeyboardInterrupt:
        backend.terminate()
    log(f"Servidor encerrado (codigo {backend.returncode})")


if __name__ == "__main__":
    # Rede de seguranca: com pythonw nao ha console, entao qualquer excecao
    # inesperada sumiria. Aqui ela vai para o log E aparece numa janela.
    try:
        main()
    except Exception:
        import traceback
        log(traceback.format_exc())
        aviso("ControleEntrega - erro inesperado", "O launcher falhou.\nDetalhes em: " + str(LOGS / "launcher.log"))
