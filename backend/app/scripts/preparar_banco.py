"""Prepara o banco do ControleEntrega sozinho (usado pelo Instalar-Servidor).

Antes, quem instalava tinha que abrir o pgAdmin e digitar CREATE USER /
CREATE DATABASE na mão, e depois acertar a mesma senha no .env. Agora:

1. Se o DATABASE_URL do .env já conecta E esse usuário manda nas tabelas,
   não mexe em nada (é atualização).
2. Se conecta mas as tabelas são de outro usuário (banco criado numa tentativa
   anterior, pelo pgAdmin ou com o `postgres`), entra como superusuário e passa
   as tabelas para o usuário do .env. Sem isso as migrations param em
   "permissão negada para tabela alembic_version".
3. Senão, entra como o superusuário do PostgreSQL (o `postgres`, cuja senha
   foi definida ao instalar o PostgreSQL) e cria:
     - o usuário `controle`, com uma senha ALEATÓRIA forte;
     - o banco `controle_entrega`, dono = esse usuário (se o banco já existia,
       as tabelas dele também passam para esse usuário).
4. Grava o DATABASE_URL pronto no .env e confere que conecta.

A senha do superusuário só é usada aqui, vem por variável de ambiente
(CE_PG_ADMIN_SENHA, para não aparecer na lista de processos) e não é gravada
no .env: o sistema roda com o usuário `controle`, que só manda no banco dele.
Analogia: o síndico (postgres) abre o apartamento e entrega a chave ao
morador (controle); depois o sistema só anda com a chave do morador. Se o
apartamento já tinha armários trancados por um morador antigo (tabelas de
outro usuário), o síndico entrega também a chave de cada armário.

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


def _params(url: str) -> dict:
    """Pedaços do DATABASE_URL (usuário, banco, host, porta), sem a senha."""
    from sqlalchemy.engine import make_url  # import local: só este caminho precisa
    u = make_url(url)
    return {"usuario": u.username, "banco": u.database, "host": u.host or "localhost", "porta": str(u.port or 5432)}


# Objetos do schema public que NÃO são do usuário conectado. Sequências presas a uma
# coluna (id serial) ficam de fora: mudam de dono junto com a tabela.
SQL_ALHEIOS = """
    SELECT c.relname, c.relkind FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'v', 'm', 'S')
      AND c.relowner <> (SELECT oid FROM pg_roles WHERE rolname = %s)
      AND NOT (c.relkind = 'S' AND EXISTS (
            SELECT 1 FROM pg_depend d WHERE d.objid = c.oid AND d.deptype IN ('a', 'i')))
