"""Vários processos (workers): o que antes vivia na memória agora vive no Postgres.

Simulamos "outro processo" de dois jeitos:
- uma SEGUNDA instância do limitador (como se fosse o mesmo código rodando
  em outro worker): a contagem tem que ser a mesma;
- um NOTIFY enviado por uma conexão psycopg crua, fora do app (como se a
  bipagem tivesse acontecido em outro worker): a tela tem que receber.
"""
import json

import psycopg
from sqlalchemy import text

from app.core.config import get_settings
from app.core.database import dsn_libpq, engine
from app.core.events import CANAL
from app.core.ratelimit import AttemptLimiter, login_limiter


def test_limite_de_login_vale_entre_processos():
    """5 falhas espalhadas por 2 'processos' bloqueiam do mesmo jeito que 5 num só."""
    worker_a = AttemptLimiter("login", max_attempts=5, window_seconds=900)
    worker_b = AttemptLimiter("login", max_attempts=5, window_seconds=900)
    for i in range(5):
        (worker_a if i % 2 else worker_b).fail("vitima@t.com")
    assert worker_a.blocked("vitima@t.com") and worker_b.blocked("vitima@t.com")
    assert login_limiter.blocked("vitima@t.com")  # o limitador de verdade enxerga também
    assert not worker_a.blocked("outra@t.com")


def test_limite_guarda_so_hash_da_chave():
    """A tabela conta tentativas sem virar uma lista de emails/IPs."""
    login_limiter.fail("segredo@t.com")
    with engine.connect() as c:
        linhas = c.execute(text("SELECT chave_hash FROM tentativas_limite")).scalars().all()
    assert linhas and all("segredo" not in h and len(h) == 64 for h in linhas)


def test_login_bloqueia_mesmo_com_falhas_em_outro_processo(client, make_user):
    """Falhas registradas 'por outro worker' contam no login deste."""
    make_user("alvo@t.com")
    outro_worker = AttemptLimiter("login", max_attempts=5, window_seconds=900)
    for _ in range(5):
        outro_worker.fail("alvo@t.com")
    r = client.post("/auth/login", data={"username": "alvo@t.com", "password": "Senha-forte-1"})
    assert r.status_code == 429


def test_evento_de_outro_processo_chega_na_tela(client, admin):
    """NOTIFY vindo de fora do processo (outro worker) aparece no WebSocket."""
    token = admin["Authorization"].split()[1]
    evento = {"tipo": "palete.status", "codigo": "OUTRO-WORKER-001", "para": "SEPARADO"}
    with client.websocket_connect(f"/despacho/ws?token={token}") as ws:
        with psycopg.connect(dsn_libpq(get_settings().DATABASE_URL), autocommit=True) as conn:
            conn.execute("SELECT pg_notify(%s, %s)", (CANAL, json.dumps(evento)))
        assert ws.receive_json() == evento
