from tests.conftest import LEITOR, PERMS_OPERADOR, mk_user, login


def _bip(client, h, extra_headers=None, codigo="45123-9981-001"):
    return client.post("/paletes/scan", json={"codigo": codigo, "para": "SEPARADO"}, headers={**h, **(extra_headers or {})})


def _gerar(client, cenario):
    r = client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 1000}, headers=cenario["h"])
    assert r.status_code == 201, r.text


def test_bipagem_sem_dispositivo_e_barrada(client, cenario):
    _gerar(client, cenario)
    h = cenario["h"]
    r = _bip(client, h)  # digitado no navegador: sem token de aparelho
    assert r.status_code == 403 and "dispositivo" in r.json()["detail"]
    assert _bip(client, h, {"X-Device-Token": "dsp_inventado"}).status_code == 403
    assert _bip(client, h, LEITOR).status_code == 200


def test_dispositivo_registra_origem_e_usuario(client, cenario):
    _gerar(client, cenario)
    r = _bip(client, cenario["h"], LEITOR)
    ev = r.json()["eventos"][-1]
    assert ev["dispositivo"] == "Coletor 01" and ev["usuario"]


def test_token_so_aparece_uma_vez_e_nao_fica_em_claro(client, admin):
    r = client.post("/dispositivos/", json={"nome": "Celular Maria"}, headers=admin)
    assert r.status_code == 201
    tok = r.json()["token"]
    assert tok.startswith("dsp_") and "token" not in client.get("/dispositivos/", headers=admin).json()[0]
    from app.core.database import SessionLocal
    from app.modules.dispositivos.models import Dispositivo
    with SessionLocal() as db:
        assert all(tok not in (d.token_hash + d.token_prefixo) for d in db.query(Dispositivo))


def test_bloquear_e_trocar_token_valem_na_hora(client, cenario, admin):
    _gerar(client, cenario)
    d = client.post("/dispositivos/", json={"nome": "Coletor 02"}, headers=admin).json()
    h2 = {"X-Device-Token": d["token"]}
    assert _bip(client, cenario["h"], h2).status_code == 200
    client.patch(f"/dispositivos/{d['dispositivo']['id']}", json={"ativo": False}, headers=admin)
    assert _bip(client, cenario["h"], h2, "45123-9981-002").status_code == 403
    client.patch(f"/dispositivos/{d['dispositivo']['id']}", json={"ativo": True}, headers=admin)
    novo = client.post(f"/dispositivos/{d['dispositivo']['id']}/novo-token", headers=admin).json()["token"]
    assert _bip(client, cenario["h"], h2, "45123-9981-002").status_code == 403  # token velho morreu
    assert _bip(client, cenario["h"], {"X-Device-Token": novo}, "45123-9981-002").status_code == 200


def test_gerenciar_dispositivos_exige_permissao_e_nivel(client, make_user):
    _, h1 = make_user("n1@t.com", ["dispositivos:gerenciar"], nivel=1)
    assert client.get("/dispositivos/", headers=h1).status_code == 403  # precisa nível 3
    _, h3 = make_user("n3@t.com", ["dispositivos:gerenciar"], nivel=3)
    assert client.get("/dispositivos/", headers=h3).status_code == 200
    assert client.post("/dispositivos/", json={"nome": "Dup"}, headers=h3).status_code == 201
    assert client.post("/dispositivos/", json={"nome": "Dup"}, headers=h3).status_code == 409


def test_dados_do_usuario_validados(client, admin):
    base = {"email": "ana@empresa.com", "is_admin": True}
    assert client.post("/usuarios", json={**base, "nome": "Ana"}, headers=admin).status_code == 422          # sem sobrenome
    assert client.post("/usuarios", json={**base, "nome": "Ana 123 Silva"}, headers=admin).status_code == 422
    assert client.post("/usuarios", json={**base, "email": "ana@empresa", "nome": "Ana Silva"}, headers=admin).status_code == 422
    r = client.post("/usuarios", json={**base, "email": "  ANA@Empresa.com ", "nome": "  ana   d'Ávila-Silva "}, headers=admin)
    assert r.status_code == 201, r.text
    u = r.json()["usuario"]
    assert u["email"] == "ana@empresa.com" and u["nome"] == "ana d'Ávila-Silva"


def test_pendencias_sinalizadas(client, admin):
    mk_user("semcargo@t.com", cargo_id=None, is_admin=False)  # cria cargo automático; força um sem cargo abaixo
    from app.core.database import SessionLocal
    from app.modules.auth.models import User
    with SessionLocal() as db:
        u = db.query(User).filter_by(email="semcargo@t.com").one(); u.cargo_id = None; u.email = "x@controle.local"; db.commit()
    itens = client.get("/usuarios", headers=admin).json()["items"]
    x = next(i for i in itens if i["email"] == "x@controle.local")
    assert len(x["pendencias"]) == 2


