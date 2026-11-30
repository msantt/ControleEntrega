import pytest


# ---------- auth / permissões ----------
def test_login_errado(client, admin):
    r = client.post("/auth/login", data={"username": "admin@t.com", "password": "errada"})
    assert r.status_code == 401


def test_rotas_exigem_login(client):
    assert client.get("/clientes/").status_code == 401  # antes qualquer um lia CPFs sem login
    assert client.get("/despacho/mapa").status_code == 401


def test_entregador_nao_cadastra(client, motorista):
    r = client.post("/materiais/", json={"nome": "X1"}, headers=motorista)
    assert r.status_code == 403


# ---------- cadastros ----------
def test_cliente_crud_e_duplicidade(client, operador):
    r = client.post("/clientes/", json={"nome": "Alfa", "documento": "11.222.333/0001-81"}, headers=operador)
    assert r.status_code == 201 and r.json()["codigo"] == "CLI0001" and r.json()["documento"] == "11222333000181"
    assert client.post("/clientes/", json={"nome": "Outro", "documento": "11222333000181"}, headers=operador).status_code == 409
    assert client.post("/clientes/", json={"nome": "Ruim", "documento": "123"}, headers=operador).status_code == 422
    assert client.patch("/clientes/CLI0001", json={"cidade": "Salvador"}, headers=operador).json()["cidade"] == "Salvador"
    lst = client.get("/clientes/?q=alf", headers=operador).json()
    assert lst["total"] == 1
    assert client.delete("/clientes/CLI0001", headers=operador).status_code == 200
    assert client.get("/clientes/CLI0001", headers=operador).status_code == 404


def test_nao_exclui_cliente_com_pedido(client, cenario):
    r = client.delete(f"/clientes/{cenario['cli']['codigo']}", headers=cenario["h"])
    assert r.status_code == 409


# ---------- pedido / faturamento ----------
def test_pedido_numero_com_hifen_rejeitado(client, cenario):
    r = client.post("/pedidos/", json={"numero": "45-1", "cliente_codigo": cenario["cli"]["codigo"],
                                       "itens": [{"material_codigo": cenario["mat"]["codigo"], "quantidade": 1}]},
                    headers=cenario["h"])
    assert r.status_code == 422


def test_faturamento_nao_excede_saldo(client, cenario):
    r = client.post("/faturamentos/", json={"numero_nf": "9982", "pedido_numero": "45123", "quantidade": 1}, headers=cenario["h"])
    assert r.status_code == 409 and "saldo" in r.json()["detail"]


# ---------- paletes: identificação + quantidade do palete atual ----------
def test_gerar_paletes_e_resumo(client, cenario):
    h = cenario["h"]
    r = client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 1200}, headers=h)
    assert r.status_code == 201
    ps = r.json()
    assert [p["codigo"] for p in ps] == [f"45123-9981-00{i}" for i in range(1, 6)]
    assert [p["quantidade"] for p in ps] == [1200, 1200, 1200, 1200, 200]
    assert all(p["total_paletes"] == 5 for p in ps)

    res = client.get("/faturamentos/9981/resumo", headers=h).json()
    assert res["faturado"] == 5000 and res["paletizado"] == 5000 and res["a_paletizar"] == 0
    assert res["palete_atual"]["codigo"] == "45123-9981-001" and res["palete_atual"]["posicao"] == "1/5"
    # gerar de novo não duplica
    assert client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 1200}, headers=h).status_code == 409


def _bip(client, h, codigo, para, **extra):
    from tests.conftest import LEITOR
    return client.post("/paletes/scan", json={"codigo": codigo, "para": para, **extra}, headers={**h, **LEITOR})


