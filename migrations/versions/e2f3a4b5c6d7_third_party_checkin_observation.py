"""third party checkin observation

Revision ID: e2f3a4b5c6d7
Revises: e1f2a3b4c5d6
Create Date: 2026-08-10 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "e2f3a4b5c6d7"
down_revision = "e1f2a3b4c5d6"
branch_labels = None
depends_on = None


def upgrade():
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("third_party_checkins")}
    if "observation" not in columns:
        op.add_column("third_party_checkins", sa.Column("observation", sa.Text(), nullable=True))


def downgrade():
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("third_party_checkins")}
    if "observation" in columns:
        op.drop_column("third_party_checkins", "observation")
