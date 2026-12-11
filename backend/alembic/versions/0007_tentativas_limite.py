"""contador de tentativas de login/reset no banco (vale para vários processos)

Revision ID: 0007
Revises: 0006

Até a 6.1.1 o bloqueio de login contava as falhas na memória do processo.
Com vários workers cada processo teria o seu contador, e o limite de 5
senhas erradas viraria 5 × N. A contagem passa para esta tabela, que todos
os processos enxergam. Guarda só o HASH do email/IP (ver core/ratelimit.py).
"""
import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tentativas_limite",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("escopo", sa.String(30), nullable=False),
        sa.Column("chave_hash", sa.String(64), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
    )
    # "Quantas falhas desta chave nos últimos 15 min?" = busca por este índice.
    op.create_index("ix_tentativas_limite_busca", "tentativas_limite", ["escopo", "chave_hash", "criado_em"])


def downgrade() -> None:
    op.drop_index("ix_tentativas_limite_busca", table_name="tentativas_limite")
    op.drop_table("tentativas_limite")
