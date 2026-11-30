"""Testa o modo SMTP de verdade contra um servidor SMTP local (aiosmtpd) — sem mock do smtplib."""
import socket

import pytest
from aiosmtpd.controller import Controller

from app.core import email as email_mod
from app.core.config import get_settings
from tests.conftest import login, mk_cargo


class Caixa:
    def __init__(self):
        self.msgs = []

    async def handle_DATA(self, server, session, envelope):
        self.msgs.append(envelope)
        return "250 OK"


def porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def smtp_server(monkeypatch):
    caixa, porta = Caixa(), porta_livre()
    ctrl = Controller(caixa, hostname="127.0.0.1", port=porta)
    ctrl.start()
    cfg = get_settings().model_copy(update={"EMAIL_MODE": "smtp", "SMTP_HOST": "127.0.0.1", "SMTP_PORT": porta,
                                            "SMTP_STARTTLS": False, "SMTP_FROM": "ControleEntrega <no-reply@t.com>"})
    monkeypatch.setattr("app.core.email.get_settings", lambda: cfg)
    monkeypatch.setattr("app.modules.acesso.service.get_settings", lambda: cfg)
    yield caixa, cfg
    ctrl.stop()


def test_envio_smtp_real(smtp_server):
    caixa, _ = smtp_server
    email_mod.send_email("pessoa@t.com", "Assunto de teste", "corpo com acentuação: ção")
    assert len(caixa.msgs) == 1
    m = caixa.msgs[0]
    assert m.rcpt_tos == ["pessoa@t.com"] and "Assunto de teste" in m.content.decode()


def test_convite_por_smtp_nao_devolve_link_na_api(client, admin, smtp_server):
    caixa, _ = smtp_server
    r = client.post("/usuarios", json={"nome": "Fulano Smtp", "email": "smtp@t.com", "cargo_id": mk_cargo("Aux", 1, [])}, headers=admin)
    body = r.json()
    assert r.status_code == 201 and body["email_enviado"] is True and body["convite_link"] is None  # link só por email
    assert len(caixa.msgs) == 1 and "definir-senha?token=" in caixa.msgs[0].content.decode()


def test_smtp_fora_do_ar_nao_perde_o_usuario(client, admin, monkeypatch):
    cfg = get_settings().model_copy(update={"EMAIL_MODE": "smtp", "SMTP_HOST": "127.0.0.1", "SMTP_PORT": porta_livre(),
                                            "SMTP_STARTTLS": False})
    monkeypatch.setattr("app.core.email.get_settings", lambda: cfg)
    monkeypatch.setattr("app.modules.acesso.service.get_settings", lambda: cfg)
    r = client.post("/usuarios", json={"nome": "Fulano Off", "email": "off@t.com", "cargo_id": mk_cargo("Aux", 1, [])}, headers=admin)
    body = r.json()
    assert r.status_code == 201 and body["email_enviado"] is False and "enviar" in body["email_erro"]
    assert body["usuario"]["status"] == "pendente"  # usuário existe; o admin pode reenviar depois


def test_smtp_sem_host_e_rejeitado_na_configuracao():
    with pytest.raises(ValueError):
        get_settings().__class__(DATABASE_URL="x", SECRET_KEY="y", EMAIL_MODE="smtp")
