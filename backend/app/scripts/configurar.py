"""Cria/atualiza o backend/.env de uma instalação (usado pelo instalador do Windows).

    python -m app.scripts.configurar                 # pergunta o que faltar
    python -m app.scripts.configurar --rede          # servidor acessível pelos outros PCs da rede
    python -m app.scripts.configurar --sem-perguntas # só completa com padrões (CI, reinstalação)

O que ele garante (sem apagar nada que você já configurou):
  - SECRET_KEY forte e aleatória (troca a de exemplo, se ainda estiver lá);
  - DATABASE_URL (pergunta host/usuário/senha/banco se não houver);
  - ADMIN_EMAIL / ADMIN_PASSWORD para o primeiro admin (seed);
  - HOST/PORT do servidor e FRONTEND_URL (base dos links de convite).

POR QUE EM PYTHON E NÃO NO POWERSHELL: o PowerShell 5.1 grava UTF-8 COM BOM
(3 bytes invisíveis no começo do arquivo). Com o BOM, a 1ª chave do .env vira
"\\ufeffDATABASE_URL" e o sistema diz que DATABASE_URL não existe. Aqui
gravamos UTF-8 SEM BOM, do jeito que o pydantic-settings espera.

Este script NÃO importa o app (que exige um .env válido para subir): ele é
justamente quem cria esse .env.
"""
import argparse
import contextlib
import getpass
import os
import re
import secrets
import socket
import sys
from pathlib import Path
from urllib.parse import quote

BACKEND_DIR = Path(__file__).resolve().parents[2]
CHAVES_FRACAS = {"", "troque-por-um-valor-longo-e-aleatorio", "changeme", "secret", "troque"}
SENHAS_EXEMPLO = {"", "troque-esta-senha-12345"}


def ler_env(caminho: Path) -> dict[str, str]:
    """Lê KEY=valor ignorando comentários (inclusive `# ...` no fim da linha)."""
    out: dict[str, str] = {}
    if not caminho.exists():
        return out
    for linha in caminho.read_text(encoding="utf-8-sig").splitlines():  # -sig: tolera .env antigo COM BOM
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        k, v = linha.split("=", 1)
        v = re.sub(r"\s+#.*$", "", v).strip().strip('"').strip("'")
        out[k.strip()] = v
    return out


def gravar_env(caminho: Path, valores: dict[str, str]) -> None:
    """Reescreve o .env mantendo a ordem/comentários do arquivo atual e
    acrescentando no fim as chaves novas."""
    linhas = caminho.read_text(encoding="utf-8-sig").splitlines() if caminho.exists() else []
    feitas: set[str] = set()
    saida = []
    for linha in linhas:
        k = linha.split("=", 1)[0].strip() if "=" in linha and not linha.lstrip().startswith("#") else None
        if k in valores:
            saida.append(f"{k}={valores[k]}")
            feitas.add(k)
        else:
            saida.append(linha)
    novas = [k for k in valores if k not in feitas]
    if novas:
        saida += ["", "# --- gerado pelo configurador ---"] + [f"{k}={valores[k]}" for k in novas]
    caminho.write_text("\n".join(saida) + "\n", encoding="utf-8")  # utf-8 SEM BOM
    with contextlib.suppress(OSError):
        caminho.chmod(0o600)  # só o dono lê (no Windows é ignorado; lá vale a permissão da pasta)


def perguntar(texto: str, padrao: str = "", segredo: bool = False, interativo: bool = True) -> str:
    if not interativo:
        return padrao
    sufixo = f" [{padrao}]" if padrao and not segredo else ""
    resp = (getpass.getpass if segredo else input)(f"{texto}{sufixo}: ").strip()
    return resp or padrao


