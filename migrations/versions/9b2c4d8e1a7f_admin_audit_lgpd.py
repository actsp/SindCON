"""admin audit lgpd

Revision ID: 9b2c4d8e1a7f
Revises: 6814ba43fd2c
Create Date: 2026-07-20 08:51:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "9b2c4d8e1a7f"
down_revision = "6814ba43fd2c"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("audit_logs", sa.Column("module", sa.String(length=80), nullable=True))
    op.add_column("audit_logs", sa.Column("record_label", sa.String(length=180), nullable=True))
    op.add_column("audit_logs", sa.Column("ip_address", sa.String(length=64), nullable=True))
    op.add_column("audit_logs", sa.Column("user_agent", sa.String(length=255), nullable=True))
    op.add_column("audit_logs", sa.Column("method", sa.String(length=10), nullable=True))
    op.add_column("audit_logs", sa.Column("path", sa.String(length=500), nullable=True))
    op.create_index(op.f("ix_audit_logs_module"), "audit_logs", ["module"], unique=False)

    op.create_table(
        "login_history",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("condominium_id", sa.Integer(), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("email", sa.String(length=160), nullable=False),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=255), nullable=True),
        sa.Column("failure_reason", sa.String(length=160), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["condominium_id"], ["condominiums.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_login_history_condominium_id"), "login_history", ["condominium_id"], unique=False)
    op.create_index(op.f("ix_login_history_created_at"), "login_history", ["created_at"], unique=False)
    op.create_index(op.f("ix_login_history_email"), "login_history", ["email"], unique=False)
    op.create_index(op.f("ix_login_history_success"), "login_history", ["success"], unique=False)
    op.create_index(op.f("ix_login_history_user_id"), "login_history", ["user_id"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_login_history_user_id"), table_name="login_history")
    op.drop_index(op.f("ix_login_history_success"), table_name="login_history")
    op.drop_index(op.f("ix_login_history_email"), table_name="login_history")
    op.drop_index(op.f("ix_login_history_created_at"), table_name="login_history")
    op.drop_index(op.f("ix_login_history_condominium_id"), table_name="login_history")
    op.drop_table("login_history")
    op.drop_index(op.f("ix_audit_logs_module"), table_name="audit_logs")
    op.drop_column("audit_logs", "path")
    op.drop_column("audit_logs", "method")
    op.drop_column("audit_logs", "user_agent")
    op.drop_column("audit_logs", "ip_address")
    op.drop_column("audit_logs", "record_label")
    op.drop_column("audit_logs", "module")
