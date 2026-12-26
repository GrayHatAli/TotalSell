"""product price history (purchase and sale price over time)

Revision ID: 202612240001
Revises: 202612230001
Create Date: 2026-12-24 00:00:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "202612240001"
down_revision: str | None = "202612230001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "product_price_history",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("price_type", sa.String(length=10), nullable=False),
        sa.Column("price", sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column("source_type", sa.String(length=50), nullable=False, server_default="MANUAL"),
        sa.Column("source_id", sa.Integer(), nullable=True),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_product_price_history_id"), "product_price_history", ["id"], unique=False)
    op.create_index(op.f("ix_product_price_history_product_id"), "product_price_history", ["product_id"], unique=False)
    op.create_index(op.f("ix_product_price_history_price_type"), "product_price_history", ["price_type"], unique=False)
    op.create_index(op.f("ix_product_price_history_effective_at"), "product_price_history", ["effective_at"], unique=False)

    # Backfill existing prices so reports work right after the upgrade.
    op.execute(
        sa.text(
            "INSERT INTO product_price_history "
            "(product_id, price_type, price, source_type, source_id, effective_at, created_at, updated_at) "
            "SELECT id, 'purchase', cost_price, 'PRODUCT_CREATE', NULL, created_at, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP "
            "FROM products WHERE cost_price IS NOT NULL"
        )
    )
    op.execute(
        sa.text(
            "INSERT INTO product_price_history "
            "(product_id, price_type, price, source_type, source_id, effective_at, created_at, updated_at) "
            "SELECT id, 'sale', sale_price, 'PRODUCT_CREATE', NULL, created_at, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP "
            "FROM products WHERE sale_price IS NOT NULL"
        )
    )
    op.execute(
        sa.text(
            "INSERT INTO product_price_history "
            "(product_id, price_type, price, source_type, source_id, effective_at, created_at, updated_at) "
            "SELECT pi.product_id, 'purchase', pi.unit_cost, 'PURCHASE_INVOICE', pi.invoice_id, inv.date, "
            "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP "
            "FROM purchase_items pi JOIN purchase_invoices inv ON inv.id = pi.invoice_id "
            "WHERE pi.product_id IS NOT NULL"
        )
    )
    op.execute(
        sa.text(
            "INSERT INTO product_price_history "
            "(product_id, price_type, price, source_type, source_id, effective_at, created_at, updated_at) "
            "SELECT si.product_id, 'sale', si.unit_price, 'SALE_INVOICE', si.invoice_id, inv.date, "
            "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP "
            "FROM sale_items si JOIN sale_invoices inv ON inv.id = si.invoice_id "
            "WHERE si.product_id IS NOT NULL"
        )
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_product_price_history_effective_at"), table_name="product_price_history")
    op.drop_index(op.f("ix_product_price_history_price_type"), table_name="product_price_history")
    op.drop_index(op.f("ix_product_price_history_product_id"), table_name="product_price_history")
    op.drop_index(op.f("ix_product_price_history_id"), table_name="product_price_history")
    op.drop_table("product_price_history")
