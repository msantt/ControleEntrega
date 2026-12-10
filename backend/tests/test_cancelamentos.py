"""Cancelamentos de pedido, palete e NF (lote essencial 1).

Regra geral que estes testes provam: cancelar nunca apaga o rastro e
nunca deixa NF/palete órfão — pedido cancelado não fatura nem gera palete,
NF cancelada devolve o saldo, e toda baixa tem motivo registrado.
"""
from app.core.database import SessionLocal
from app.modules.pedidos.models import Pedido, PedidoStatus


def _bip(client, h, codigo, para, **extra):
    # Igual ao helper de test_api.py: bipagem exige o token do dispositivo.
    from tests.conftest import LEITOR
    return client.post("/paletes/scan", json={"codigo": codigo, "para": para, **extra}, headers={**h, **LEITOR})


def _novo_pedido(client, h, cli, mat, numero, quantidade=100):
    r = client.post("/pedidos/", json={
        "numero": numero, "cliente_codigo": cli,
        "itens": [{"material_codigo": mat, "quantidade": quantidade}]}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def _nova_nf(client, h, numero_nf, pedido_numero, quantidade=100):
    r = client.post("/faturamentos/", json={
        "numero_nf": numero_nf, "pedido_numero": pedido_numero,
        "quantidade": quantidade}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


# ---------- cancelamento de pedido ----------

def test_cancelar_pedido_sem_movimento(client, cenario):
    h = cenario["h"]
    _novo_pedido(client, h, cenario["cli"]["codigo"], cenario["mat"]["codigo"], "90001")
    r = client.post("/pedidos/90001/cancelar", headers=h)
    assert r.status_code == 200 and r.json()["status"] == "CANCELADO"
    # Cancelar de novo não faz sentido: já está cancelado.
    assert client.post("/pedidos/90001/cancelar", headers=h).status_code == 409


def test_cancelar_pedido_com_nf_ativa_da_409(client, cenario):
    # O pedido 45123 do cenário já tem a NF 9981 ativa.
    r = client.post("/pedidos/45123/cancelar", headers=cenario["h"])
    assert r.status_code == 409


def test_cancelar_pedido_so_libera_quando_nf_e_paletes_estao_cancelados(client, cenario):
    h = cenario["h"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 5000}, headers=h)
    # Palete ativo trava o cancelamento do pedido.
    assert client.post("/pedidos/45123/cancelar", headers=h).status_code == 409
    # Cancela o palete, mas a NF ainda está ativa — continua travado.
    assert _bip(client, h, "45123-9981-001", "CANCELADO", motivo="Pedido cancelado pelo cliente").status_code == 200
    assert client.post("/pedidos/45123/cancelar", headers=h).status_code == 409
    # Cancela a NF: agora não há mais nada ativo, e o pedido pode cancelar.
    assert client.post("/faturamentos/9981/cancelar", json={"motivo": "Pedido cancelado pelo cliente"}, headers=h).status_code == 200
    r = client.post("/pedidos/45123/cancelar", headers=h)
    assert r.status_code == 200 and r.json()["status"] == "CANCELADO"


def test_gerar_palete_em_pedido_cancelado_da_409(client, cenario):
    h = cenario["h"]
    _novo_pedido(client, h, cenario["cli"]["codigo"], cenario["mat"]["codigo"], "90002")
    _nova_nf(client, h, "9002", "90002")
    # Pela API, um pedido com NF ativa não pode ser cancelado — por isso o
    # estado é preparado direto no banco: o teste é sobre a trava do gerar,
    # não sobre o cancelar. Sem a trava, gerar paletes "ressuscitaria" o
    # pedido, porque o status dele é derivado dos paletes.
    with SessionLocal() as db:
        p = db.query(Pedido).filter_by(numero="90002").one()
        p.status = PedidoStatus.CANCELADO
        db.commit()
    r = client.post("/faturamentos/9002/paletes", json={"quantidade_por_palete": 100}, headers=h)
    assert r.status_code == 409


def test_gerar_palete_em_nf_cancelada_da_409(client, cenario):
    h = cenario["h"]
    _novo_pedido(client, h, cenario["cli"]["codigo"], cenario["mat"]["codigo"], "90003")
    _nova_nf(client, h, "9003", "90003")
    assert client.post("/faturamentos/9003/cancelar", json={"motivo": "NF emitida com erro"}, headers=h).status_code == 200
    r = client.post("/faturamentos/9003/paletes", json={"quantidade_por_palete": 100}, headers=h)
    assert r.status_code == 409


# ---------- cancelar / devolver palete ----------

def test_cancelar_palete_exige_motivo(client, cenario):
    h = cenario["h"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 5000}, headers=h)
    # Sem motivo e com motivo curto: 409, igual à recusa.
    assert _bip(client, h, "45123-9981-001", "CANCELADO").status_code == 409
    assert _bip(client, h, "45123-9981-001", "CANCELADO", motivo="ab").status_code == 409
    r = _bip(client, h, "45123-9981-001", "CANCELADO", motivo="Cliente desistiu do pedido")
    assert r.status_code == 200
    assert r.json()["status"] == "CANCELADO" and r.json()["motivo"] == "Cliente desistiu do pedido"


