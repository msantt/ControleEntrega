"""status da NF (ativa/cancelada) + motivo do cancelamento

Revision ID: 0005
Revises: 0004

Por que uma migration nova e não editar a 0001: quem já rodou as
migrations até a 0004 já tem a tabela faturamentos criada; editar a 0001
não faria nada nesses bancos. Migration nova adiciona as colunas com
default ATIVA, então as NFs que já existem continuam valendo.
"""
from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # server_default='ATIVA': NFs antigas nascem como ATIVA, sem precisar
    # de backfill manual.
    op.add_column("faturamentos", sa.Column("status", sa.String(length=20), server_default="ATIVA", nullable=False))
    op.add_column("faturamentos", sa.Column("motivo_cancelamento", sa.Text(), nullable=True))
    op.create_index(op.f("ix_faturamentos_status"), "faturamentos", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_faturamentos_status"), table_name="faturamentos")
    op.drop_column("faturamentos", "motivo_cancelamento")
    op.drop_column("faturamentos", "status")