"""
TIPOS = {"r": "TABLE", "p": "TABLE", "v": "VIEW", "m": "MATERIALIZED VIEW", "S": "SEQUENCE"}


def pode_migrar(url: str) -> bool:
    """O usuário do .env consegue rodar as migrations? (é dono de tudo e pode criar no schema)"""
    try:
        with psycopg.connect(_url_libpq(url), connect_timeout=5) as c:
            eu = c.execute("SELECT current_user").fetchone()[0]
            if c.execute("SELECT rolsuper FROM pg_roles WHERE rolname = current_user").fetchone()[0]:
                return True
            if not c.execute("SELECT has_schema_privilege('public', 'CREATE')").fetchone()[0]:
                return False
            return c.execute(SQL_ALHEIOS, (eu,)).fetchone() is None
    except psycopg.Error:
        return False


def entregar_objetos(admin: dict, banco: str, papel: str) -> int:
    """Como superusuário, passa ao `papel` o schema public e tudo que há nele. Devolve quantos mudaram."""
    with psycopg.connect(**admin, dbname=banco, connect_timeout=5, autocommit=True) as c:
        alheios = c.execute(SQL_ALHEIOS, (papel,)).fetchall()
        with c.transaction():
            c.execute(sql.SQL("ALTER SCHEMA public OWNER TO {}").format(sql.Identifier(papel)))
            for nome, tipo in alheios:
                c.execute(sql.SQL("ALTER {} public.{} OWNER TO {}").format(
                    sql.SQL(TIPOS[tipo]), sql.Identifier(nome), sql.Identifier(papel)))
            for (tipo,) in c.execute(
                    "SELECT t.typname FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace "
                    "WHERE n.nspname = 'public' AND t.typtype IN ('e', 'd') "
                    "AND t.typowner <> (SELECT oid FROM pg_roles WHERE rolname = %s)", (papel,)).fetchall():
                c.execute(sql.SQL("ALTER TYPE public.{} OWNER TO {}").format(sql.Identifier(tipo), sql.Identifier(papel)))
    return len(alheios)


def _entrar_como_admin(host: str, porta: str, usuario: str, senha: str):
    """Conexão de superusuário, ou o código de saída se não deu."""
    try:
        # autocommit: CREATE DATABASE não roda dentro de transação
        return psycopg.connect(host=host, port=porta, user=usuario, password=senha,
                               dbname="postgres", connect_timeout=5, autocommit=True)
    except psycopg.OperationalError as e:
        texto = str(e).lower()
        if "password" in texto or "senha" in texto or "autentica" in texto:
            return SENHA_ERRADA
        print(f"- Não consegui falar com o PostgreSQL em {host}:{porta}: {e}", file=sys.stderr)
        return INACESSIVEL


def preparar(caminho: Path, *, host: str = "localhost", porta: str = "5432",
             admin_usuario: str = "postgres", admin_senha: str | None = None,
             papel: str = "controle", banco: str = "controle_entrega") -> int:
    exemplo = BACKEND_DIR / ".env.example"
    if not caminho.exists() and exemplo.exists():
        # primeira instalação: o .env nasce do exemplo (com os comentários que explicam cada opção)
        caminho.write_text(exemplo.read_text(encoding="utf-8"), encoding="utf-8")
    url_atual = ler_env(caminho).get("DATABASE_URL", "")
    if url_atual and conecta(url_atual):
        if pode_migrar(url_atual):
            print("- Banco já configurado e acessível: nada a fazer.")
            return PRONTO
        # Conecta, mas as tabelas são de outro usuário: as migrations iam parar em "permissão negada".
        atual = _params(url_atual)
        print(f"- O banco '{atual['banco']}' tem tabelas de outro usuário: o '{atual['usuario']}' não consegue "
              "atualizá-las. Vou passá-las para ele.")
        if not admin_senha:
            return PRECISA_SENHA
        admin = _entrar_como_admin(atual["host"], atual["porta"], admin_usuario, admin_senha)
        if isinstance(admin, int):
            return admin
        admin.close()
        n = entregar_objetos({"host": atual["host"], "port": atual["porta"], "user": admin_usuario,
                              "password": admin_senha}, atual["banco"], atual["usuario"])
        print(f"- {n} objeto(s) do banco agora pertencem a '{atual['usuario']}'.")
        if not pode_migrar(url_atual):
            print("- Passei as tabelas, mas o usuário ainda não consegue atualizá-las.", file=sys.stderr)
            return INACESSIVEL
        return PRONTO
    if not admin_senha:
        return PRECISA_SENHA

    admin = _entrar_como_admin(host, porta, admin_usuario, admin_senha)
    if isinstance(admin, int):
        return admin

    senha_app = secrets.token_urlsafe(24)
    with admin:
        existe_papel = admin.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (papel,)).fetchone()
        # CREATE/ALTER ROLE não aceitam parâmetro ($1) na senha: sql.Literal escapa com segurança.
        comando = "ALTER ROLE {} WITH LOGIN PASSWORD {}" if existe_papel else "CREATE ROLE {} WITH LOGIN PASSWORD {}"
        admin.execute(sql.SQL(comando).format(sql.Identifier(papel), sql.Literal(senha_app)))
        print(f"- Usuário do banco '{papel}' {'com senha nova' if existe_papel else 'criado'}.")

        banco_existia = admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (banco,)).fetchone()
        if banco_existia:
            admin.execute(sql.SQL("ALTER DATABASE {} OWNER TO {}").format(sql.Identifier(banco), sql.Identifier(papel)))
            print(f"- Banco '{banco}' já existia: agora pertence a '{papel}' (dados preservados).")
        else:
            admin.execute(sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8' TEMPLATE template0").format(
                sql.Identifier(banco), sql.Identifier(papel)))
            print(f"- Banco '{banco}' criado.")

    if banco_existia:
        # Dono do banco não é dono das tabelas: cada uma precisa mudar de dono também.
        n = entregar_objetos({"host": host, "port": porta, "user": admin_usuario, "password": admin_senha}, banco, papel)
        if n:
            print(f"- {n} tabela(s)/objeto(s) que eram de outro usuário agora pertencem a '{papel}'.")

    url = f"postgresql+psycopg://{quote(papel, safe='')}:{quote(senha_app, safe='')}@{host}:{porta}/{banco}"
    gravar_env(caminho, {"DATABASE_URL": url})
    if not conecta(url):
        print("- Criei o banco, mas a conexão de teste falhou. Confira o pg_hba.conf.", file=sys.stderr)
        return INACESSIVEL
    if not pode_migrar(url):
        print(f"- O usuário '{papel}' conecta, mas não consegue criar/alterar tabelas.", file=sys.stderr)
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
