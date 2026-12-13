import re
from datetime import timedelta

import pytest

from app.core.database import SessionLocal, utcnow
from app.core.email import outbox
from app.modules.acesso.guard import calcular_permissoes
from app.modules.auth.models import EmailToken
from tests.conftest import LEITOR, SENHA, login, mk_cargo, mk_user


def token_do_ultimo_email() -> str:
    return re.search(r"token=([\w-]+)", outbox[-1]["body"]).group(1)


def convidar(client, h, email="novo@t.com", cargo_id=None, **extra):
    return client.post("/usuarios", json={"nome": "Fulano de Tal", "email": email, "cargo_id": cargo_id, **extra}, headers=h)


# ---------- regra pura ----------
def test_calculo_de_permissoes():
    assert calcular_permissoes(False, {"a:b"}, set(), set()) == set()  # chave fora do catálogo é ignorada
    cargo = {"paletes:ver", "paletes:separar"}
    assert calcular_permissoes(False, cargo, {"clientes:ver"}, set()) == cargo | {"clientes:ver"}
    assert calcular_permissoes(False, cargo, set(), {"paletes:separar"}) == {"paletes:ver"}
    assert calcular_permissoes(False, cargo, {"paletes:separar"}, {"paletes:separar"}) == {"paletes:ver"}  # negar vence
    assert "usuarios:gerenciar" in calcular_permissoes(True, set(), set(), set())


# ---------- convite -> email -> senha -> login ----------
def test_convite_ponta_a_ponta(client, admin):
    cargo = mk_cargo("Aux", 1, ["paletes:ver", "despacho:ver"])
    r = convidar(client, admin, cargo_id=cargo)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["email_enviado"] is True and body["usuario"]["status"] == "pendente"
    assert body["convite_link"].startswith("http://front.test/definir-senha?token=")  # modo console (dev)
    assert len(outbox) == 1 and outbox[0]["to"] == "novo@t.com"
    token = token_do_ultimo_email()
    assert token in body["convite_link"]

    # antes de aceitar o convite não entra
    assert client.post("/auth/login", data={"username": "novo@t.com", "password": SENHA}).status_code == 401

    info = client.post("/auth/token/validar", json={"token": token})
    assert info.status_code == 200 and info.json()["email"] == "novo@t.com"

    assert client.post("/auth/definir-senha", json={"token": token, "password": "curta1"}).status_code == 422
    assert client.post("/auth/definir-senha", json={"token": token, "password": "somenteletras"}).status_code == 422
    assert client.post("/auth/definir-senha", json={"token": token, "password": SENHA}).status_code == 200

    h = login(client, "novo@t.com")  # agora entra: email verificado pelo próprio link
    me = client.get("/auth/me", headers=h).json()
    assert me["permissoes"] == ["despacho:ver", "paletes:ver"] and me["cargo"]["nome"] == "Aux" and me["is_admin"] is False
    lista = client.get("/usuarios?q=novo", headers=admin).json()
    assert lista["items"][0]["status"] == "ativo" and lista["items"][0]["email_verificado_em"]

    # link é de uso único
    assert client.post("/auth/definir-senha", json={"token": token, "password": "Outra-senha-9"}).status_code == 400
    assert client.post("/auth/token/validar", json={"token": token}).status_code == 400


def test_token_invalido_e_expirado(client, admin):
    assert client.post("/auth/token/validar", json={"token": "x" * 43}).status_code == 400
    convidar(client, admin, cargo_id=mk_cargo("Aux", 1, []))
    token = token_do_ultimo_email()
    with SessionLocal() as db:
        t = db.query(EmailToken).one()
        t.expira_em = utcnow() - timedelta(minutes=1)
        db.commit()
    assert client.post("/auth/definir-senha", json={"token": token, "password": SENHA}).status_code == 400


def test_token_nao_fica_em_texto_no_banco(client, admin):
    convidar(client, admin, cargo_id=mk_cargo("Aux", 1, []))
    token = token_do_ultimo_email()
    with SessionLocal() as db:
        assert db.query(EmailToken).one().token_hash != token and token not in db.query(EmailToken).one().token_hash


