"""Distinção por usuário e por PC: sessões, logout, preferências ("save") e minha atividade."""
import jwt

from app.core.config import get_settings
from tests.conftest import LEITOR, SENHA, login, mk_user


def _login_em(client, email, pc=None, ua="Mozilla/5.0 (Windows NT 10.0) Chrome/120.0 Safari/537.36"):
    data = {"username": email, "password": SENHA}
    if pc:
        data["client_id"] = pc
    r = client.post("/auth/login", data=data, headers={"User-Agent": ua})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# ---------------------------------------------------------------- sessões
def test_cada_login_e_uma_sessao_com_nome_do_pc(client):
    mk_user("ana@t.com", ["pedidos:ver"])
    h1 = _login_em(client, "ana@t.com", pc="PC Expedição 01")
    _login_em(client, "ana@t.com", ua="Mozilla/5.0 (Linux; Android 14) Chrome/120.0 Mobile Safari/537.36")
    sessoes = client.get("/auth/sessoes", headers=h1).json()
    assert len(sessoes) == 2
    nomes = {s["dispositivo"] for s in sessoes}
    assert nomes == {"PC Expedição 01", "Chrome no Android"}
    assert [s["atual"] for s in sessoes if s["dispositivo"] == "PC Expedição 01"] == [True]
    me = client.get("/auth/me", headers=h1).json()
    assert me["ultimo_login_em"] and me["sessao_id"]


def test_logout_derruba_so_este_pc(client):
    mk_user("bia@t.com", ["pedidos:ver"])
    pc1, pc2 = _login_em(client, "bia@t.com"), _login_em(client, "bia@t.com")
    assert client.post("/auth/logout", headers=pc1).status_code == 200
    assert client.get("/auth/me", headers=pc1).status_code == 401  # vale na hora, sem esperar expirar
    assert client.get("/auth/me", headers=pc2).status_code == 200


def test_encerrar_outras_e_encerrar_uma(client):
    mk_user("caio@t.com", ["pedidos:ver"])
    a, b, c = (_login_em(client, "caio@t.com") for _ in range(3))
    alvo = next(s for s in client.get("/auth/sessoes", headers=a).json() if not s["atual"])
    assert client.delete(f"/auth/sessoes/{alvo['id']}", headers=a).status_code == 200
    assert len(client.get("/auth/sessoes", headers=a).json()) == 2
    r = client.post("/auth/sessoes/encerrar-outras", headers=a)
    assert r.status_code == 200 and "1 sessão" in r.json()["message"]
    assert client.get("/auth/me", headers=a).status_code == 200
    assert client.get("/auth/me", headers=b).status_code == 401 and client.get("/auth/me", headers=c).status_code == 401


def test_nao_encerra_sessao_de_outro_usuario(client):
    mk_user("d1@t.com", ["pedidos:ver"]); mk_user("d2@t.com", ["pedidos:ver"])
    h1, h2 = login(client, "d1@t.com"), login(client, "d2@t.com")
    sid_outro = client.get("/auth/sessoes", headers=h2).json()[0]["id"]
    assert client.delete(f"/auth/sessoes/{sid_outro}", headers=h1).status_code == 404
    assert client.get("/auth/me", headers=h2).status_code == 200


def test_trocar_senha_derruba_os_outros_pcs(client):
    mk_user("edu@t.com", ["pedidos:ver"])
    este, outro = _login_em(client, "edu@t.com"), _login_em(client, "edu@t.com")
    r = client.post("/auth/alterar-senha", json={"senha_atual": SENHA, "nova_senha": "Nova-senha-2"}, headers=este)
    assert r.status_code == 200
    assert client.get("/auth/me", headers=este).status_code == 200
    assert client.get("/auth/me", headers=outro).status_code == 401


def test_token_antigo_sem_jti_nao_vale(client):
    uid = mk_user("fabi@t.com", ["pedidos:ver"])
    s = get_settings()
    velho = jwt.encode({"sub": str(uid), "exp": 9999999999}, s.SECRET_KEY, algorithm=s.ALGORITHM)
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {velho}"}).status_code == 401


def test_admin_derruba_sessoes_e_desativar_tambem(client, admin):
    uid = mk_user("gil@t.com", ["pedidos:ver"])
    h = login(client, "gil@t.com")
    r = client.post(f"/usuarios/{uid}/encerrar-sessoes", headers=admin)
    assert r.status_code == 200 and "1 sessão" in r.json()["message"]
    assert client.get("/auth/me", headers=h).status_code == 401
    h = login(client, "gil@t.com")
    client.patch(f"/usuarios/{uid}", json={"ativo": False}, headers=admin)
    assert client.get("/auth/me", headers=h).status_code == 401
    assert any(a["acao"] == "sessoes_encerradas" for a in client.get("/acesso/auditoria", headers=admin).json())


