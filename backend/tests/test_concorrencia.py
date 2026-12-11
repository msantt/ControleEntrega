"""Corridas (concorrência) achadas no teste de estresse (backend/estresse/).

Cada teste dispara duas ou mais requisições NO MESMO INSTANTE, em threads,
com uma "barreira de largada" (threading.Barrier): ninguém sai antes de
todos estarem prontos — como dois operadores apertando o botão juntos.

Corrida não é determinística: sem a correção, estes testes falham na
maioria das rodadas, não em todas. Por isso cada um repete várias vezes.
Se um deles começar a falhar "às vezes", NÃO é teste instável: é a trava
que alguém mexeu (ver PedidoRepository.get_for_update).
"""
import threading
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import LEITOR

RODADAS = 8


def _juntos(*chamadas):
    """Roda as chamadas em paralelo, largando todas ao mesmo tempo."""
    barreira = threading.Barrier(len(chamadas))

    def correr(fn):
        barreira.wait()
        return fn()

    with ThreadPoolExecutor(len(chamadas)) as ex:
        return [f.result() for f in [ex.submit(correr, fn) for fn in chamadas]]


def _post(url, h, **kw):
    # Um TestClient por thread: cada requisição com o seu próprio event loop
    # e a sua própria sessão de banco, como dois PCs diferentes.
    return lambda: TestClient(app).post(url, headers=h, **kw)


def _pedido(client, h, cenario, numero, qtd):
    r = client.post("/pedidos/", headers=h, json={
        "numero": numero, "cliente_codigo": cenario["cli"]["codigo"],
        "itens": [{"material_codigo": cenario["mat"]["codigo"], "quantidade": qtd}]})
    assert r.status_code == 201, r.text


def _nf(client, h, pedido, nf, qtd):
    r = client.post("/faturamentos/", headers=h, json={"numero_nf": nf, "pedido_numero": pedido, "quantidade": qtd})
    assert r.status_code == 201, r.text


def test_entregas_simultaneas_fecham_o_pedido(client, cenario):
    """Os 2 últimos paletes entregues juntos -> pedido ENTREGUE.
    Bug: cada transação via o outro palete 'em trânsito' e o pedido ficava
    preso em ENTREGA_PARCIAL (12 de 15 no estresse)."""
    h, leitor = cenario["h"], {**cenario["h"], **LEITOR}
    for i in range(RODADAS):
        num = f"C{i}"
        _pedido(client, h, cenario, num, 20)
        _nf(client, h, num, f"N{i}", 20)
        codigos = [p["codigo"] for p in client.post(f"/faturamentos/N{i}/paletes", headers=h,
                                                    json={"quantidade_por_palete": 10}).json()]
        for c in codigos:
            for st in ("SEPARADO", "CARREGADO", "EM_TRANSITO"):
                corpo = {"codigo": c, "para": st, "entregador_codigo": cenario["ent"]["codigo"]}
                assert client.post("/paletes/scan", headers=leitor, json=corpo).status_code == 200
        r = _juntos(*(_post("/paletes/scan", leitor, json={"codigo": c, "para": "ENTREGUE"}) for c in codigos))
        assert [x.status_code for x in r] == [200, 200]
        assert client.get(f"/pedidos/{num}", headers=h).json()["status"] == "ENTREGUE", f"rodada {i}"


def test_cancelar_pedido_e_emitir_nf_ao_mesmo_tempo(client, cenario):
    """Nunca pode sobrar pedido CANCELADO com NF ativa.
    Bug: a NF lia o pedido ANTES da trava e não relia depois (14 de 25)."""
    h = cenario["h"]
    for i in range(RODADAS):
        num = f"X{i}"
        _pedido(client, h, cenario, num, 100)
        r_cancel, r_nf = _juntos(
            _post(f"/pedidos/{num}/cancelar", h),
            _post("/faturamentos/", h, json={"numero_nf": f"Y{i}", "pedido_numero": num, "quantidade": 100}))
        assert r_cancel.status_code < 500 and r_nf.status_code < 500
        status = client.get(f"/pedidos/{num}", headers=h).json()["status"]
        assert not (status == "CANCELADO" and r_nf.status_code == 201), f"rodada {i}: pedido cancelado com NF valendo"
        # exatamente um dos dois venceu
        assert (r_cancel.status_code == 200) != (r_nf.status_code == 201)


def test_cancelar_nf_e_gerar_paletes_ao_mesmo_tempo(client, cenario):
    """Nunca pode sobrar NF CANCELADA com palete ativo.
    Bug: cancelar a NF não travava nada (29 de 30)."""
    h = cenario["h"]
    for i in range(RODADAS):
        num = f"G{i}"
        _pedido(client, h, cenario, num, 100)
        _nf(client, h, num, f"H{i}", 100)
        r_c, r_g = _juntos(
            _post(f"/faturamentos/H{i}/cancelar", h, json={"motivo": "Corrida de teste"}),
            _post(f"/faturamentos/H{i}/paletes", h, json={"quantidade_por_palete": 10}))
        assert r_c.status_code < 500 and r_g.status_code < 500
        st = client.get(f"/faturamentos/H{i}", headers=h).json()["status"]
        ativos = [p for p in client.get(f"/faturamentos/H{i}/paletes", headers=h).json() if p["status"] != "CANCELADO"]
        assert not (st == "CANCELADA" and ativos), f"rodada {i}: NF cancelada com {len(ativos)} paletes ativos"


def test_mesmo_palete_bipado_por_varios_coletores(client, cenario):
    """10 bipadas simultâneas do mesmo palete: 1 passa, 9 levam 409, 1 evento no histórico."""
    h, leitor = cenario["h"], {**cenario["h"], **LEITOR}
    codigo = client.post("/faturamentos/9981/paletes", headers=h, json={"quantidade_por_palete": 5000}).json()[0]["codigo"]
    r = _juntos(*(_post("/paletes/scan", leitor, json={"codigo": codigo, "para": "SEPARADO"}) for _ in range(10)))
    assert sorted(x.status_code for x in r) == [200] + [409] * 9
    eventos = client.get(f"/paletes/{codigo}", headers=h).json()["eventos"]
    assert sum(e["para_status"] == "SEPARADO" for e in eventos) == 1
