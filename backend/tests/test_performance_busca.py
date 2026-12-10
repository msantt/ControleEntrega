"""Lote 3 — performance e busca.

O que estes testes provam:
1. `%` e `_` digitados na busca são texto literal, não curinga: buscar
   por `%` não devolve a tabela inteira (clientes, pedidos, NFs).
2. A listagem de paletes (e a de pedidos) não dispara N+1: o nº de
   queries é fixo, não cresce com o nº de linhas — e ler tudo que a
   serialização lê não dispara nenhuma query a mais.
3. O detalhe do palete traz os eventos sem N+1.

Como o repo não tinha nenhum padrão de contagem de queries, o teste usa
o mecanismo mais simples do SQLAlchemy: um listener de
`before_cursor_execute` no engine, que anota cada SQL disparado
durante um trecho e é removido logo depois (try/finally).
"""

from sqlalchemy import event

from app.core.busca import padrao_busca
from app.core.busca import escapar_like
from app.core.database import SessionLocal, engine
from app.modules.paletes.repository import PaleteRepository
from app.modules.pedidos.repository import PedidoRepository


def _queries_durante(fn):
    """Roda `fn()` e devolve a lista de SQLs disparados nela.

    O listener é registrado só durante a chamada e removido no finally,
    para não vazar para os outros testes (o engine é compartilhado).
    """
    vistas: list[str] = []

    def _antes(conn, cursor, statement, parameters, context, executemany):
        vistas.append(statement)

    event.listen(engine, "before_cursor_execute", _antes)
    try:
        fn()
    finally:
        event.remove(engine, "before_cursor_execute", _antes)
    return vistas


# ---------- escape de % / _ / \\ na busca ----------

def test_escapar_like_neutraliza_curingas():
    # `%` casa com qualquer sequência e `_` com qualquer 1 caractere:
    # sem escape, "100%" viraria o padrão "%100%%" e casaria com tudo
    # que contém "100" (e "%" sozinho casaria com tudo).
    assert escapar_like("100%") == "100\\%"
    assert escapar_like("a_b") == "a\\_b"
    # A barra é escapada primeiro: senão ela escaparia o próprio escape.
    assert escapar_like("a\\b") == "a\\\\b"
    assert escapar_like("100%_\\") == "100\\%\\_\\\\"
    # Texto normal não muda: busca com texto comum se comporta igual.
    assert padrao_busca("alfa") == "%alfa%"
    assert padrao_busca(" 100% ") == "%100\\%%"


def test_busca_cliente_com_porcento_nao_retorna_tudo(client, cenario):
    h = cenario["h"]
    # Cliente cujo nome tem `%` de verdade (o cenário já tem "Alfa Ltda").
    r = client.post("/clientes/", json={"nome": "100% Festa Ltda", "documento": "529.982.247-25"}, headers=h)
    assert r.status_code == 201, r.text
    # "%" sozinho: sem escape viraria "%%%", que casa com tudo — aqui só
    # pode voltar o cliente que tem `%` no nome (ou em documento/e-mail/
    # cidade/código, que não têm).
    so_porcento = client.get("/clientes/", params={"q": "%"}, headers=h).json()
    assert so_porcento["total"] == 1
    assert so_porcento["items"][0]["nome"] == "100% Festa Ltda"
    # "100%" busca o literal, não "100" + qualquer coisa.
    assert client.get("/clientes/", params={"q": "100%"}, headers=h).json()["total"] == 1
    # "_" sozinho: sem escape casa com qualquer nome de 1+ caracteres.
    assert client.get("/clientes/", params={"q": "_"}, headers=h).json()["total"] == 0
    # Material com `%` no nome também só volta com o literal.
    assert client.post("/materiais/", json={"nome": "Tampa 100%"}, headers=h).status_code == 201
    assert client.get("/materiais/", params={"q": "%"}, headers=h).json()["total"] == 1
    # Pedidos: nenhum número de pedido nem nome de cliente tem `%`.
    assert client.get("/pedidos/", params={"q": "%"}, headers=h).json()["total"] == 0
    # NFs: nenhum nº de NF nem nº de pedido tem `%`.
    assert client.get("/faturamentos/", params={"q": "%"}, headers=h).json()["total"] == 0


