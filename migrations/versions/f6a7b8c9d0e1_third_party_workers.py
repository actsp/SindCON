"""third party workers

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-08-09 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "f6a7b8c9d0e1"
down_revision = "e5f6a7b8c9d0"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "third_party_workers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("condominium_id", sa.Integer(), nullable=False),
        sa.Column("provider_name", sa.String(length=160), nullable=False),
        sa.Column("entry_time", sa.Time(), nullable=True),
        sa.Column("exit_time", sa.Time(), nullable=True),
        sa.Column("service_type", sa.String(length=40), nullable=False),
        sa.Column("supplier_id", sa.Integer(), nullable=True),
        sa.Column("observation", sa.Text(), nullable=True),
        sa.Column("works_monday", sa.Boolean(), nullable=False),
        sa.Column("works_tuesday", sa.Boolean(), nullable=False),
        sa.Column("works_wednesday", sa.Boolean(), nullable=False),
        sa.Column("works_thursday", sa.Boolean(), nullable=False),
        sa.Column("works_friday", sa.Boolean(), nullable=False),
        sa.Column("works_saturday", sa.Boolean(), nullable=False),
        sa.Column("works_sunday", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["condominium_id"], ["condominiums.id"]),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_third_party_workers_condominium_id"), "third_party_workers", ["condominium_id"], unique=False)
    op.create_index(op.f("ix_third_party_workers_service_type"), "third_party_workers", ["service_type"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_third_party_workers_service_type"), table_name="third_party_workers")
    op.drop_index(op.f("ix_third_party_workers_condominium_id"), table_name="third_party_workers")
    op.drop_table("third_party_workers")