def test_reenviar_convite_invalida_o_anterior(client, admin):
    r = convidar(client, admin, cargo_id=mk_cargo("Aux", 1, []))
    uid, antigo = r.json()["usuario"]["id"], token_do_ultimo_email()
    r2 = client.post(f"/usuarios/{uid}/reenviar-convite", headers=admin)
    assert r2.status_code == 200 and len(outbox) == 2
    assert client.post("/auth/token/validar", json={"token": antigo}).status_code == 400
    assert client.post("/auth/definir-senha", json={"token": token_do_ultimo_email(), "password": SENHA}).status_code == 200
    assert client.post(f"/usuarios/{uid}/reenviar-convite", headers=admin).status_code == 409  # já ativou


def test_convite_email_duplicado_e_sem_cargo(client, admin):
    cargo = mk_cargo("Aux", 1, [])
    assert convidar(client, admin, cargo_id=cargo).status_code == 201
    assert convidar(client, admin, cargo_id=cargo).status_code == 409
    assert convidar(client, admin, email="b@t.com").status_code == 409  # sem cargo e sem ser admin
    assert convidar(client, admin, email="ruim").status_code == 422
    assert convidar(client, admin, email="adm@t.com", is_admin=True).status_code == 201  # admin dispensa cargo


# ---------- esqueci a senha ----------
def test_esqueci_senha(client):
    mk_user("ana@t.com", ["paletes:ver"])
    mk_user("pend@t.com", ["paletes:ver"], verificado=False)
    ok = client.post("/auth/esqueci-senha", json={"email": "naoexiste@t.com"})
    assert ok.status_code == 200 and not outbox  # mesma resposta, nada enviado
    assert client.post("/auth/esqueci-senha", json={"email": "pend@t.com"}).status_code == 200 and not outbox
    assert client.post("/auth/esqueci-senha", json={"email": "ana@t.com"}).json() == ok.json()
    assert len(outbox) == 1 and outbox[0]["to"] == "ana@t.com"
    assert client.post("/auth/definir-senha", json={"token": token_do_ultimo_email(), "password": "Nova-senha-77"}).status_code == 200
    assert client.post("/auth/login", data={"username": "ana@t.com", "password": SENHA}).status_code == 401
    login(client, "ana@t.com", "Nova-senha-77")


def test_alterar_propria_senha(client, make_user):
    _, h = make_user("bia@t.com", ["paletes:ver"])
    assert client.post("/auth/alterar-senha", json={"senha_atual": "errada1234", "nova_senha": "Nova-senha-77"}, headers=h).status_code == 400
    assert client.post("/auth/alterar-senha", json={"senha_atual": SENHA, "nova_senha": "Nova-senha-77"}, headers=h).status_code == 200
    login(client, "bia@t.com", "Nova-senha-77")


def test_bloqueio_apos_tentativas_erradas(client):
    mk_user("carlos@t.com", ["paletes:ver"])
    for _ in range(5):
        assert client.post("/auth/login", data={"username": "carlos@t.com", "password": "errada123"}).status_code == 401
    # a partir daqui nem a senha CERTA entra (janela de bloqueio)
    assert client.post("/auth/login", data={"username": "carlos@t.com", "password": SENHA}).status_code == 429


