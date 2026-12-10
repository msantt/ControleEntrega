from sqlalchemy import func, select

from app.core.repository import BaseRepository
from app.modules.entregadores.models import Entregador
from app.modules.faturamentos.models import Faturamento
from app.modules.paletes.domain import FINAIS
from app.modules.paletes.models import Palete, PaleteEvento, PaleteStatus
from app.modules.pedidos.models import Pedido


class PaleteRepository(BaseRepository[Palete]):
    model = Palete
    search_fields = ("codigo",)

    def get_by_codigo(self, codigo: str, for_update: bool = False) -> Palete | None:
        stmt = select(Palete).where(Palete.codigo == codigo.strip().upper())
        if for_update:
            # of=Palete: trava só a linha do palete (os joins com entregador são LEFT JOIN)
            stmt = stmt.with_for_update(of=Palete)
        return self.db.scalars(stmt).unique().first()

    def do_faturamento(self, faturamento_id: int) -> list[Palete]:
        stmt = select(Palete).where(Palete.faturamento_id == faturamento_id).order_by(Palete.sequencia)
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
            stmt = stmt.where(Palete.codigo.ilike(f"%{q.strip()}%"))
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        items = self.db.scalars(stmt.order_by(Palete.updated_at.desc()).offset(skip).limit(limit)).unique().all()
        return list(items), total

    def add_evento(self, ev: PaleteEvento) -> None:
        self.db.add(ev)