def test_fluxo_completo_com_recusa(client, cenario):
    h, ent = cenario["h"], cenario["ent"]["codigo"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 2500}, headers=h)  # 2 paletes
    a, b = "45123-9981-001", "45123-9981-002"

    assert _bip(client, h, a, "ENTREGUE").status_code == 409          # não pula etapa
    assert _bip(client, h, a, "SEPARADO").status_code == 200
    assert _bip(client, h, a, "SEPARADO").status_code == 409          # bipou duas vezes
    assert _bip(client, h, a, "CARREGADO").status_code == 409         # sem entregador
    assert _bip(client, h, a, "CARREGADO", entregador_codigo="ENT9999").status_code == 404
    r = _bip(client, h, a, "CARREGADO", entregador_codigo=ent)
    assert r.status_code == 200 and r.json()["entregador_codigo"] == ent
    assert client.get("/pedidos/45123", headers=h).json()["status"] == "EM_TRANSITO"  # carregado já conta como em trânsito
    assert _bip(client, h, a, "EM_TRANSITO").status_code == 200
    assert client.get("/pedidos/45123", headers=h).json()["status"] == "EM_TRANSITO"

    assert _bip(client, h, a, "RECUSADO").status_code == 409          # recusa exige motivo
    r = _bip(client, h, a, "RECUSADO", motivo="Cliente alegou medida errada")
    assert r.status_code == 200 and r.json()["motivo"] == "Cliente alegou medida errada"
    assert client.get("/pedidos/45123", headers=h).json()["status"] == "COM_RECUSA"
    assert _bip(client, h, a, "DEVOLVIDO").status_code == 200

    # segundo palete segue o caminho feliz
    for para, extra in [("SEPARADO", {}), ("CARREGADO", {"entregador_codigo": ent}), ("EM_TRANSITO", {}), ("ENTREGUE", {})]:
        assert _bip(client, h, b, para, **extra).status_code == 200, para

    det = client.get(f"/paletes/{a}", headers=h).json()
    assert [e["para_status"] for e in det["eventos"]] == ["AGUARDANDO", "SEPARADO", "CARREGADO", "EM_TRANSITO", "RECUSADO", "DEVOLVIDO"]

    # mapa de despacho reflete tudo
    mapa = {c["status"]: c for c in client.get("/despacho/mapa", headers=h).json()["colunas"]}
    assert mapa["DEVOLVIDO"]["total"] == 1 and mapa["ENTREGUE"]["quantidade"] == 2500
    resumo = client.get("/despacho/resumo", headers=h).json()
    assert resumo["total_paletes"] == 2 and resumo["serie"][-1]["entregues"] == 1 and resumo["serie"][-1]["recusados"] == 1
    assert client.get("/despacho/eventos", headers=h).json()[0]["codigo"] == b


def test_codigo_lido_em_minusculo_e_com_espaco(client, cenario):
    h = cenario["h"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 5000}, headers=h)
    assert _bip(client, h, "  45123-9981-001\n", "SEPARADO").status_code == 200  # leitor USB manda \n


def test_entregador_so_bipa_campo(client, cenario, motorista):
    h = cenario["h"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 5000}, headers=h)
    assert _bip(client, motorista, "45123-9981-001", "SEPARADO").status_code == 403
    _bip(client, h, "45123-9981-001", "SEPARADO")
    _bip(client, h, "45123-9981-001", "CARREGADO", entregador_codigo=cenario["ent"]["codigo"])
    assert _bip(client, motorista, "45123-9981-001", "EM_TRANSITO").status_code == 200
    assert _bip(client, motorista, "45123-9981-001", "ENTREGUE").status_code == 200
    assert client.get("/pedidos/45123", headers=h).json()["status"] == "ENTREGUE"


def test_palete_inexistente(client, cenario):
    assert _bip(client, cenario["h"], "NAO-EXISTE-001", "SEPARADO").status_code == 404


def test_websocket_recebe_bipada(client, cenario):
    h = cenario["h"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 5000}, headers=h)
    token = h["Authorization"].split()[1]
    with client.websocket_connect(f"/despacho/ws?token={token}") as ws:
        assert _bip(client, h, "45123-9981-001", "SEPARADO").status_code == 200
        ev = ws.receive_json()
    assert ev["tipo"] == "palete.status" and ev["codigo"] == "45123-9981-001" and ev["para"] == "SEPARADO"


def test_websocket_sem_token_fecha(client):
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/despacho/ws?token=lixo") as ws:
            ws.receive_json()


def test_bipada_simultanea_so_uma_vence(client, cenario):
    """Duas estações bipam o MESMO palete ao mesmo tempo: a trava de linha (FOR UPDATE) garante 1x 200 e 1x 409."""
    from concurrent.futures import ThreadPoolExecutor
    h = cenario["h"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 5000}, headers=h)
    for _ in range(5):  # repete para dar chance real de corrida
        codigo = "45123-9981-001"
        with ThreadPoolExecutor(2) as ex:
            rs = list(ex.map(lambda _: _bip(client, h, codigo, "SEPARADO").status_code, range(2)))
        assert sorted(rs) == [200, 409], rs
        _bip(client, h, codigo, "AGUARDANDO")  # volta para repetir