def test_login_nao_revela_se_email_existe(client):
    mk_user("x@t.com", [])
    a = client.post("/auth/login", data={"username": "x@t.com", "password": "errada123"})
    b = client.post("/auth/login", data={"username": "nao@t.com", "password": "errada123"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


# ---------- permissões valem na hora ----------
def test_excecao_individual_conceder_e_negar_vale_na_hora(client, admin, make_user):
    uid, h = make_user("dani@t.com", ["paletes:ver", "despacho:ver"])
    assert client.get("/clientes/", headers=h).status_code == 403
    r = client.put(f"/usuarios/{uid}/permissoes", json={"concedidas": ["clientes:ver"], "negadas": []}, headers=admin)
    assert r.status_code == 200 and "clientes:ver" in r.json()["efetivas"]
    assert client.get("/clientes/", headers=h).status_code == 200  # MESMO token, efeito imediato
    client.put(f"/usuarios/{uid}/permissoes", json={"concedidas": [], "negadas": ["paletes:ver"]}, headers=admin)
    assert client.get("/paletes/", headers=h).status_code == 403   # negado mesmo o cargo dando
    assert client.get("/clientes/", headers=h).status_code == 403  # a concessão anterior foi substituída


def test_desativar_derruba_a_sessao_na_hora(client, admin, make_user):
    uid, h = make_user("edu@t.com", ["despacho:ver"])
    assert client.get("/despacho/resumo", headers=h).status_code == 200
    client.patch(f"/usuarios/{uid}", json={"ativo": False}, headers=admin)
    assert client.get("/despacho/resumo", headers=h).status_code == 401
    assert client.post("/auth/login", data={"username": "edu@t.com", "password": SENHA}).status_code == 401


def test_editar_permissoes_do_cargo_afeta_quem_tem_o_cargo(client, admin, make_user):
    cid = mk_cargo("Cargo X", 1, ["despacho:ver"])
    uid, h = make_user("flavia@t.com", cargo_id=cid)
    assert client.get("/paletes/", headers=h).status_code == 403
    r = client.put(f"/cargos/{cid}/permissoes", json={"permissoes": ["despacho:ver", "paletes:ver"]}, headers=admin)
    assert r.status_code == 200 and r.json()["permissoes"] == ["despacho:ver", "paletes:ver"] and r.json()["qtd_usuarios"] == 1
    assert client.get("/paletes/", headers=h).status_code == 200
    client.patch(f"/cargos/{cid}", json={"ativo": False}, headers=admin)  # cargo inativo = sem permissões do cargo
    assert client.get("/paletes/", headers=h).status_code == 403


def test_permissao_desconhecida_rejeitada(client, admin):
    cid = mk_cargo("Cargo X", 1, [])
    assert client.put(f"/cargos/{cid}/permissoes", json={"permissoes": ["inventada:tudo"]}, headers=admin).status_code == 422


def test_sem_permissao_de_acesso_nao_ve_usuarios(client, operador):
    assert client.get("/usuarios", headers=operador).status_code == 403
    assert client.get("/acesso/catalogo", headers=operador).status_code == 403
    assert client.get("/cargos", headers=operador).status_code == 403


# ---------- nível de responsabilidade ----------
def test_nivel_minimo_para_acoes_destrutivas(client, cenario, make_user):
    h = cenario["h"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 2500}, headers=h)
    _, n2 = make_user("n2@t.com", ["paletes:cancelar", "paletes:ver", "nf:excluir", "pedidos:ver"], nivel=2)
    _, n3 = make_user("n3@t.com", ["paletes:cancelar", "paletes:ver"], nivel=3)
    r = client.post("/paletes/scan", json={"codigo": "45123-9981-001", "para": "CANCELADO", "motivo": "Etiqueta danificada"}, headers={**n2, **LEITOR})
    assert r.status_code == 403 and "nível 3" in r.json()["detail"]
    assert client.delete("/faturamentos/9981", headers=n2).status_code == 403
    assert client.post("/paletes/scan", json={"codigo": "45123-9981-001", "para": "CANCELADO", "motivo": "Etiqueta danificada"}, headers={**n3, **LEITOR}).status_code == 200


def test_proximos_so_mostra_o_que_o_usuario_pode(client, cenario, motorista):
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 5000}, headers=cenario["h"])
    p = client.get("/paletes/45123-9981-001", headers=motorista).json()
    assert p["proximos"] == []  # AGUARDANDO -> SEPARADO/CANCELADO: nada disso é permitido ao motorista


# ---------- travas de segurança ----------
def test_ultimo_admin_nao_some(client, admin):
    me = client.get("/auth/me", headers=admin).json()["id"]
    assert client.patch(f"/usuarios/{me}", json={"ativo": False}, headers=admin).status_code == 409
    assert client.patch(f"/usuarios/{me}", json={"is_admin": False}, headers=admin).status_code == 409
    mk_user("adm2@t.com", is_admin=True)
    assert client.patch(f"/usuarios/{me}", json={"is_admin": False}, headers=admin).status_code == 200  # agora há outro


