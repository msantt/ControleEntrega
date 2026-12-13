"""Relatórios de operação: entregas por entregador, produtividade por pessoa e paletes parados."""
from datetime import timedelta

from sqlalchemy import update

from app.core.database import SessionLocal, utcnow
from app.modules.paletes.models import Palete
from tests.conftest import LEITOR, login, mk_user


def _bip(client, h, codigo, para, **extra):
    r = client.post("/paletes/scan", json={"codigo": codigo, "para": para, **extra}, headers={**h, **LEITOR})
    assert r.status_code == 200, r.text


def _rota_completa(client, h, ent, codigos, final="ENTREGUE"):
    for c in codigos:
        _bip(client, h, c, "SEPARADO")
        _bip(client, h, c, "CARREGADO", entregador_codigo=ent)
        _bip(client, h, c, "EM_TRANSITO")
        _bip(client, h, c, final, **({"motivo": "Avaria na carga"} if final == "RECUSADO" else {}))


def test_entregas_por_entregador(client, cenario):
    h, ent = cenario["h"], cenario["ent"]["codigo"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 1000}, headers=h)  # 5 paletes
    _rota_completa(client, h, ent, ["45123-9981-001", "45123-9981-002", "45123-9981-003"])
    _rota_completa(client, h, ent, ["45123-9981-004"], final="RECUSADO")

    r = client.get("/relatorios/entregas", headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    [linha] = body["linhas"]
    assert linha["entregador_nome"] == "Carlos" and linha["carregados"] == 4
    assert linha["entregues"] == 3 and linha["recusados"] == 1 and linha["unidades_entregues"] == 3000
    assert linha["taxa_recusa"] == 0.25 and linha["tempo_medio_horas"] is not None
    assert body["total_entregues"] == 3

    csv = client.get("/relatorios/entregas", params={"formato": "csv"}, headers=h)
    assert csv.headers["content-type"].startswith("text/csv")
    linhas = csv.text.splitlines()
    assert linhas[0].startswith("entregador_codigo,entregador_nome,carregados")
    assert linhas[1].startswith(f"{ent},Carlos,4,3,1,3000,")


def test_entregas_valida_periodo(client, cenario):
    h = cenario["h"]
    assert client.get("/relatorios/entregas", params={"de": "2026-02-01", "ate": "2026-01-01"}, headers=h).status_code == 400
    assert client.get("/relatorios/entregas", params={"de": "2020-01-01", "ate": "2026-01-01"}, headers=h).status_code == 400


def test_produtividade_exige_permissao_propria(client, cenario):
    mk_user("ver@t.com", ["pedidos:ver", "despacho:ver", "paletes:ver"], nivel=3)  # vê tudo, mas não a equipe
    assert client.get("/relatorios/produtividade", headers=login(client, "ver@t.com")).status_code == 403
    mk_user("coord@t.com", ["relatorios:equipe"], nivel=2)  # nível baixo: barrado pelo nível mínimo
    assert client.get("/relatorios/produtividade", headers=login(client, "coord@t.com")).status_code == 403


def test_produtividade_por_pessoa(client, cenario, admin):
    h = cenario["h"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 2500}, headers=h)
    _bip(client, h, "45123-9981-001", "SEPARADO")
    _bip(client, h, "45123-9981-002", "SEPARADO")
    _bip(client, h, "45123-9981-001", "AGUARDANDO")
    body = client.get("/relatorios/produtividade", headers=admin).json()
    [linha] = body["linhas"]
    assert linha["usuario_nome"] == "Op Teste" and linha["total"] == 3
    assert linha["por_status"] == {"SEPARADO": 2, "AGUARDANDO": 1} and linha["dispositivos"] == ["Coletor 01"]
    csv = client.get("/relatorios/produtividade", params={"formato": "csv"}, headers=admin).text.splitlines()
    assert csv[0].startswith("usuario_nome,total,separado,carregado")
    assert csv[1].startswith("Op Teste,3,2,0,0,0,0,0,1,0,Coletor 01,")


def test_paletes_parados(client, cenario):
    h = cenario["h"]
    client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 2500}, headers=h)
    assert client.get("/relatorios/paletes-parados", headers=h).json()["total"] == 0  # recém-criados
    with SessionLocal() as db:  # "envelhece" um palete 30h
        db.execute(update(Palete).where(Palete.codigo == "45123-9981-001")
                   .values(updated_at=utcnow() - timedelta(hours=30)))
        db.commit()
    body = client.get("/relatorios/paletes-parados", params={"horas": 24}, headers=h).json()
    assert body["total"] == 1 and body["por_status"] == {"AGUARDANDO": 1}
    assert body["linhas"][0]["codigo"] == "45123-9981-001" and body["linhas"][0]["horas_parado"] >= 30
    assert client.get("/relatorios/paletes-parados", params={"horas": 48}, headers=h).json()["total"] == 0
