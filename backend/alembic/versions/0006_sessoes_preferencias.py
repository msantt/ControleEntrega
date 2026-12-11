"""sessões por PC, preferências do usuário, último login e permissão de relatório de equipe

Revision ID: 0006
Revises: 0005

- `sessoes`: um registro por login (PC/navegador). O JWT passa a carregar o
  `jti` da sessão; revogar a sessão derruba o token na hora.
  ATENÇÃO: tokens emitidos antes desta migration não têm jti e deixam de
  valer — todo mundo precisa entrar de novo UMA vez depois da atualização.
- `users.preferencias` (JSONB): o "save" de cada pessoa (tema, página inicial...).
- `users.ultimo_login_em`.
- Permissão nova `relatorios:equipe` (produtividade por pessoa): concedida
  aos cargos de nível 3+ que já veem o despacho, para os coordenadores não
  perderem acesso a nada que fazia sentido ter. O admin ajusta depois.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("ultimo_login_em", sa.DateTime(timezone=True), nullable=True))
    # server_default '{}': usuários que já existem nascem com preferências
    # vazias (= todos os padrões), sem backfill.
    op.add_column("users", sa.Column("preferencias", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"),
                                     nullable=False))

    op.create_table(
        "sessoes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("jti", sa.String(64), nullable=False),
        sa.Column("dispositivo", sa.String(120)),
        sa.Column("user_agent", sa.String(300)),
        sa.Column("ip", sa.String(64)),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ultimo_uso_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expira_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revogada_em", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_sessoes_user_id", "sessoes", ["user_id"])
    op.create_index("ix_sessoes_jti", "sessoes", ["jti"], unique=True)
    # Índice para o relatório de produtividade/atividade (eventos de um usuário no período).
    op.create_index("ix_palete_eventos_usuario_criado", "palete_eventos", ["usuario_id", "criado_em"])

    op.execute("""
        INSERT INTO cargo_permissoes (cargo_id, permissao)
        SELECT c.id, 'relatorios:equipe' FROM cargos c
        WHERE c.nivel >= 3
          AND EXISTS (SELECT 1 FROM cargo_permissoes cp WHERE cp.cargo_id = c.id AND cp.permissao = 'despacho:ver')
          AND NOT EXISTS (SELECT 1 FROM cargo_permissoes cp WHERE cp.cargo_id = c.id AND cp.permissao = 'relatorios:equipe')
    """)


def downgrade() -> None:
    op.execute("DELETE FROM cargo_permissoes WHERE permissao = 'relatorios:equipe'")
    op.execute("DELETE FROM usuario_permissoes WHERE permissao = 'relatorios:equipe'")
    op.drop_index("ix_palete_eventos_usuario_criado", table_name="palete_eventos")
    op.drop_index("ix_sessoes_jti", table_name="sessoes")
    op.drop_index("ix_sessoes_user_id", table_name="sessoes")
    op.drop_table("sessoes")
    op.drop_column("users", "preferencias")
    op.drop_column("users", "ultimo_login_em")
