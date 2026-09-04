"""purchase previous status

Revision ID: e5f6a7b8c9d0
Revises: d4e8f1a2b3c4
Create Date: 2026-08-06 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "e5f6a7b8c9d0"
down_revision = "d4e8f1a2b3c4"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("generic_tasks", sa.Column("previous_status", sa.String(length=40), nullable=True))


def downgrade():
    op.drop_column("generic_tasks", "previous_status")