def test_anti_escalada_de_privilegio(client, admin, make_user):
    gerente_id, g = make_user("gerente@t.com", ["usuarios:gerenciar", "paletes:ver", "despacho:ver"], nivel=3)
    cargo_baixo = mk_cargo("Baixo", 1, ["paletes:ver"])
    cargo_poderoso = mk_cargo("Poderoso", 1, ["paletes:ver", "clientes:editar"])
    cargo_nivel4 = mk_cargo("Nivel4", 4, ["paletes:ver"])
    alvo_id, _ = make_user("alvo@t.com", cargo_id=cargo_baixo)

    assert convidar(client, g, "a@t.com", cargo_id=cargo_poderoso).status_code == 403   # cargo com perm que ele não tem
    assert convidar(client, g, "b@t.com", cargo_id=cargo_nivel4).status_code == 403     # nível acima do dele
    assert convidar(client, g, "c@t.com", is_admin=True).status_code == 403             # criar admin
    assert convidar(client, g, "d@t.com", cargo_id=cargo_baixo).status_code == 201      # dentro do que ele pode
    assert client.put(f"/usuarios/{alvo_id}/permissoes", json={"concedidas": ["clientes:editar"]}, headers=g).status_code == 403
    assert client.put(f"/usuarios/{alvo_id}/permissoes", json={"concedidas": ["paletes:ver"]}, headers=g).status_code == 200
    assert client.put(f"/usuarios/{gerente_id}/permissoes", json={"concedidas": ["paletes:ver"]}, headers=g).status_code == 403  # a si mesmo
    adm_id = client.get("/auth/me", headers=admin).json()["id"]
    assert client.patch(f"/usuarios/{adm_id}", json={"nome": "Hack Er"}, headers=g).status_code == 403  # mexer em admin
    assert client.patch(f"/usuarios/{alvo_id}", json={"is_admin": True}, headers=g).status_code == 403


def test_nao_exclui_cargo_ou_setor_em_uso(client, admin, make_user):
    cid = mk_cargo("Em uso", 1, [])
    make_user("u@t.com", cargo_id=cid)
    assert client.delete(f"/cargos/{cid}", headers=admin).status_code == 409
    setor_id = client.get("/setores", headers=admin).json()[0]["id"]
    assert client.delete(f"/setores/{setor_id}", headers=admin).status_code == 409


def test_crud_setor_e_cargo(client, admin):
    s = client.post("/setores", json={"nome": "Qualidade"}, headers=admin)
    assert s.status_code == 201 and client.post("/setores", json={"nome": "qualidade"}, headers=admin).status_code == 409
    c = client.post("/cargos", json={"nome": "Inspetor", "setor_id": s.json()["id"], "nivel": 2}, headers=admin)
    assert c.status_code == 201 and c.json()["setor"]["nome"] == "Qualidade" and c.json()["permissoes"] == []
    assert client.post("/cargos", json={"nome": "Inspetor", "setor_id": s.json()["id"], "nivel": 2}, headers=admin).status_code == 409
    assert client.post("/cargos", json={"nome": "X", "setor_id": s.json()["id"], "nivel": 9}, headers=admin).status_code == 422
    assert client.delete(f"/cargos/{c.json()['id']}", headers=admin).status_code == 200


def test_auditoria_registra_mudancas_de_acesso(client, admin):
    r = convidar(client, admin, cargo_id=mk_cargo("Aux", 1, []))
    uid = r.json()["usuario"]["id"]
    client.put(f"/usuarios/{uid}/permissoes", json={"concedidas": ["paletes:ver"]}, headers=admin)
    acoes = [a["acao"] for a in client.get("/auditoria".replace("/auditoria", "/acesso/auditoria"), headers=admin).json()]
    assert "usuario_convidado" in acoes and "usuario_permissoes" in acoes
    assert all(a["ator"] for a in client.get("/acesso/auditoria", headers=admin).json())


def test_ws_exige_permissao_de_despacho(client, make_user):
    from starlette.websockets import WebSocketDisconnect
    _, h = make_user("semdespacho@t.com", ["paletes:ver"])
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/despacho/ws?token={h['Authorization'].split()[1]}") as ws:
            ws.receive_json()
