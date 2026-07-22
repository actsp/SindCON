"""maintenance text equipment supplier

Revision ID: f4a2b7c9d1e0
Revises: e3f7a9b1c2d4
Create Date: 2026-07-22 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "f4a2b7c9d1e0"
down_revision = "e3f7a9b1c2d4"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("work_orders", sa.Column("asset_name", sa.String(length=160), nullable=True))
    op.add_column("work_orders", sa.Column("supplier_name", sa.String(length=160), nullable=True))


def downgrade():
    op.drop_column("work_orders", "supplier_name")
    op.drop_column("work_orders", "asset_name")
