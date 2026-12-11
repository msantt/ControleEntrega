from sqlalchemy import func, select
from sqlalchemy.orm import joinedload, selectinload

from app.core.busca import ESCAPE, padrao_busca
from app.core.repository import BaseRepository
from app.modules.clientes.models import Cliente
from app.modules.pedidos.models import Pedido, PedidoItem


class PedidoRepository(BaseRepository[Pedido]):
    model = Pedido
    search_fields = ("numero",)

    # O que a serialização (router.to_out) lê de CADA pedido: cliente.codigo/
    # nome, a lista de itens (com material.codigo/nome/unidade de cada item)
    # e quantidade_total (que soma os itens). Sem eager loading explícito,
    # cada acesso desses seria uma query por pedido (o N+1 clássico).
    # Hoje o modelo já marca cliente como lazy="joined" e itens como
    # lazy="selectin", mas nada na query garantia isso — era um detalhe
    # implícito do modelo. Por isso as queries abaixo dizem, elas mesmas,
    # o que precisam:
    #   * joinedload para cliente ("muitos para um"): vem no MESMO SELECT.
    #   * selectinload para `itens` (coleção): joinedload numa coleção
    #     duplicaria as linhas do pedido e quebraria o limit/offset da
    #     página; selectinload busca os itens de todos os pedidos numa
    #     2ª query só com os ids já carregados — 1 query extra fixa, não
    #     1 por pedido. O material de cada item vem junto nessa mesma
    #     query (joinedload aninhado), porque a serialização lê
    #     i.material.codigo/nome/unidade de cada item.
    def _opcoes_leitura(self):
        return (
            joinedload(Pedido.cliente),
            selectinload(Pedido.itens).joinedload(PedidoItem.material),
        )

    def get_by_numero(self, numero: str) -> Pedido | None:
        stmt = select(Pedido).where(Pedido.numero == numero.strip().upper()).options(*self._opcoes_leitura())
        return self.db.scalar(stmt)

    def get_for_update(self, pedido_id: int) -> Pedido | None:
        """Trava a linha do pedido (SELECT ... FOR UPDATE) e RELÊ os dados dele.

        A trava do pedido é o "semáforo" de tudo que mexe nele: faturar,
        gerar paletes, bipar, cancelar. Ordem fixa em todo o sistema:
        **pedido primeiro, palete depois** — duas transações que travam na
        mesma ordem nunca ficam esperando uma pela outra (deadlock).

        `populate_existing`: se o pedido já estava carregado nesta sessão
        (lido ANTES da trava), o SQLAlchemy devolveria a cópia da memória,
        com o status antigo. Achado no teste de estresse: um cancelamento
        commitado enquanto a NF esperava a trava passava despercebido, e a
        NF era criada num pedido já CANCELADO. Relendo, quem esperou a
        trava enxerga o que o outro gravou.
        """
        stmt = (select(Pedido).where(Pedido.id == pedido_id).with_for_update(of=Pedido)
                .execution_options(populate_existing=True))
        return self.db.scalar(stmt)

    def list_filtered(self, skip: int, limit: int, q: str | None, status: str | None, cliente_codigo: str | None):
        stmt = select(Pedido).join(Cliente, Pedido.cliente_id == Cliente.id)
        if status:
            stmt = stmt.where(Pedido.status == status)
        if cliente_codigo:
            stmt = stmt.where(Cliente.codigo == cliente_codigo.upper())
        if q:
            # Busca por número do pedido ou nome do cliente, com
            # `padrao_busca` (ver app/core/busca.py): `%` e `_` digitados
            # são texto literal, não curinga — sem o escape, buscar por
            # `%` (ex.: cliente "100% Festa") devolveria todos os pedidos.
            like = padrao_busca(q)
            stmt = stmt.where(Pedido.numero.ilike(like, escape=ESCAPE) | Cliente.nome.ilike(like, escape=ESCAPE))
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        # As opções de eager loading vão só na query da página (não na de
        # contagem): o COUNT não precisa dos relacionamentos, e JOINs de
        # eager loading dentro da subquery do COUNT só deixariam a
        # contagem mais lenta.
        items_stmt = stmt.options(*self._opcoes_leitura()).order_by(Pedido.id.desc()).offset(skip).limit(limit)
        items = self.db.scalars(items_stmt).unique().all()
        return list(items), total
