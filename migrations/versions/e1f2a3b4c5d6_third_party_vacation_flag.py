"""third party vacation flag

Revision ID: e1f2a3b4c5d6
Revises: d0e1f2a3b4c5
Create Date: 2026-08-09 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "e1f2a3b4c5d6"
down_revision = "d0e1f2a3b4c5"
branch_labels = None
depends_on = None


def upgrade():
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("third_party_workers")}
    if "ferias" not in columns:
        op.add_column(
            "third_party_workers",
            sa.Column("ferias", sa.Boolean(), server_default=sa.false(), nullable=False),
        )


def downgrade():
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("third_party_workers")}
    if "ferias" in columns:
        op.drop_column("third_party_workers", "ferias")