# ---------- v6: email editável + mapa geográfico ----------
def _mk_cli(client, h, nome, doc, **extra):
    r = client.post("/clientes/", json={"nome": nome, "documento": doc, **extra}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def test_editar_email_do_usuario(client, admin, make_user):
    uid, _ = make_user("antigo@t.com", [])
    a = client.patch(f"/usuarios/{uid}", json={"email": "  NOVO@Empresa.com "}, headers=admin)
    assert a.status_code == 200 and a.json()["email"] == "novo@empresa.com"
    assert client.patch(f"/usuarios/{uid}", json={"email": "admin@t.com"}, headers=admin).status_code == 409  # duplicado
    assert client.patch(f"/usuarios/{uid}", json={"email": "sem-arroba"}, headers=admin).status_code == 422
    log = client.get("/acesso/auditoria", headers=admin).json()
    assert any("antigo@t.com -> novo@empresa.com" in (x["detalhe"] or "") for x in log)


def test_email_alterado_mata_links_antigos_e_login_usa_o_novo(client, admin):
    r = client.post("/usuarios", json={"nome": "Bia Lima", "email": "bia@t.com", "is_admin": True}, headers=admin).json()
    link_velho = r["convite_link"]
    uid = r["usuario"]["id"]
    client.patch(f"/usuarios/{uid}", json={"email": "bia.lima@t.com"}, headers=admin)
    tok = link_velho.split("token=")[1]
    assert client.post("/auth/definir-senha", json={"token": tok, "password": "Senha1234"}).status_code == 400  # link do email antigo morreu
    novo = client.post(f"/usuarios/{uid}/reenviar-convite", headers=admin).json()["convite_link"].split("token=")[1]
    assert client.post("/auth/definir-senha", json={"token": novo, "password": "Senha1234"}).status_code == 200
    assert client.post("/auth/login", data={"username": "bia.lima@t.com", "password": "Senha1234"}).status_code == 200
    assert client.post("/auth/login", data={"username": "bia@t.com", "password": "Senha1234"}).status_code == 401


def test_coordenadas_do_cliente_validadas(client, admin):
    base = {"nome": "Cli Teste", "documento": "11222333000181"}
    assert client.post("/clientes/", json={**base, "latitude": -12.5}, headers=admin).status_code == 422       # só uma
    assert client.post("/clientes/", json={**base, "latitude": 95, "longitude": 0}, headers=admin).status_code == 422
    c = client.post("/clientes/", json={**base, "latitude": -12.5, "longitude": -38.9}, headers=admin)
    assert c.status_code == 201 and c.json()["latitude"] == -12.5
    cod = c.json()["codigo"]
    assert client.patch(f"/clientes/{cod}", json={"latitude": -1}, headers=admin).status_code == 422
    assert client.patch(f"/clientes/{cod}", json={"latitude": None, "longitude": None}, headers=admin).status_code == 200


def test_mapa_geo_cores_e_sem_localizacao(client, cenario, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "FABRICA_LAT", None)  # independe do .env de quem roda
    monkeypatch.setattr(get_settings(), "FABRICA_LNG", None)
    h = cenario["h"]
    _gerar(client, cenario)
    r = client.get("/despacho/geo", headers=h); assert r.status_code == 200
    geo = r.json()
    assert geo["fabrica"] is None
    todos = geo["clientes"] + geo["sem_localizacao"]
    assert len(todos) == 1 and todos[0]["situacao"] == "na_fabrica"  # cenário padrão: paletes aguardando
    assert todos[0]["contagem"].get("AGUARDANDO", 0) >= 1
    assert geo["sem_localizacao"] and not geo["clientes"]  # cliente do cenário não tem coordenada
    cod = todos[0]["codigo"]
    client.patch(f"/clientes/{cod}", json={"latitude": -12.25, "longitude": -38.95}, headers=h)
    g2 = client.get("/despacho/geo", headers=h).json()
    assert len(g2["clientes"]) == 1 and not g2["sem_localizacao"]
    from app.modules.despacho.service import situacao_do_cliente as sit
    assert sit({"ENTREGUE": 3}) == "entregue" and sit({"ENTREGUE": 1, "SEPARADO": 1}) == "na_fabrica"
    assert sit({"SEPARADO": 1, "EM_TRANSITO": 1}) == "em_rota" and sit({"EM_TRANSITO": 2, "RECUSADO": 1}) == "problema"


def test_geo_exige_permissao(client, make_user):
    _, h = make_user("semperm@t.com", ["clientes:ver"])
    assert client.get("/despacho/geo", headers=h).status_code == 403


def test_mapa_geo_mostra_fabrica_quando_configurada(client, cenario, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "FABRICA_LAT", -12.3)
    monkeypatch.setattr(get_settings(), "FABRICA_LNG", -38.9)
    f = client.get("/despacho/geo", headers=cenario["h"]).json()["fabrica"]
    assert f and f["latitude"] == -12.3
