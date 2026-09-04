"""third party worker code

Revision ID: a7b8c9d0e1f2
Revises: f6a7b8c9d0e1
Create Date: 2026-08-09 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "a7b8c9d0e1f2"
down_revision = "f6a7b8c9d0e1"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("third_party_workers", sa.Column("worker_code", sa.String(length=60), nullable=True))
    op.create_index(op.f("ix_third_party_workers_worker_code"), "third_party_workers", ["worker_code"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_third_party_workers_worker_code"), table_name="third_party_workers")
    op.drop_column("third_party_workers", "worker_code")
