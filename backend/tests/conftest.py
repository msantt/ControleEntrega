import os


# precisa vir ANTES de importar o app (as settings são lidas no import)
def _url_de_teste() -> str:
    """TEST_DATABASE_URL, ou o DATABASE_URL do seu .env com o banco trocado por <nome>_test (nunca toca nos seus dados)."""
    if os.getenv("TEST_DATABASE_URL"):
        return os.environ["TEST_DATABASE_URL"]
    from pathlib import Path

    from dotenv import dotenv_values
    base = os.getenv("DATABASE_URL") or dotenv_values(Path(__file__).resolve().parents[1] / ".env").get("DATABASE_URL")
    if not base:
        return "postgresql+psycopg://controle:controle@localhost:5432/controle_test"
    return base.rsplit("/", 1)[0] + "/controle_test"


os.environ["DATABASE_URL"] = _url_de_teste()
os.environ.setdefault("SECRET_KEY", "test-secret-test-secret-test-secret-123456")
os.environ["EMAIL_MODE"] = "console"
os.environ["FRONTEND_URL"] = "http://front.test"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

import app.models  # noqa: E402,F401
from app.core.database import (  # noqa: E402
    Base,
    SessionLocal,
    engine,
    utcnow,  # noqa: E402
)
from app.core.email import outbox  # noqa: E402

# Limpa também os limiters por IP: o TestClient usa sempre o mesmo IP
# ("testclient") em todos os testes, então sem limpar aqui as falhas de um
# teste travariam o IP do teste seguinte — mesmo sendo testes diferentes.
from app.core.ratelimit import login_ip_limiter, login_limiter, reset_ip_limiter, reset_limiter  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.acesso.catalogo import TODAS  # noqa: E402
from app.modules.acesso.models import Cargo, CargoPermissao, Setor  # noqa: E402
from app.modules.auth.models import User  # noqa: E402

SENHA = "Senha-forte-1"
SO_ADMIN = {"usuarios:gerenciar", "cargos:gerenciar", "dispositivos:gerenciar"}
PERMS_OPERADOR = sorted(set(TODAS) - SO_ADMIN)  # tudo do dia a dia, sem gestão de acesso
PERMS_MOTORISTA = ["despacho:ver", "paletes:ver", "paletes:despachar", "paletes:entregar", "paletes:recusar"]


@pytest.fixture(scope="session", autouse=True)
def _schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture(autouse=True)
def _clean():
    outbox.clear(); login_limiter.clear(); reset_limiter.clear(); login_ip_limiter.clear(); reset_ip_limiter.clear()
    yield
    with engine.begin() as c:
        c.execute(text("TRUNCATE palete_eventos, paletes, faturamentos, pedido_itens, pedidos, clientes, "
                       "entregadores, materiais, acesso_auditoria, email_tokens, usuario_permissoes, cargo_permissoes, "
                       "sessoes, users, cargos, setores, dispositivos RESTART IDENTITY CASCADE"))


LEITOR: dict = {}  # cabeçalho do dispositivo de bipagem de teste (recriado a cada teste)


@pytest.fixture(autouse=True)
def _leitor():
    from app.modules.auth.models import User as _U  # noqa: F401
    from app.modules.dispositivos.service import DispositivoService
    with SessionLocal() as db:
        u = User(email="dono@t.com", nome="Dono Teste", is_admin=False, ativo=True, password_hash="x", email_verificado_em=utcnow())
        db.add(u); db.flush()
        _, raw = DispositivoService(db).criar("Coletor 01", u)
    LEITOR.clear(); LEITOR["X-Device-Token"] = raw
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:  # `with` dispara o lifespan (liga o hub de eventos)
        yield c


def mk_cargo(nome: str, nivel: int, perms) -> int:
    with SessionLocal() as db:
        setor = db.query(Setor).filter_by(nome="Setor Teste").first() or Setor(nome="Setor Teste")
        db.add(setor); db.flush()
        cargo = Cargo(nome=nome, setor_id=setor.id, nivel=nivel)
        db.add(cargo); db.flush()
        db.add_all(CargoPermissao(cargo_id=cargo.id, permissao=p) for p in perms)
        db.commit()
        return cargo.id


def mk_user(email: str, perms=(), nivel: int = 1, is_admin: bool = False, verificado: bool = True,
            ativo: bool = True, cargo_id: int | None = None) -> int:
    with SessionLocal() as db:
        if cargo_id is None and not is_admin:
            cargo_id = mk_cargo(f"cargo de {email}", nivel, perms)
        u = User(email=email, nome=email.split("@")[0].title() + " Teste", is_admin=is_admin, ativo=ativo,
                 password_hash=hash_password(SENHA) if verificado else None,
                 email_verificado_em=utcnow() if verificado else None, cargo_id=cargo_id)
        db.add(u); db.commit()
        return u.id


def login(client, email: str, senha: str = SENHA) -> dict:
    r = client.post("/auth/login", data={"username": email, "password": senha})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def make_user(client):
    """Cria o usuário e devolve (id, headers)."""
    def _make(email, perms=(), nivel=1, **kw):
        uid = mk_user(email, perms, nivel, **kw)
        return uid, login(client, email)
    return _make


@pytest.fixture
def admin(client):
    mk_user("admin@t.com", is_admin=True)
    return login(client, "admin@t.com")


@pytest.fixture
def operador(client):
    mk_user("op@t.com", PERMS_OPERADOR, nivel=3)
    return login(client, "op@t.com")


@pytest.fixture
def motorista(client):
    mk_user("moto@t.com", PERMS_MOTORISTA, nivel=1)
    return login(client, "moto@t.com")


@pytest.fixture
def cenario(client, operador):
    """Cliente + entregador + material + pedido 45123 (5000 un) + NF 9981 (5000 un)."""
    h = operador
    cli = client.post("/clientes/", json={"nome": "Alfa Ltda", "documento": "11.222.333/0001-81", "cidade": "Camaçari"}, headers=h).json()
    ent = client.post("/entregadores/", json={"nome": "Carlos", "cpf": "529.982.247-25"}, headers=h).json()
    mat = client.post("/materiais/", json={"nome": "Tampa PP"}, headers=h).json()
    ped = client.post("/pedidos/", json={"numero": "45123", "cliente_codigo": cli["codigo"],
                                         "itens": [{"material_codigo": mat["codigo"], "quantidade": 5000}]}, headers=h)
    assert ped.status_code == 201, ped.text
    nf = client.post("/faturamentos/", json={"numero_nf": "9981", "pedido_numero": "45123", "quantidade": 5000}, headers=h)
    assert nf.status_code == 201, nf.text
    return {"h": h, "cli": cli, "ent": ent, "mat": mat}
