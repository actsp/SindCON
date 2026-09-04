"""managed documents

Revision ID: d4e8f1a2b3c4
Revises: c8e4f2a6b9d0
Create Date: 2026-08-04 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "d4e8f1a2b3c4"
down_revision = "c8e4f2a6b9d0"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "managed_documents",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("condominium_id", sa.Integer(), nullable=False),
        sa.Column("traceability_id", sa.String(length=40), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("original_name", sa.String(length=255), nullable=True),
        sa.Column("original_path", sa.Text(), nullable=True),
        sa.Column("stored_path", sa.Text(), nullable=False),
        sa.Column("thumbnail_path", sa.Text(), nullable=True),
        sa.Column("extension", sa.String(length=20), nullable=False),
        sa.Column("document_type", sa.String(length=40), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("storage_location", sa.String(length=255), nullable=True),
        sa.Column("tags", sa.String(length=600), nullable=True),
        sa.Column("indexed_at", sa.DateTime(), nullable=True),
        sa.Column("last_viewed_at", sa.DateTime(), nullable=True),
        sa.Column("uploaded_by_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["condominium_id"], ["condominiums.id"]),
        sa.ForeignKeyConstraint(["uploaded_by_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("traceability_id"),
    )
    op.create_index(op.f("ix_managed_documents_condominium_id"), "managed_documents", ["condominium_id"], unique=False)
    op.create_index(op.f("ix_managed_documents_document_type"), "managed_documents", ["document_type"], unique=False)
    op.create_index(op.f("ix_managed_documents_extension"), "managed_documents", ["extension"], unique=False)
    op.create_index(op.f("ix_managed_documents_filename"), "managed_documents", ["filename"], unique=False)
    op.create_index(op.f("ix_managed_documents_sha256"), "managed_documents", ["sha256"], unique=False)
    op.create_index(op.f("ix_managed_documents_storage_location"), "managed_documents", ["storage_location"], unique=False)
    op.create_index(op.f("ix_managed_documents_tags"), "managed_documents", ["tags"], unique=False)
    op.create_index(op.f("ix_managed_documents_title"), "managed_documents", ["title"], unique=False)
    op.create_index(op.f("ix_managed_documents_traceability_id"), "managed_documents", ["traceability_id"], unique=True)


def downgrade():
    op.drop_index(op.f("ix_managed_documents_traceability_id"), table_name="managed_documents")
    op.drop_index(op.f("ix_managed_documents_title"), table_name="managed_documents")
    op.drop_index(op.f("ix_managed_documents_tags"), table_name="managed_documents")
    op.drop_index(op.f("ix_managed_documents_storage_location"), table_name="managed_documents")
    op.drop_index(op.f("ix_managed_documents_sha256"), table_name="managed_documents")
    op.drop_index(op.f("ix_managed_documents_filename"), table_name="managed_documents")
    op.drop_index(op.f("ix_managed_documents_extension"), table_name="managed_documents")
    op.drop_index(op.f("ix_managed_documents_document_type"), table_name="managed_documents")
    op.drop_index(op.f("ix_managed_documents_condominium_id"), table_name="managed_documents")
    op.drop_table("managed_documents")
