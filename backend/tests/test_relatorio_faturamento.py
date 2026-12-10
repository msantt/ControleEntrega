"""Relatório de faturamento (lote 2).

O que estes testes provam: o relatório filtra por período e por status,
o CSV tem os mesmos campos do JSON, os totais são a soma das linhas, e a
NF cancelada aparece como CANCELADA com valor zerado — sem sumir do
relatório e sem inflar o valor faturado.
"""

from datetime import date


def _novo_pedido(client, h, cli, mat, numero, quantidade=100):
    r = client.post("/pedidos/", json={
        "numero": numero, "cliente_codigo": cli,
        "itens": [{"material_codigo": mat, "quantidade": quantidade}]}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def _nova_nf(client, h, numero_nf, pedido_numero, quantidade=100, valor=None, emitido_em=None):
    body = {"numero_nf": numero_nf, "pedido_numero": pedido_numero, "quantidade": quantidade}
    if valor is not None:
        body["valor"] = valor
    if emitido_em is not None:
        body["emitido_em"] = emitido_em
    r = client.post("/faturamentos/", json=body, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def _bip(client, h, codigo, para, **extra):
    from tests.conftest import LEITOR
    return client.post("/paletes/scan", json={"codigo": codigo, "para": para, **extra}, headers={**h, **LEITOR})


def _relatorio(client, h, **params):
    r = client.get("/relatorios/faturamento", params=params, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def test_relatorio_json_filtra_por_periodo_e_por_status(client, cenario):
    h = cenario["h"]
    hoje = date.today().isoformat()
    _novo_pedido(client, h, cenario["cli"]["codigo"], cenario["mat"]["codigo"], "90001")
    _nova_nf(client, h, "9001", "90001", valor=100.00, emitido_em="2026-01-15")

    # Só janeiro: entra a NF 9001, não a 9981 (emitida hoje).
    jan = _relatorio(client, h, de="2026-01-01", ate="2026-01-31")
    assert [l["nf"] for l in jan["linhas"]] == ["9001"]
    assert jan["totais"]["quantidade_nfs"] == 1 and jan["totais"]["valor_total"] == 100.0

    # Só hoje: entra a 9981, não a 9001.
    hj = _relatorio(client, h, de=hoje, ate=hoje)
    assert [l["nf"] for l in hj["linhas"]] == ["9981"]

    # Nenhuma cancelada ainda.
    assert _relatorio(client, h, status="CANCELADA")["linhas"] == []

    # Cancela a 9001: ela passa a aparecer no filtro de canceladas...
    assert client.post("/faturamentos/9001/cancelar",
                       json={"motivo": "NF emitida com erro"}, headers=h).status_code == 200
    canc = _relatorio(client, h, status="CANCELADA")
    assert [l["nf"] for l in canc["linhas"]] == ["9001"]
    assert canc["linhas"][0]["status"] == "CANCELADA"
    # ...e some do filtro de ativas.
    assert [l["nf"] for l in _relatorio(client, h, status="ATIVA")["linhas"]] == ["9981"]


def test_relatorio_csv_tem_cabecalho_linhas_e_totais(client, cenario):
    h = cenario["h"]
    _novo_pedido(client, h, cenario["cli"]["codigo"], cenario["mat"]["codigo"], "90001")
    _nova_nf(client, h, "9001", "90001", valor=250.50, emitido_em="2026-01-15")

    r = client.get("/relatorios/faturamento", params={"formato": "csv"}, headers=h)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/csv")
    linhas = r.text.splitlines()
    # Cabeçalho com os mesmos campos do JSON, na mesma ordem.
    assert linhas[0] == ("nf,pedido,cliente_codigo,cliente_nome,emitido_em,faturado,paletizado,"
                          "entregue,recusado,valor,valor_original,status,grupo,quantidade_nfs")
    # Uma linha por NF (a 9981 do cenário não tem valor; a 9001 tem 250.50).
    assert any(l.startswith("9981,45123,") for l in linhas)
    assert any(l.startswith("9001,90001,") and ",250.50," in l for l in linhas)
    # Totais no rodapé, como comentário (não como linha de NF).
    assert any(l.startswith("# TOTAIS:") and "quantidade_nfs=2" in l and "valor_total=250.50" in l
               for l in linhas)


def test_relatorio_totais_batem_com_entregues_e_recusados(client, cenario):
    h, ent = cenario["h"], cenario["ent"]["codigo"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 2500}, headers=h)  # 2 paletes
    a, b = "45123-9981-001", "45123-9981-002"
    for para, extra in [("SEPARADO", {}), ("CARREGADO", {"entregador_codigo": ent}),
                        ("EM_TRANSITO", {}), ("ENTREGUE", {})]:
        assert _bip(client, h, a, para, **extra).status_code == 200, para
    for para, extra in [("SEPARADO", {}), ("CARREGADO", {"entregador_codigo": ent}),
                        ("EM_TRANSITO", {}), ("RECUSADO", {"motivo": "Cliente alegou medida errada"})]:
        assert _bip(client, h, b, para, **extra).status_code == 200, para

    rel = _relatorio(client, h)
    assert len(rel["linhas"]) == 1
    linha = rel["linhas"][0]
    assert linha["faturado"] == 5000 and linha["paletizado"] == 5000
    assert linha["entregue"] == 2500 and linha["recusado"] == 2500
    # Totais são a soma das linhas — conferir os dois lados.
    assert rel["totais"]["quantidade_nfs"] == 1
    assert rel["totais"]["entregues"] == 2500 and rel["totais"]["recusados"] == 2500
    assert rel["totais"]["canceladas"] == 0


def test_relatorio_nf_cancelada_aparece_zerada_e_nao_conta_no_valor(client, cenario):
    h = cenario["h"]
    _novo_pedido(client, h, cenario["cli"]["codigo"], cenario["mat"]["codigo"], "90002")
    _nova_nf(client, h, "9002", "90002", valor=400.00)
    assert client.post("/faturamentos/9002/cancelar",
                       json={"motivo": "NF emitida com erro"}, headers=h).status_code == 200

    rel = _relatorio(client, h)
    cancelada = [l for l in rel["linhas"] if l["nf"] == "9002"]
    assert len(cancelada) == 1
    # Aparece, mas zerada: o estorno não é faturamento.
    assert cancelada[0]["status"] == "CANCELADA"
    assert cancelada[0]["valor"] == 0 and cancelada[0]["faturado"] == 0
    # O valor original não se perde: fica guardado para auditoria.
    assert cancelada[0]["valor_original"] == 400.0
    # Totais: 2 NFs no relatório, 1 cancelada, valor total 0 (a 9981 do
    # cenário não tem valor e a 9002 foi estornada).
    assert rel["totais"]["quantidade_nfs"] == 2
    assert rel["totais"]["canceladas"] == 1
    assert rel["totais"]["valor_total"] == 0


def test_relatorio_agrupa_por_cliente_e_por_dia(client, cenario):
    h = cenario["h"]
    _novo_pedido(client, h, cenario["cli"]["codigo"], cenario["mat"]["codigo"], "90001")
    _nova_nf(client, h, "9001", "90001", valor=100.00, emitido_em="2026-01-15")

    por_cliente = _relatorio(client, h, agrupar="cliente")
    assert len(por_cliente["linhas"]) == 1  # mesmo cliente nas duas NFs
    linha = por_cliente["linhas"][0]
    assert linha["grupo"] == cenario["cli"]["codigo"] and linha["quantidade_nfs"] == 2
    assert linha["nf"] is None and linha["status"] is None  # agregado não tem "a NF"
    assert linha["valor"] == 100.0
    # Agrupar não muda os totais.
    assert por_cliente["totais"]["quantidade_nfs"] == 2

    por_dia = _relatorio(client, h, agrupar="dia")
    assert len(por_dia["linhas"]) == 2  # 2026-01-15 e hoje
    assert {l["grupo"] for l in por_dia["linhas"]} == {"2026-01-15", date.today().isoformat()}
    assert all(l["quantidade_nfs"] == 1 for l in por_dia["linhas"])
    assert por_dia["totais"]["quantidade_nfs"] == 2


def test_relatorio_exige_login_e_permissao_de_leitura(client, cenario, motorista):
    assert client.get("/relatorios/faturamento").status_code == 401
    # Motorista bipa, mas não tem `pedidos:ver` — igual a /faturamentos/.
    assert client.get("/relatorios/faturamento", headers=motorista).status_code == 403


def test_relatorio_periodo_invertido_da_400(client, cenario):
    h = cenario["h"]
    r = client.get("/relatorios/faturamento",
                   params={"de": "2026-02-01", "ate": "2026-01-01"}, headers=h)
    assert r.status_code == 400