def test_devolver_herda_motivo_da_recusa_e_reabertura_preserva_entregador(client, cenario):
    h, ent = cenario["h"], cenario["ent"]["codigo"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 2500}, headers=h)  # 2 paletes
    a, b = "45123-9981-001", "45123-9981-002"

    # Palete A: recusa com motivo, devolução sem repetir o motivo — herda
    # o motivo da recusa, então a devolução nunca fica sem motivo.
    assert _bip(client, h, a, "SEPARADO").status_code == 200
    assert _bip(client, h, a, "CARREGADO", entregador_codigo=ent).status_code == 200
    assert _bip(client, h, a, "EM_TRANSITO").status_code == 200
    assert _bip(client, h, a, "RECUSADO", motivo="Cliente alegou medida errada").status_code == 200
    r = _bip(client, h, a, "DEVOLVIDO")
    assert r.status_code == 200 and r.json()["motivo"] == "Cliente alegou medida errada"
    # Ao voltar para AGUARDANDO o motivo é limpo: não vale para o novo ciclo.
    assert _bip(client, h, a, "AGUARDANDO").status_code == 200
    assert client.get(f"/paletes/{a}", headers=h).json()["motivo"] is None

    # Palete B: carrega e volta para SEPARADO. O evento da reabertura tem
    # que guardar quem era o entregador — antes deste fix ele ficava None,
    # porque o código zerava o entregador antes de criar o evento.
    assert _bip(client, h, b, "SEPARADO").status_code == 200
    assert _bip(client, h, b, "CARREGADO", entregador_codigo=ent).status_code == 200
    assert _bip(client, h, b, "SEPARADO").status_code == 200
    det = client.get(f"/paletes/{b}", headers=h).json()
    separados = [e for e in det["eventos"] if e["para_status"] == "SEPARADO"]
    assert separados[-1]["entregador_codigo"] == ent


# ---------- cancelar / excluir NF ----------

def test_cancelar_nf_com_palete_ativo_da_409(client, cenario):
    h = cenario["h"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 5000}, headers=h)
    r = client.post("/faturamentos/9981/cancelar", json={"motivo": "NF emitida com erro"}, headers=h)
    assert r.status_code == 409


def test_cancelar_nf_sem_palete_devolve_saldo(client, cenario):
    h = cenario["h"]
    r = client.post("/faturamentos/9981/cancelar", json={"motivo": "NF emitida com erro"}, headers=h)
    assert r.status_code == 200
    assert r.json()["status"] == "CANCELADA" and r.json()["motivo_cancelamento"] == "NF emitida com erro"
    # Cancelar de novo: já está cancelada.
    assert client.post("/faturamentos/9981/cancelar", json={"motivo": "de novo"}, headers=h).status_code == 409
    # O saldo voltou: dá para faturar os 5000 de novo numa NF nova.
    assert _nova_nf(client, h, "9982", "45123", quantidade=5000)["numero_nf"] == "9982"


def test_excluir_nf_com_palete_ativo_da_409_e_so_cancelados_libera(client, cenario):
    h = cenario["h"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 5000}, headers=h)
    assert client.delete("/faturamentos/9981", headers=h).status_code == 409
    # Cancela o único palete: agora a NF só tem palete cancelado e pode
    # ser excluída (os paletes cancelados saem junto com ela).
    assert _bip(client, h, "45123-9981-001", "CANCELADO", motivo="NF criada por engano").status_code == 200
    assert client.delete("/faturamentos/9981", headers=h).status_code == 200
    assert client.get("/faturamentos/9981", headers=h).status_code == 404
