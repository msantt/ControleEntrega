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


def test_workers_sugerido_no_modo_rede_e_preservado(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    configurar(env, rede=False, interativo=False)
    assert ler_env(env)["WORKERS"] == "1"  # só este PC: 1 processo

    env2 = tmp_path / "rede.env"
    monkeypatch.setattr("os.cpu_count", lambda: 16)
    configurar(env2, rede=True, interativo=False)
    assert ler_env(env2)["WORKERS"] == "4"  # 1 por par de núcleos, no máximo 4

    env2.write_text(env2.read_text().replace("WORKERS=4", "WORKERS=2"))
    configurar(env2, rede=True, interativo=False)  # reinstalar não desfaz a escolha da pessoa
    assert ler_env(env2)["WORKERS"] == "2"
