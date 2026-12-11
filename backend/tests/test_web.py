"""Front servido pelo backend (SPA), headers de segurança e health check."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.web import FrontendMiddleware, SegurancaMiddleware


@pytest.fixture
def spa(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>SPA</html>")
    (tmp_path / "assets" / "app-123.js").write_text("console.log(1)")
    (tmp_path / "segredo.txt").write_text("nao deveria ser lido de fora")
    api = FastAPI()

    @api.get("/pedidos/")
    def pedidos():
        return {"api": True}

    api.add_middleware(FrontendMiddleware, dist=tmp_path)
    api.add_middleware(SegurancaMiddleware)
    return TestClient(api)


def test_navegacao_recebe_o_index_e_fetch_recebe_a_api(spa):
    r = spa.get("/pedidos", headers={"Accept": "text/html,application/xhtml+xml"})
    assert r.status_code == 200 and "SPA" in r.text
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-cache"
    assert spa.get("/pedidos/", headers={"Accept": "application/json"}).json() == {"api": True}


def test_assets_com_cache_longo_e_sem_path_traversal(spa):
    r = spa.get("/assets/app-123.js")
    assert r.status_code == 200 and "immutable" in r.headers["cache-control"]
    assert spa.get("/assets/../../etc/passwd", headers={"Accept": "application/json"}).status_code == 404


def test_headers_de_seguranca_em_toda_resposta(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["banco"] == "ok"
    for h in ("x-content-type-options", "x-frame-options", "referrer-policy", "x-request-id"):
        assert h in r.headers


def test_erro_inesperado_nao_vaza_traceback(client, monkeypatch):
    from app.modules.auth import router as auth_router

    def explode(*a, **k):
        raise RuntimeError("SELECT senha FROM segredo")

    monkeypatch.setattr(auth_router.AuthService, "info_token", explode)
    c = TestClient(client.app, raise_server_exceptions=False)
    r = c.post("/auth/token/validar", json={"token": "x" * 20})
    assert r.status_code == 500 and "segredo" not in r.text and "Informe o código" in r.json()["detail"]
