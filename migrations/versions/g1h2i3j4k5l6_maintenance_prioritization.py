"""add maintenance operational prioritization fields

Revision ID: g1h2i3j4k5l6
Revises: a1b2c3d4e5f6
Create Date: 2026-11-28 13:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "g1h2i3j4k5l6"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("work_orders", sa.Column("next_maintenance_date", sa.Date(), nullable=True))
    op.add_column("work_orders", sa.Column("maintenance_criticality", sa.String(length=20), nullable=False, server_default="media"))
    op.add_column("work_orders", sa.Column("alert_advance_days", sa.Integer(), nullable=False, server_default="15"))
    op.create_index("ix_work_orders_next_maintenance_date", "work_orders", ["next_maintenance_date"], unique=False)


def downgrade():
    op.drop_index("ix_work_orders_next_maintenance_date", table_name="work_orders")
    op.drop_column("work_orders", "alert_advance_days")
    op.drop_column("work_orders", "maintenance_criticality")
    op.drop_column("work_orders", "next_maintenance_date")
