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
from app.scripts.preparar_banco import INACESSIVEL, PRECISA_SENHA, PRONTO, SENHA_ERRADA, preparar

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
