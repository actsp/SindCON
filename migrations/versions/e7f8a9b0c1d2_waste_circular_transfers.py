"""waste circular transfers

Revision ID: e7f8a9b0c1d2
Revises: e2f3a4b5c6d7
Create Date: 2026-08-15 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "e7f8a9b0c1d2"
down_revision = "e2f3a4b5c6d7"
branch_labels = None
depends_on = None


def has_table(table_name):
    return inspect(op.get_bind()).has_table(table_name)


def has_column(table_name, column_name):
    columns = inspect(op.get_bind()).get_columns(table_name)
    return any(column["name"] == column_name for column in columns)


def upgrade():
    if has_table("waste_records") and not has_column("waste_records", "history"):
        with op.batch_alter_table("waste_records") as batch_op:
            batch_op.add_column(sa.Column("history", sa.Text(), nullable=True))

    if has_table("waste_circular_transfers"):
        return

    op.create_table(
        "waste_circular_transfers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("source_record_id", sa.Integer(), nullable=False),
        sa.Column("source_condominium_id", sa.Integer(), nullable=False),
        sa.Column("destination_condominium_id", sa.Integer(), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column("quantity", sa.Numeric(12, 2), nullable=False),
        sa.Column("purpose_destination", sa.String(length=180), nullable=True),
        sa.Column("transfer_date", sa.Date(), nullable=False),
        sa.Column("transfer_time", sa.Time(), nullable=False),
        sa.Column("source_quantity_before", sa.Numeric(12, 2), nullable=False),
        sa.Column("source_quantity_after", sa.Numeric(12, 2), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("history", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["destination_condominium_id"], ["condominiums.id"]),
        sa.ForeignKeyConstraint(["source_condominium_id"], ["condominiums.id"]),
        sa.ForeignKeyConstraint(["source_record_id"], ["waste_records.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_waste_circular_transfers_destination_condominium_id"), "waste_circular_transfers", ["destination_condominium_id"], unique=False)
    op.create_index(op.f("ix_waste_circular_transfers_source_condominium_id"), "waste_circular_transfers", ["source_condominium_id"], unique=False)
    op.create_index(op.f("ix_waste_circular_transfers_source_record_id"), "waste_circular_transfers", ["source_record_id"], unique=False)
    op.create_index(op.f("ix_waste_circular_transfers_status"), "waste_circular_transfers", ["status"], unique=False)
    op.create_index(op.f("ix_waste_circular_transfers_transfer_date"), "waste_circular_transfers", ["transfer_date"], unique=False)


def downgrade():
    if has_table("waste_circular_transfers"):
        op.drop_index(op.f("ix_waste_circular_transfers_transfer_date"), table_name="waste_circular_transfers")
        op.drop_index(op.f("ix_waste_circular_transfers_status"), table_name="waste_circular_transfers")
        op.drop_index(op.f("ix_waste_circular_transfers_source_record_id"), table_name="waste_circular_transfers")
        op.drop_index(op.f("ix_waste_circular_transfers_source_condominium_id"), table_name="waste_circular_transfers")
        op.drop_index(op.f("ix_waste_circular_transfers_destination_condominium_id"), table_name="waste_circular_transfers")
        op.drop_table("waste_circular_transfers")

    if has_table("waste_records") and has_column("waste_records", "history"):
        with op.batch_alter_table("waste_records") as batch_op:
            batch_op.drop_column("history")
