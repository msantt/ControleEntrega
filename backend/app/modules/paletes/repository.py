from sqlalchemy import func, select
from sqlalchemy.orm import joinedload, selectinload

from app.core.busca import ESCAPE, padrao_busca
from app.core.repository import BaseRepository
from app.modules.entregadores.models import Entregador
from app.modules.faturamentos.models import Faturamento
from app.modules.paletes.domain import FINAIS
from app.modules.paletes.models import Palete, PaleteEvento, PaleteStatus
from app.modules.pedidos.models import Pedido


class PaleteRepository(BaseRepository[Palete]):
    model = Palete
    search_fields = ("codigo",)

    # O que a serialização (router.to_out) lê de CADA palete: pedido.numero,
    # faturamento.numero_nf, pedido.cliente.codigo/nome e
    # entregador.codigo/nome — e, no detalhe, a lista de eventos (com
    # usuario/entregador/dispositivo de cada evento). Sem eager loading
    # explícito, cada acesso desses seria uma query por palete (o N+1
    # clássico: N paletes, N queries por relacionamento). Hoje o modelo
    # já marca pedido/faturamento/entregador como lazy="joined", mas nada
    # na query garantia isso — era um detalhe implícito do modelo, que
    # sumiria em silêncio se alguém trocasse o lazy. Por isso as queries
    # de listagem/detalhe abaixo dizem, elas mesmas, o que precisam:
    #   * joinedload para relacionamento "muitos para um" (pedido,
    #     faturamento, entregador, cliente): vem no MESMO SELECT, com
    #     LEFT OUTER JOIN — 1 query no total, sem linha duplicada.
    #   * selectinload para a coleção `eventos`: joinedload numa coleção
    #     duplicaria as linhas do palete e quebraria o limit/offset da
    #     página; selectinload busca os eventos numa 2ª query só com os
    #     ids já carregados — 1 query extra fixa, não 1 por palete.
    #     (Os relacionamentos de cada evento — usuario, entregador,
    #     dispositivo — já são lazy="joined" no modelo, então vêm na
    #     mesma query dos eventos.)
    # A listagem NÃO carrega eventos: ela não os serializa (com_eventos
    # é False), e trazê-los seria buscar dado que ninguém vai ler.
    def _opcoes_leitura(self):
        # `Pedido.itens` é lazy="selectin" no modelo (o detalhe do pedido
        # sempre precisa dos itens). Sem o lazyload abaixo, carregar o
        # pedido de cada palete dispararia também a query dos itens — que
        # o palete nunca serializa. No SQLAlchemy 2.1 isso virou 2 queries
        # extras em toda listagem; aqui dizemos explicitamente "não traga".
        return (
            joinedload(Palete.pedido).joinedload(Pedido.cliente),
            joinedload(Palete.pedido).lazyload(Pedido.itens),
            # A NF também aponta para o pedido (Faturamento.pedido é
            # lazy="joined"), e por esse caminho os itens voltariam a ser
            # carregados. O pedido é o MESMO já trazido acima: lazyload aqui
            # faz o SQLAlchemy pegá-lo do identity map, sem query.
            joinedload(Palete.faturamento).lazyload(Faturamento.pedido),
            joinedload(Palete.entregador),
        )

    def get_by_codigo(self, codigo: str, for_update: bool = False, com_eventos: bool = False) -> Palete | None:
        stmt = select(Palete).where(Palete.codigo == codigo.strip().upper())
        stmt = stmt.options(*self._opcoes_leitura())
        if com_eventos:
            # Só o detalhe (GET /paletes/{codigo}) serializa os eventos;
            # a bipagem (transicionar) não precisa deles — carregar aqui
            # seria 1 query a mais em toda bipada, à toa.
            stmt = stmt.options(selectinload(Palete.eventos))
        if for_update:
            # of=Palete: trava só a linha do palete (os joins com entregador são LEFT JOIN)
            stmt = stmt.with_for_update(of=Palete)
        return self.db.scalars(stmt).unique().first()

    def pedido_id_do_codigo(self, codigo: str) -> int | None:
        """Só o pedido do palete, sem travar nada (o pedido de um palete nunca muda).
        Serve para a bipagem travar o PEDIDO antes do palete (ver PaleteService.transicionar)."""
        return self.db.scalar(select(Palete.pedido_id).where(Palete.codigo == codigo.strip().upper()))

    def do_faturamento(self, faturamento_id: int) -> list[Palete]:
        stmt = (select(Palete).where(Palete.faturamento_id == faturamento_id)
                .options(*self._opcoes_leitura()).order_by(Palete.sequencia))
        return list(self.db.scalars(stmt).unique().all())

    def tem_ativo(self, faturamento_id: int) -> bool:
        """True se a NF tem ao menos um palete que não foi cancelado.

        Palete "ativo" aqui é qualquer um que não está CANCELADO — separado,
        carregado, em trânsito, entregue ou recusado/devolvido ainda são
        trabalho em andamento ou já entregue, e impedem cancelar/excluir a NF.
        Só palete cancelado não impede: ele já foi baixado.
        """
        return self.db.scalar(
            select(Palete.id).where(
                Palete.faturamento_id == faturamento_id,
                Palete.status != PaleteStatus.CANCELADO,
            ).limit(1)
        ) is not None

    def max_sequencia(self, faturamento_id: int) -> int:
        return self.db.scalar(
            select(func.coalesce(func.max(Palete.sequencia), 0)).where(Palete.faturamento_id == faturamento_id)
        ) or 0

    def status_do_pedido(self, pedido_id: int) -> list[str]:
        rows = self.db.scalars(select(Palete.status).where(Palete.pedido_id == pedido_id)).all()
        return [r.value for r in rows]

    def totais_por_faturamento(self, faturamento_ids: list[int]) -> dict[int, int]:
        """Nº de paletes NÃO cancelados por NF (um GROUP BY para a página toda)."""
        if not faturamento_ids:
            return {}
        rows = self.db.execute(
            select(Palete.faturamento_id, func.count())
            .where(Palete.faturamento_id.in_(faturamento_ids), Palete.status != PaleteStatus.CANCELADO)
            .group_by(Palete.faturamento_id)
        ).all()
        return {fid: n for fid, n in rows}

    def agregado_por_status(self, faturamento_id: int) -> dict[str, tuple[int, int]]:
        rows = self.db.execute(
            select(Palete.status, func.count(), func.coalesce(func.sum(Palete.quantidade), 0))
            .where(Palete.faturamento_id == faturamento_id).group_by(Palete.status)
        ).all()
        return {s.value: (n, int(q)) for s, n, q in rows}

    def atual_do_faturamento(self, faturamento_id: int) -> Palete | None:
        stmt = (select(Palete).where(Palete.faturamento_id == faturamento_id, Palete.status.notin_(FINAIS))
                .order_by(Palete.sequencia).limit(1))
        return self.db.scalars(stmt).unique().first()

    def list_filtered(self, skip: int, limit: int, q: str | None, status: str | None,
                      pedido: str | None, nf: str | None, entregador: str | None):
        stmt = select(Palete)
        if status:
            stmt = stmt.where(Palete.status == status)
        if pedido:
            stmt = stmt.join(Pedido, Palete.pedido_id == Pedido.id).where(Pedido.numero == pedido.strip().upper())
        if nf:
            stmt = stmt.join(Faturamento, Palete.faturamento_id == Faturamento.id).where(
                Faturamento.numero_nf == nf.strip().upper())
        if entregador:
            stmt = stmt.join(Entregador, Palete.entregador_id == Entregador.id).where(
                Entregador.codigo == entregador.strip().upper())
        if q:
            # Busca por código com `padrao_busca` (ver app/core/busca.py):
            # `%` e `_` digitados são texto literal, não curinga.
            stmt = stmt.where(Palete.codigo.ilike(padrao_busca(q), escape=ESCAPE))
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        # As opções de eager loading vão só na query da página (não na de
        # contagem): o COUNT não precisa dos relacionamentos, e JOINs de
        # eager loading dentro da subquery do COUNT só deixariam a
        # contagem mais lenta.
        items_stmt = stmt.options(*self._opcoes_leitura()).order_by(Palete.updated_at.desc()).offset(skip).limit(limit)
        items = self.db.scalars(items_stmt).unique().all()
        return list(items), total

    def add_evento(self, ev: PaleteEvento) -> None:
        self.db.add(ev)