def test_lista_de_usuarios_mostra_ultimo_login(client, admin):
    mk_user("hugo@t.com", ["pedidos:ver"])
    login(client, "hugo@t.com")
    u = next(u for u in client.get("/usuarios", headers=admin).json()["items"] if u["email"] == "hugo@t.com")
    assert u["ultimo_login_em"] is not None


# ------------------------------------------------------- preferências ("save")
def test_preferencias_tem_padrao_e_seguem_o_usuario_em_qualquer_pc(client):
    mk_user("ivo@t.com", ["pedidos:ver"])
    pc1 = _login_em(client, "ivo@t.com")
    assert client.get("/auth/me/preferencias", headers=pc1).json() == {
        "tema": "sistema", "pagina_inicial": None, "itens_por_pagina": 20, "densidade": "confortavel",
        "dashboard_dias": 7, "som_alertas": True}
    r = client.patch("/auth/me/preferencias", json={"tema": "escuro", "pagina_inicial": "/pedidos"}, headers=pc1)
    assert r.status_code == 200 and r.json()["tema"] == "escuro" and r.json()["itens_por_pagina"] == 20
    # Outro PC, mesmo usuário: o "save" está no banco, não no navegador.
    pc2 = _login_em(client, "ivo@t.com", pc="Notebook")
    assert client.get("/auth/me", headers=pc2).json()["preferencias"]["tema"] == "escuro"


def test_preferencias_sao_por_usuario(client):
    mk_user("ju@t.com", ["pedidos:ver"]); mk_user("ka@t.com", ["pedidos:ver"])
    client.patch("/auth/me/preferencias", json={"tema": "escuro"}, headers=login(client, "ju@t.com"))
    assert client.get("/auth/me/preferencias", headers=login(client, "ka@t.com")).json()["tema"] == "sistema"


def test_preferencias_validam_tudo(client):
    mk_user("leo@t.com", ["pedidos:ver"])
    h = login(client, "leo@t.com")
    for ruim in ({"tema": "rosa"}, {"itens_por_pagina": 7}, {"campo_que_nao_existe": 1},
                 {"pagina_inicial": "https://golpe.com"}, {"pagina_inicial": "//golpe.com"}):
        assert client.patch("/auth/me/preferencias", json=ruim, headers=h).status_code == 422, ruim


def test_preferencia_invalida_salva_no_banco_volta_ao_padrao(client):
    """Se uma versão antiga salvou algo que hoje não vale, o login NÃO quebra."""
    from app.core.database import SessionLocal
    from app.modules.auth.models import User
    uid = mk_user("mia@t.com", ["pedidos:ver"])
    with SessionLocal() as db:
        u = db.get(User, uid)
        u.preferencias = {"tema": "neon", "itens_por_pagina": 50, "lixo": True}
        db.commit()
    p = client.get("/auth/me", headers=login(client, "mia@t.com")).json()["preferencias"]
    assert p["tema"] == "sistema" and p["itens_por_pagina"] == 50


# ------------------------------------------------------------ minha atividade
def test_minha_atividade_conta_so_as_minhas_bipagens(client, cenario):
    h = cenario["h"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 2500}, headers=h)
    for cod in ("45123-9981-001", "45123-9981-002"):
        assert client.post("/paletes/scan", json={"codigo": cod, "para": "SEPARADO"}, headers={**h, **LEITOR}).status_code == 200
    mk_user("nina@t.com", ["paletes:ver", "paletes:reabrir"])
    outro = login(client, "nina@t.com")
    client.post("/paletes/scan", json={"codigo": "45123-9981-001", "para": "AGUARDANDO"}, headers={**outro, **LEITOR})

    meu = client.get("/auth/me/atividade", params={"dias": 7}, headers=h).json()
    assert meu["total_bipagens"] == 2 and meu["por_status"] == {"SEPARADO": 2}
    assert len(meu["por_dia"]) == 7 and sum(d["bipagens"] for d in meu["por_dia"]) == 2
    assert {e["codigo"] for e in meu["eventos"]} == {"45123-9981-001", "45123-9981-002"}
    assert meu["eventos"][0]["dispositivo"] == "Coletor 01"
    dela = client.get("/auth/me/atividade", headers=outro).json()
    assert dela["total_bipagens"] == 1 and dela["por_status"] == {"AGUARDANDO": 1}
