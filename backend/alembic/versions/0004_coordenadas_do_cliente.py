"""latitude/longitude do cliente (mapa de despacho)

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("clientes", sa.Column("latitude", sa.Float()))
    op.add_column("clientes", sa.Column("longitude", sa.Float()))


def downgrade() -> None:
    op.drop_column("clientes", "longitude")
    op.drop_column("clientes", "latitude")
