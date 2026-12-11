"""Configurador do .env usado pelo instalador do Windows (sem banco)."""
from app.scripts.configurar import configurar, ler_env


def test_cria_env_sem_bom_e_troca_chave_de_exemplo(tmp_path):
    env = tmp_path / ".env"
    # .env antigo, COM BOM (como o PowerShell 5.1 grava) e com a chave de exemplo
    env.write_bytes("﻿DATABASE_URL=postgresql+psycopg://u:p@h:5432/db\n"
                    "SECRET_KEY=troque-por-um-valor-longo-e-aleatorio   # comentario\n"
                    "ADMIN_PASSWORD=troque-esta-senha-12345\n".encode())
    final = configurar(env, rede=False, interativo=False)
    bruto = env.read_bytes()
    assert not bruto.startswith(b"\xef\xbb\xbf")  # gravado SEM BOM
    lido = ler_env(env)
    assert lido["DATABASE_URL"] == "postgresql+psycopg://u:p@h:5432/db"  # não mexe no que já existe
    assert len(lido["SECRET_KEY"]) >= 32 and lido["SECRET_KEY"] != "troque-por-um-valor-longo-e-aleatorio"
    assert lido["ADMIN_PASSWORD"] != "troque-esta-senha-12345"
    assert lido["HOST"] == "127.0.0.1" and lido["PORT"] == "8000" and final["FRONTEND_URL"] == "http://localhost:8000"


def test_modo_rede_e_idempotente(tmp_path):
    env = tmp_path / ".env"
    configurar(env, rede=True, interativo=False)
    chave = ler_env(env)["SECRET_KEY"]
    configurar(env, rede=True, interativo=False)  # rodar de novo (atualização) não troca a chave
    lido = ler_env(env)
    assert lido["SECRET_KEY"] == chave and lido["HOST"] == "0.0.0.0"
    assert lido["FRONTEND_URL"].startswith("http://") and lido["FRONTEND_URL"] in lido["CORS_ORIGINS"]
    assert env.read_text().count("SECRET_KEY=") == 1
