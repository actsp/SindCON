"""third party checkins

Revision ID: d0e1f2a3b4c5
Revises: c9d0e1f2a3b4
Create Date: 2026-08-09 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "d0e1f2a3b4c5"
down_revision = "c9d0e1f2a3b4"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "third_party_checkins",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("condominium_id", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.Integer(), nullable=False),
        sa.Column("check_in", sa.DateTime(), nullable=False),
        sa.Column("check_out", sa.DateTime(), nullable=True),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(["condominium_id"], ["condominiums.id"]),
        sa.ForeignKeyConstraint(["worker_id"], ["third_party_workers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_third_party_checkins_check_in"), "third_party_checkins", ["check_in"], unique=False)
    op.create_index(op.f("ix_third_party_checkins_check_out"), "third_party_checkins", ["check_out"], unique=False)
    op.create_index(op.f("ix_third_party_checkins_condominium_id"), "third_party_checkins", ["condominium_id"], unique=False)
    op.create_index(op.f("ix_third_party_checkins_worker_id"), "third_party_checkins", ["worker_id"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_third_party_checkins_worker_id"), table_name="third_party_checkins")
    op.drop_index(op.f("ix_third_party_checkins_condominium_id"), table_name="third_party_checkins")
    op.drop_index(op.f("ix_third_party_checkins_check_out"), table_name="third_party_checkins")
    op.drop_index(op.f("ix_third_party_checkins_check_in"), table_name="third_party_checkins")
    op.drop_table("third_party_checkins")
