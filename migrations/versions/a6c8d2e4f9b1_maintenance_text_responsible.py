"""maintenance text responsible

Revision ID: a6c8d2e4f9b1
Revises: f4a2b7c9d1e0
Create Date: 2026-07-22 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "a6c8d2e4f9b1"
down_revision = "f4a2b7c9d1e0"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("work_orders", sa.Column("responsible_name", sa.String(length=160), nullable=True))


def downgrade():
    op.drop_column("work_orders", "responsible_name")
