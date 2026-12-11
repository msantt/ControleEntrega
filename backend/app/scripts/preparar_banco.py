"""Prepara o banco do ControleEntrega sozinho (usado pelo Instalar-Servidor).

Antes, quem instalava tinha que abrir o pgAdmin e digitar CREATE USER /
CREATE DATABASE na mão, e depois acertar a mesma senha no .env. Agora:

1. Se o DATABASE_URL do .env já conecta, não mexe em nada (é atualização).
2. Senão, entra como o superusuário do PostgreSQL (o `postgres`, cuja senha
   foi definida ao instalar o PostgreSQL) e cria:
     - o usuário `controle`, com uma senha ALEATÓRIA forte;
     - o banco `controle_entrega`, dono = esse usuário.
3. Grava o DATABASE_URL pronto no .env e confere que conecta.

A senha do superusuário só é usada aqui, vem por variável de ambiente
(CE_PG_ADMIN_SENHA, para não aparecer na lista de processos) e não é gravada
no .env: o sistema roda com o usuário `controle`, que só manda no banco dele.
Analogia: o síndico (postgres) abre o apartamento e entrega a chave ao
morador (controle); depois o sistema só anda com a chave do morador.

Códigos de saída (o instalador decide o que fazer com cada um):
    0  banco pronto
    2  precisa da senha do superusuário (CE_PG_ADMIN_SENHA não veio)
    3  senha do superusuário errada
    4  PostgreSQL inacessível (desligado, porta errada...)

Uso: python -m app.scripts.preparar_banco [--env caminho] [--host localhost] [--porta 5432]
"""
from __future__ import annotations

import argparse
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import quote

import psycopg
from psycopg import sql

from app.scripts.configurar import BACKEND_DIR, gravar_env, ler_env

PRONTO, PRECISA_SENHA, SENHA_ERRADA, INACESSIVEL = 0, 2, 3, 4


def _url_libpq(url: str) -> str:
    """O .env usa o formato do SQLAlchemy (postgresql+psycopg://); o psycopg puro quer postgresql://."""
    return url.replace("postgresql+psycopg://", "postgresql://", 1)


def conecta(url: str) -> bool:
    try:
        with psycopg.connect(_url_libpq(url), connect_timeout=5):
            return True
    except psycopg.Error:
        return False


def preparar(caminho: Path, *, host: str = "localhost", porta: str = "5432",
             admin_usuario: str = "postgres", admin_senha: str | None = None,
             papel: str = "controle", banco: str = "controle_entrega") -> int:
    exemplo = BACKEND_DIR / ".env.example"
    if not caminho.exists() and exemplo.exists():
        # primeira instalação: o .env nasce do exemplo (com os comentários que explicam cada opção)
        caminho.write_text(exemplo.read_text(encoding="utf-8"), encoding="utf-8")
    url_atual = ler_env(caminho).get("DATABASE_URL", "")
    if url_atual and conecta(url_atual):
        print("- Banco já configurado e acessível: nada a fazer.")
        return PRONTO
    if not admin_senha:
        return PRECISA_SENHA

    try:
        # autocommit: CREATE DATABASE não roda dentro de transação
        admin = psycopg.connect(host=host, port=porta, user=admin_usuario, password=admin_senha,
                                dbname="postgres", connect_timeout=5, autocommit=True)
    except psycopg.OperationalError as e:
        texto = str(e).lower()
        if "password" in texto or "senha" in texto or "autentica" in texto:
            return SENHA_ERRADA
        print(f"- Não consegui falar com o PostgreSQL em {host}:{porta}: {e}", file=sys.stderr)
        return INACESSIVEL

    senha_app = secrets.token_urlsafe(24)
    with admin:
        existe_papel = admin.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (papel,)).fetchone()
        # CREATE/ALTER ROLE não aceitam parâmetro ($1) na senha: sql.Literal escapa com segurança.
        comando = "ALTER ROLE {} WITH LOGIN PASSWORD {}" if existe_papel else "CREATE ROLE {} WITH LOGIN PASSWORD {}"
        admin.execute(sql.SQL(comando).format(sql.Identifier(papel), sql.Literal(senha_app)))
        print(f"- Usuário do banco '{papel}' {'com senha nova' if existe_papel else 'criado'}.")

        if admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (banco,)).fetchone():
            admin.execute(sql.SQL("ALTER DATABASE {} OWNER TO {}").format(sql.Identifier(banco), sql.Identifier(papel)))
            print(f"- Banco '{banco}' já existia: agora pertence a '{papel}' (dados preservados).")
        else:
            admin.execute(sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8' TEMPLATE template0").format(
                sql.Identifier(banco), sql.Identifier(papel)))
            print(f"- Banco '{banco}' criado.")

    url = f"postgresql+psycopg://{quote(papel, safe='')}:{quote(senha_app, safe='')}@{host}:{porta}/{banco}"
    gravar_env(caminho, {"DATABASE_URL": url})
    if not conecta(url):
        print("- Criei o banco, mas a conexão de teste falhou. Confira o pg_hba.conf.", file=sys.stderr)
        return INACESSIVEL
    print("- DATABASE_URL gravado no .env e conexão conferida.")
    return PRONTO


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--env", type=Path, default=BACKEND_DIR / ".env")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--porta", default="5432")
    a = ap.parse_args()
    return preparar(a.env, host=a.host, porta=a.porta,
                    admin_usuario=os.getenv("CE_PG_ADMIN_USUARIO", "postgres"),
                    admin_senha=os.getenv("CE_PG_ADMIN_SENHA"))


if __name__ == "__main__":
    raise SystemExit(main())
