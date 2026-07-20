"""maintenance flags

Revision ID: e3f7a9b1c2d4
Revises: 9b2c4d8e1a7f
Create Date: 2026-07-20 09:20:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "e3f7a9b1c2d4"
down_revision = "9b2c4d8e1a7f"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("work_orders", sa.Column("responsible_type", sa.String(length=40), nullable=False, server_default="nao_atribuido"))
    op.add_column("work_orders", sa.Column("is_recurring", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("work_orders", sa.Column("is_scheduled", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    op.drop_column("work_orders", "is_scheduled")
    op.drop_column("work_orders", "is_recurring")
    op.drop_column("work_orders", "responsible_type")
