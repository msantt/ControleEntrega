"""controle de acesso: login por email, cargos/setores, permissões, tokens de email, auditoria

Converte os usuários existentes: email = <username>@controle.local, role ADMIN -> is_admin.
Usuários que eram OPERADOR/ENTREGADOR ficam SEM cargo (sem permissões) até o admin atribuir um.

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    ts = lambda: [sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
                  sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False)]

    op.create_table("setores", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("nome", sa.String(80), nullable=False, unique=True),
                    sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.true()), *ts())
    op.create_table("cargos", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("nome", sa.String(80), nullable=False),
                    sa.Column("setor_id", sa.Integer(), sa.ForeignKey("setores.id", ondelete="RESTRICT"), nullable=False),
                    sa.Column("nivel", sa.Integer(), nullable=False, server_default="1"),
                    sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.true()), *ts(),
                    sa.UniqueConstraint("setor_id", "nome", name="uq_cargo_setor_nome"))
    op.create_index("ix_cargos_setor_id", "cargos", ["setor_id"])
    op.create_table("cargo_permissoes",
                    sa.Column("cargo_id", sa.Integer(), sa.ForeignKey("cargos.id", ondelete="CASCADE"), primary_key=True),
                    sa.Column("permissao", sa.String(50), primary_key=True))

    # ---- users: conversão com dados ----
    op.add_column("users", sa.Column("email", sa.String(150)))
    op.add_column("users", sa.Column("is_admin", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("users", sa.Column("email_verificado_em", sa.DateTime(timezone=True)))
    op.add_column("users", sa.Column("cargo_id", sa.Integer(), sa.ForeignKey("cargos.id", ondelete="RESTRICT")))
    op.execute("UPDATE users SET email = lower(username) || '@controle.local', "
               "is_admin = (role = 'ADMIN'), email_verificado_em = now()")
    op.alter_column("users", "email", nullable=False)
    op.alter_column("users", "password_hash", nullable=True)
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_cargo_id", "users", ["cargo_id"])
    op.drop_index("ix_users_username", table_name="users")
    op.drop_column("users", "username")
    op.drop_column("users", "role")

    op.create_table("usuario_permissoes",
                    sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
                    sa.Column("permissao", sa.String(50), primary_key=True),
                    sa.Column("concedida", sa.Boolean(), nullable=False))
    op.create_table("email_tokens", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
                    sa.Column("tipo", sa.String(20), nullable=False),
                    sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
                    sa.Column("expira_em", sa.DateTime(timezone=True), nullable=False),
                    sa.Column("usado_em", sa.DateTime(timezone=True)),
                    sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_email_tokens_user_id", "email_tokens", ["user_id"])
    op.create_table("acesso_auditoria", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("ator_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
                    sa.Column("acao", sa.String(40), nullable=False),
                    sa.Column("alvo", sa.String(150), nullable=False),
                    sa.Column("detalhe", sa.Text()),
                    sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_acesso_auditoria_acao", "acesso_auditoria", ["acao"])
    op.create_index("ix_acesso_auditoria_criado_em", "acesso_auditoria", ["criado_em"])


def downgrade() -> None:
    op.drop_table("acesso_auditoria")
    op.drop_table("email_tokens")
    op.drop_table("usuario_permissoes")
    op.add_column("users", sa.Column("username", sa.String(50)))
    op.add_column("users", sa.Column("role", sa.String(20)))
    op.execute("UPDATE users SET username = split_part(email, '@', 1), "
               "role = CASE WHEN is_admin THEN 'ADMIN' ELSE 'OPERADOR' END")
    op.alter_column("users", "username", nullable=False)
    op.alter_column("users", "role", nullable=False)
    op.create_index("ix_users_username", "users", ["username"], unique=True)
    op.drop_index("ix_users_cargo_id", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.execute("UPDATE users SET password_hash = '' WHERE password_hash IS NULL")
    op.alter_column("users", "password_hash", nullable=False)
    op.drop_column("users", "cargo_id")
    op.drop_column("users", "email_verificado_em")
    op.drop_column("users", "is_admin")
    op.drop_column("users", "email")
    op.drop_table("cargo_permissoes")
    op.drop_table("cargos")
    op.drop_table("setores")