# ---------- N+1: listagem de paletes ----------

def test_listagem_paletes_sem_n_mais_1(client, cenario):
    h = cenario["h"]
    r = client.post("/faturamentos/9981/paletes", json={"quantidade_por_palete": 1000}, headers=h)
    assert r.status_code == 201, r.text
    assert len(r.json()) == 5  # 5 paletes: o teste só vale se N > 1

    with SessionLocal() as db:
        repo = PaleteRepository(db)
        # Listar 5 paletes: 1 query de contagem + 1 query da página (com
        # pedido/cliente/NF/entregador no mesmo SELECT). Se qualquer um
        # desses relacionamentos fosse carregado sob demanda, seriam 5
        # queries a mais por relacionamento — o total cresceria com N.
        vistas = _queries_durante(lambda: repo.list_filtered(0, 50, None, None, None, None, None))
        assert len(vistas) == 2, vistas

        # E ler tudo que a serialização lê (router.to_out) não dispara
        # nenhuma query a mais: está tudo carregado.
        items, _total = repo.list_filtered(0, 50, None, None, None, None, None)

        def _serializar():
            for p in items:
                (p.pedido.numero, p.faturamento.numero_nf,
                 p.pedido.cliente.codigo, p.pedido.cliente.nome,
                 p.entregador.codigo if p.entregador else None,
                 p.entregador.nome if p.entregador else None)

        assert _queries_durante(_serializar) == []


def test_detalhe_palete_traz_eventos_sem_n_mais_1(client, cenario):
    h = cenario["h"]
    assert client.post("/faturamentos/9981/paletes",
                       json={"quantidade_por_palete": 5000}, headers=h).status_code == 201
    with SessionLocal() as db:
        repo = PaleteRepository(db)
        # Detalhe: 1 query do palete (+ relacionamentos no mesmo SELECT)
        # + 1 query dos eventos (selectinload). Antes, os eventos eram
        # lazy="select" e cada palete serializado com eventos faria a
        # sua própria query — no detalhe é 1 palete, mas na lista seria N.
        vistas = _queries_durante(lambda: repo.get_by_codigo("45123-9981-001", com_eventos=True))
        assert len(vistas) == 2, vistas

        p = repo.get_by_codigo("45123-9981-001", com_eventos=True)

        def _ler_eventos():
            for e in p.eventos:
                (e.usuario.nome if e.usuario else None,
                 e.entregador.codigo if e.entregador else None,
                 e.dispositivo.nome if e.dispositivo else None)

        assert _queries_durante(_ler_eventos) == []


# ---------- N+1: listagem de pedidos ----------

def test_listagem_pedidos_sem_n_mais_1(client, cenario):
    with SessionLocal() as db:
        repo = PedidoRepository(db)
        # Contagem (1) + página (1, com cliente no mesmo SELECT) + itens
        # de todos os pedidos (1 selectin; o material de cada item vem
        # junto nessa mesma query). Se `itens` fosse lazy, seria 1 query
        # por pedido — e `quantidade_total` (que soma os itens) dispararia
        # uma por pedido também.
        vistas = _queries_durante(lambda: repo.list_filtered(0, 20, None, None, None))
        assert len(vistas) == 3, vistas

        items, _total = repo.list_filtered(0, 20, None, None, None)

        def _serializar():
            for p in items:
                (p.cliente.codigo, p.cliente.nome, p.quantidade_total,
                 [(i.material.codigo, i.material.nome, i.material.unidade)
                  for i in p.itens])

        assert _queries_durante(_serializar) == []