def ip_da_rede() -> str:
    """IP deste PC na rede local (sem enviar nada: UDP 'connect' só escolhe a interface)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def configurar(caminho: Path, rede: bool, interativo: bool) -> dict[str, str]:
    atual = ler_env(caminho)
    if not atual and (BACKEND_DIR / ".env.example").exists() and not caminho.exists():
        caminho.write_text((BACKEND_DIR / ".env.example").read_text(encoding="utf-8"), encoding="utf-8")
        atual = ler_env(caminho)
    novo: dict[str, str] = {}

    if atual.get("SECRET_KEY", "").lower() in CHAVES_FRACAS or len(atual.get("SECRET_KEY", "")) < 32:
        novo["SECRET_KEY"] = secrets.token_urlsafe(48)
        print("- SECRET_KEY nova gerada (aleatória).")

    url = atual.get("DATABASE_URL", "")
    # Pergunta se não há URL, ou se ainda é a do exemplo (usuário/senha "controle") numa instalação interativa.
    if not url or ("controle:controle@" in url and interativo):
        print("\nBanco de dados PostgreSQL (Enter aceita o padrão entre colchetes):")
        host = perguntar("  Servidor do banco", "localhost", interativo=interativo)
        porta = perguntar("  Porta", "5432", interativo=interativo)
        usuario = perguntar("  Usuário", "postgres", interativo=interativo)
        senha = perguntar("  Senha do usuário do banco", "controle", segredo=True, interativo=interativo)
        banco = perguntar("  Nome do banco", "controle_entrega", interativo=interativo)
        # quote(): senha com @ : / # quebraria a URL se fosse colada crua
        novo["DATABASE_URL"] = f"postgresql+psycopg://{quote(usuario, safe='')}:{quote(senha, safe='')}@{host}:{porta}/{banco}"

    if not atual.get("ADMIN_EMAIL") or atual.get("ADMIN_EMAIL") == "admin@suaempresa.com":
        novo["ADMIN_EMAIL"] = perguntar("\nEmail do primeiro administrador", "admin@controle.local", interativo=interativo)
    if atual.get("ADMIN_PASSWORD", "") in SENHAS_EXEMPLO:
        senha = perguntar("Senha do administrador (8+ caracteres, letras e números)", "", segredo=True,
                          interativo=interativo) or secrets.token_urlsafe(12) + "1a"
        if not interativo:
            # A senha não vai para a tela: a saída do instalador pode acabar em log.
            print("- Senha do admin gerada: veja ADMIN_PASSWORD no backend/.env (troque no primeiro acesso).")
        novo["ADMIN_PASSWORD"] = senha

    porta = atual.get("PORT") or "8000"
    host = "0.0.0.0" if rede else (atual.get("HOST") or "127.0.0.1")  # noqa: S104 - modo rede é escolha explícita
    novo["HOST"], novo["PORT"] = host, porta
    # Processos do servidor: no modo rede (vários PCs usando), 1 por par de
    # núcleos, até 4. Só este PC: 1 basta. Quem já escolheu, mantém.
    novo["WORKERS"] = atual.get("WORKERS") or (str(max(1, min(4, (os.cpu_count() or 2) // 2))) if rede else "1")
    base = f"http://{ip_da_rede() if rede else 'localhost'}:{porta}"
    novo["FRONTEND_URL"] = base  # links de convite/redefinição de senha apontam para cá
    origens = {o for o in atual.get("CORS_ORIGINS", "").split(",") if o} | {base, "http://localhost:5173"}
    novo["CORS_ORIGINS"] = ",".join(sorted(origens))

    gravar_env(caminho, novo)
    return {**atual, **novo}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rede", action="store_true", help="aceitar conexões dos outros PCs (HOST=0.0.0.0)")
    ap.add_argument("--sem-perguntas", action="store_true", help="não perguntar nada; usar padrões")
    ap.add_argument("--arquivo", default=str(BACKEND_DIR / ".env"))
    a = ap.parse_args()
    final = configurar(Path(a.arquivo), a.rede, interativo=not a.sem_perguntas and sys.stdin.isatty())
    print(f"\n.env pronto em {a.arquivo}. O sistema vai abrir em {final['FRONTEND_URL']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
