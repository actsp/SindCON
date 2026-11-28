"""purchase quote cache

Revision ID: a1b2c3d4e5f6
Revises: f8a9b0c1d2e3
"""
from alembic import op
import sqlalchemy as sa


revision = "a1b2c3d4e5f6"
down_revision = "f8a9b0c1d2e3"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "purchase_quote_cache",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("condominium_id", sa.Integer(), nullable=False),
        sa.Column("query_key", sa.String(length=255), nullable=False),
        sa.Column("query_title", sa.String(length=180), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["condominium_id"], ["condominiums.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("condominium_id", "query_key", name="uq_purchase_quote_cache_tenant_query"),
    )
    op.create_index("ix_purchase_quote_cache_condominium_id", "purchase_quote_cache", ["condominium_id"])


def downgrade():
    op.drop_index("ix_purchase_quote_cache_condominium_id", table_name="purchase_quote_cache")
    op.drop_table("purchase_quote_cache")
