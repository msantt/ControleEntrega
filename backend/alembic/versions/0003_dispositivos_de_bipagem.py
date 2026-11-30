"""dispositivos de bipagem + origem da bipada no histórico do palete

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dispositivos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nome", sa.String(80), nullable=False, unique=True),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("token_prefixo", sa.String(12), nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("ultimo_uso_em", sa.DateTime(timezone=True)),
        sa.Column("criado_por_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_dispositivos_token_hash", "dispositivos", ["token_hash"], unique=True)
    op.add_column("palete_eventos", sa.Column("dispositivo_id", sa.Integer(), sa.ForeignKey("dispositivos.id", ondelete="SET NULL")))


def downgrade() -> None:
    op.drop_column("palete_eventos", "dispositivo_id")
    op.drop_index("ix_dispositivos_token_hash", table_name="dispositivos")
    op.drop_table("dispositivos")
