"""Preparo automático do banco pelo instalador (cria usuário + banco com senha aleatória).

Roda contra o PostgreSQL de teste usando o usuário dos testes como "superusuário"
(no CI e no dev ele é). Cria um usuário/banco com nome sorteado e apaga no fim.
"""
import os
import uuid

import psycopg
import pytest
from psycopg import sql
from sqlalchemy.engine import make_url

from app.scripts.configurar import ler_env
from app.scripts.preparar_banco import (
    INACESSIVEL,
    PRECISA_SENHA,
    PRONTO,
    SENHA_ERRADA,
    conecta,
    pode_migrar,
    preparar,
)

URL = make_url(os.environ["DATABASE_URL"])
ADMIN = {"host": URL.host or "localhost", "porta": str(URL.port or 5432),
         "admin_usuario": URL.username, "admin_senha": URL.password}


@pytest.fixture
def nomes():
    nome = f"ce_teste_{uuid.uuid4().hex[:8]}"
    yield nome
    with psycopg.connect(host=ADMIN["host"], port=ADMIN["porta"], user=URL.username, password=URL.password,
                         dbname="postgres", autocommit=True) as c:
        c.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(nome)))
        c.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(nome)))


def test_cria_usuario_e_banco_e_grava_no_env(tmp_path, nomes):
    env = tmp_path / ".env"
    env.write_text("")  # vazio: sem isso nasceria do .env.example, cujo usuário de exemplo existe no dev
    assert preparar(env, **ADMIN, papel=nomes, banco=nomes) == PRONTO
    url = ler_env(env)["DATABASE_URL"]
    assert f"//{nomes}:" in url and url.endswith(f"/{nomes}")
    assert URL.password not in url  # a senha do superusuário NUNCA vai para o .env
    with psycopg.connect(url.replace("+psycopg", "")) as c:  # o usuário novo entra e é dono do banco
        assert c.execute("SELECT current_user").fetchone()[0] == nomes
        c.execute("CREATE TABLE prova (id int)")  # consegue criar tabelas (as migrations vão precisar)


def test_rodar_de_novo_nao_mexe_no_que_ja_funciona(tmp_path, nomes):
    env = tmp_path / ".env"
    env.write_text("")
    preparar(env, **ADMIN, papel=nomes, banco=nomes)
    antes = ler_env(env)["DATABASE_URL"]
    # atualização: sem senha de admin nenhuma, e a senha do banco continua a mesma
    assert preparar(env, host=ADMIN["host"], porta=ADMIN["porta"], admin_senha=None, papel=nomes, banco=nomes) == PRONTO
    assert ler_env(env)["DATABASE_URL"] == antes


def test_pede_senha_quando_nao_tem_como_conectar(tmp_path):
    env = tmp_path / ".env"
    env.write_text("DATABASE_URL=postgresql+psycopg://ninguem:errada@localhost:5432/nada\n")
    assert preparar(env, host=ADMIN["host"], porta=ADMIN["porta"], admin_senha=None) == PRECISA_SENHA


def test_senha_de_admin_errada(tmp_path):
    env = tmp_path / ".env"
    env.write_text("")
    assert preparar(env, **{**ADMIN, "admin_senha": "senha-errada-de-proposito"}) == SENHA_ERRADA


def test_postgres_inacessivel(tmp_path):
    env = tmp_path / ".env"
    env.write_text("")
    assert preparar(env, **{**ADMIN, "porta": "1"}) == INACESSIVEL  # porta onde nada escuta


# ---------------------------------------------------------------------------------------------
# Banco que já existia com tabelas de OUTRO usuário (tentativa anterior, pgAdmin, usuário postgres).
# Antes: o instalador dizia "nada a fazer" e as migrations paravam em
# "permissão negada para tabela alembic_version".
# ---------------------------------------------------------------------------------------------
def _como_admin(banco: str):
    return psycopg.connect(host=ADMIN["host"], port=ADMIN["porta"], user=URL.username, password=URL.password,
                           dbname=banco, autocommit=True)


def _tabelas_do_admin(banco: str) -> None:
    """Simula a tentativa anterior: tabelas criadas pelo superusuário, não pelo usuário do sistema."""
    with _como_admin(banco) as c:
        c.execute("CREATE TABLE alembic_version (version_num varchar(32) PRIMARY KEY)")
        c.execute("INSERT INTO alembic_version VALUES ('0005')")
        c.execute("CREATE TABLE clientes (id serial PRIMARY KEY, nome text)")  # serial = sequência presa à coluna
        c.execute("CREATE VIEW v_clientes AS SELECT nome FROM clientes")


def _consegue_migrar(url: str) -> None:
    with psycopg.connect(url.replace("+psycopg", "")) as c:
        c.execute("SELECT version_num FROM alembic_version").fetchone()
        c.execute("UPDATE alembic_version SET version_num = '0007'")
        c.execute("ALTER TABLE clientes ADD COLUMN lat double precision")  # migration precisa ser dona
        c.execute("INSERT INTO clientes (nome) VALUES ('ok')")  # e usar a sequência do id


def test_banco_existente_com_tabelas_de_outro_usuario(tmp_path, nomes):
    with _como_admin("postgres") as c:
        c.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(nomes)))
    _tabelas_do_admin(nomes)
    env = tmp_path / ".env"
    env.write_text("")
    assert preparar(env, **ADMIN, papel=nomes, banco=nomes) == PRONTO
    url = ler_env(env)["DATABASE_URL"]
    assert pode_migrar(url)
    _consegue_migrar(url)


def test_env_conecta_mas_tabelas_sao_de_outro_usuario(tmp_path, nomes):
    """O caso real: o .env já conecta ("nada a fazer"), mas o usuário não manda nas tabelas."""
    env = tmp_path / ".env"
    env.write_text("")
    assert preparar(env, **ADMIN, papel=nomes, banco=nomes) == PRONTO
    url = ler_env(env)["DATABASE_URL"]
    _tabelas_do_admin(nomes)
    assert conecta(url) and not pode_migrar(url)

    # sem a senha do superusuário não dá para consertar: o instalador pede a senha
    assert preparar(env, host=ADMIN["host"], porta=ADMIN["porta"], admin_senha=None, papel=nomes, banco=nomes) \
        == PRECISA_SENHA
    assert preparar(env, **ADMIN, papel=nomes, banco=nomes) == PRONTO
    assert ler_env(env)["DATABASE_URL"] == url  # senha do banco NÃO muda: só os donos das tabelas
    _consegue_migrar(url)
    # e na próxima atualização volta a ser "nada a fazer", sem pedir senha
    assert preparar(env, host=ADMIN["host"], porta=ADMIN["porta"], admin_senha=None, papel=nomes, banco=nomes) == PRONTO
