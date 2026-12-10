# ControleEntrega.pyw - launcher sem console (rodar com pythonw.exe)
# Colocar este arquivo na RAIZ do repo ControleEntrega.
# Duplo clique (via atalho criado por Criar-Atalho-Desktop.ps1) abre o sistema
# no navegador, sem nenhuma janela de cmd/PowerShell.
# Logs: <repo>/logs/launcher.log e <repo>/logs/backend.log
# NOTA: arquivo em ASCII puro de proposito, igual aos .ps1 do launcher.
# O PowerShell 5.1 le scripts sem BOM como ANSI/Windows-1252, e acentos
# em UTF-8 quebravam o parser - por isso nada de acento aqui, nem em
# comentarios, nem em mensagens de log.
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
LOGS = ROOT / "logs"
LOGS.mkdir(exist_ok=True)

BACKEND_PORT = 8000
FRONTEND_PORT = 5173
BACKEND_URL = f"http://127.0.0.1:{BACKEND_PORT}/"
FRONTEND_URL = f"http://localhost:{FRONTEND_PORT}/"


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} | {msg}\n"
    try:
        with open(LOGS / "launcher.log", "a", encoding="utf-8") as f:
            f.write(line)
    except OSError:
        pass


def find_pythonw():
    # Prefere o pythonw do venv do backend; cai para o pythonw do sistema.
    for candidate in (BACKEND / ".venv" / "Scripts" / "pythonw.exe",
                      ROOT / ".venv" / "Scripts" / "pythonw.exe"):
        if candidate.exists():
            return str(candidate)
    # sys.executable aqui ja e pythonw.exe quando rodado com pythonw.
    return sys.executable.replace("python.exe", "pythonw.exe")


def wait_backend(timeout=60):
    for _ in range(timeout):
        try:
            with urllib.request.urlopen(BACKEND_URL, timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(1)
    return False


def main():
    log("Iniciando ControleEntrega (v6, app.main:app)")
    pythonw = find_pythonw()
    log(f"pythonw: {pythonw}")

    backend_log = open(LOGS / "backend.log", "a", encoding="utf-8")
    # CREATE_NO_WINDOW = 0x08000000 - nenhum console para o filho.
    creation = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    backend = subprocess.Popen(
        [pythonw, "-m", "uvicorn", "app.main:app",
         "--host", "127.0.0.1", "--port", str(BACKEND_PORT)],
        cwd=str(BACKEND), stdout=backend_log, stderr=subprocess.STDOUT,
        creationflags=creation,
    )
    log(f"Backend PID {backend.pid} na porta {BACKEND_PORT}")

    if not wait_backend():
        log("ERRO: backend nao respondeu em 60s. Ver logs/backend.log e se o PostgreSQL esta rodando.")
        return

    # Frontend: usa o build (npm run preview). Se nao houver dist/, cai para dev.
    dist = FRONTEND / "dist"
    cmd = ["npm", "run", "preview", "--", "--port", str(FRONTEND_PORT),
           "--host", "127.0.0.1"] if dist.exists() else ["npm", "run", "dev", "--", "--port", str(FRONTEND_PORT)]
    if not dist.exists():
        log("AVISO: frontend/dist nao existe - usando 'npm run dev'. Rode 'npm run build' no frontend para usar preview.")
    front_log = open(LOGS / "frontend.log", "a", encoding="utf-8")
    frontend = subprocess.Popen(cmd, cwd=str(FRONTEND), stdout=front_log,
                                stderr=subprocess.STDOUT, creationflags=creation,
                                shell=True)
    log(f"Frontend PID {frontend.pid} na porta {FRONTEND_PORT}")

    time.sleep(2)
    webbrowser.open(FRONTEND_URL)
    log("Navegador aberto. Launcher em execucao em segundo plano.")
    # Mantem o launcher vivo enquanto backend e frontend rodarem.
    try:
        while backend.poll() is None and frontend.poll() is None:
            time.sleep(5)
    except KeyboardInterrupt:
        pass
    log(f"Fim: backend={backend.poll()} frontend={frontend.poll()}")


if __name__ == "__main__":
    main()
