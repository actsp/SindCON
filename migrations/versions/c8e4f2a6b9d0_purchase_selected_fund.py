"""purchase selected fund

Revision ID: c8e4f2a6b9d0
Revises: b7d9e1f3a5c2
Create Date: 2026-07-27 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "c8e4f2a6b9d0"
down_revision = "b7d9e1f3a5c2"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("generic_tasks", sa.Column("selected_fund", sa.String(length=120), nullable=True))


def downgrade():
    op.drop_column("generic_tasks", "selected_fund")
