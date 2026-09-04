"""facial persistent lgpd

Revision ID: f8a9b0c1d2e3
Revises: e7f8a9b0c1d2
Create Date: 2026-08-18 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "f8a9b0c1d2e3"
down_revision = "e7f8a9b0c1d2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "facial_guests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("condominium_id", sa.Integer(), nullable=True),
        sa.Column("public_id", sa.String(length=36), nullable=False),
        sa.Column("worker_id", sa.Integer(), nullable=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("email", sa.String(length=160), nullable=False),
        sa.Column("cpf", sa.String(length=20), nullable=False),
        sa.Column("photo_protected", sa.Text(), nullable=False),
        sa.Column("consent_accepted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("consent_version", sa.String(length=30), nullable=False, server_default="LGPD-FACIAL-1.0"),
        sa.Column("consent_ip_address", sa.String(length=64), nullable=True),
        sa.Column("consent_user_agent", sa.String(length=255), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["worker_id"], ["third_party_workers.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("public_id"),
    )
    op.create_index(op.f("ix_facial_guests_active"), "facial_guests", ["active"], unique=False)
    op.create_index(op.f("ix_facial_guests_condominium_id"), "facial_guests", ["condominium_id"], unique=False)
    op.create_index(op.f("ix_facial_guests_cpf"), "facial_guests", ["cpf"], unique=False)
    op.create_index(op.f("ix_facial_guests_email"), "facial_guests", ["email"], unique=False)
    op.create_index(op.f("ix_facial_guests_public_id"), "facial_guests", ["public_id"], unique=True)
    op.create_index(op.f("ix_facial_guests_worker_id"), "facial_guests", ["worker_id"], unique=False)

    op.create_table(
        "facial_access_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("condominium_id", sa.Integer(), nullable=True),
        sa.Column("facial_guest_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("confidence", sa.Numeric(7, 4), nullable=True),
        sa.Column("source", sa.String(length=60), nullable=False, server_default="facial"),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=255), nullable=True),
        sa.ForeignKeyConstraint(["facial_guest_id"], ["facial_guests.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_facial_access_logs_condominium_id"), "facial_access_logs", ["condominium_id"], unique=False)
    op.create_index(op.f("ix_facial_access_logs_facial_guest_id"), "facial_access_logs", ["facial_guest_id"], unique=False)
    op.create_index(op.f("ix_facial_access_logs_status"), "facial_access_logs", ["status"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_facial_access_logs_status"), table_name="facial_access_logs")
    op.drop_index(op.f("ix_facial_access_logs_facial_guest_id"), table_name="facial_access_logs")
    op.drop_index(op.f("ix_facial_access_logs_condominium_id"), table_name="facial_access_logs")
    op.drop_table("facial_access_logs")
    op.drop_index(op.f("ix_facial_guests_worker_id"), table_name="facial_guests")
    op.drop_index(op.f("ix_facial_guests_public_id"), table_name="facial_guests")
    op.drop_index(op.f("ix_facial_guests_email"), table_name="facial_guests")
    op.drop_index(op.f("ix_facial_guests_cpf"), table_name="facial_guests")
    op.drop_index(op.f("ix_facial_guests_condominium_id"), table_name="facial_guests")
    op.drop_index(op.f("ix_facial_guests_active"), table_name="facial_guests")
    op.drop_table("facial_guests")
