"""third party contact fields

Revision ID: c9d0e1f2a3b4
Revises: b8c9d0e1f2a3
Create Date: 2026-08-09 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "c9d0e1f2a3b4"
down_revision = "b8c9d0e1f2a3"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("third_party_workers", sa.Column("cpf", sa.String(length=20), nullable=True))
    op.add_column("third_party_workers", sa.Column("email", sa.String(length=160), nullable=True))
    op.create_index(op.f("ix_third_party_workers_cpf"), "third_party_workers", ["cpf"], unique=False)
    op.create_index(op.f("ix_third_party_workers_email"), "third_party_workers", ["email"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_third_party_workers_email"), table_name="third_party_workers")
    op.drop_index(op.f("ix_third_party_workers_cpf"), table_name="third_party_workers")
    op.drop_column("third_party_workers", "email")
    op.drop_column("third_party_workers", "cpf")
