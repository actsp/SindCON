"""maintenance text location

Revision ID: b7d9e1f3a5c2
Revises: a6c8d2e4f9b1
Create Date: 2026-07-22 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "b7d9e1f3a5c2"
down_revision = "a6c8d2e4f9b1"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("work_orders") as batch_op:
        batch_op.add_column(sa.Column("location_name", sa.String(length=160), nullable=True))
        batch_op.alter_column("location_id", existing_type=sa.Integer(), nullable=True)


def downgrade():
    with op.batch_alter_table("work_orders") as batch_op:
        batch_op.alter_column("location_id", existing_type=sa.Integer(), nullable=False)
        batch_op.drop_column("location_name")
