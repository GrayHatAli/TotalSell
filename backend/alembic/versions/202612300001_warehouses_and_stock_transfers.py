"""warehouses, stock transfers and automatic transfer settings

Revision ID: 202612300001
Revises: 202612290001
Create Date: 2026-12-30 00:00:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "202612300001"
down_revision: str | None = "202612290001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "warehouses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_warehouses_name", "warehouses", ["name"])
    op.create_index("ix_warehouses_code", "warehouses", ["code"])
    op.create_index("ix_warehouses_active", "warehouses", ["active"])
    op.create_index("ix_warehouses_deleted_at", "warehouses", ["deleted_at"])

    op.create_table(
        "stock_transfers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("number", sa.String(length=50), nullable=False),
        sa.Column("transfer_type", sa.String(length=10), nullable=False),
        sa.Column("date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("warehouse_id", sa.Integer(), nullable=False),
        sa.Column("source_type", sa.String(length=30), nullable=False, server_default="MANUAL"),
        sa.Column("source_id", sa.Integer(), nullable=True),
        sa.Column("reference_number", sa.String(length=100), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("journal_entry_id", sa.Integer(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.ForeignKeyConstraint(["warehouse_id"], ["warehouses.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["journal_entry_id"], ["journal_entries.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_stock_transfers_number", "stock_transfers", ["number"], unique=True)
    op.create_index("ix_stock_transfers_transfer_type", "stock_transfers", ["transfer_type"])
    op.create_index("ix_stock_transfers_date", "stock_transfers", ["date"])
    op.create_index("ix_stock_transfers_warehouse_id", "stock_transfers", ["warehouse_id"])
    op.create_index("ix_stock_transfers_source_type", "stock_transfers", ["source_type"])
    op.create_index("ix_stock_transfers_source_id", "stock_transfers", ["source_id"])

    op.create_table(
        "stock_transfer_items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("transfer_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=True),
        sa.Column("quantity", sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column("unit_cost", sa.Numeric(precision=15, scale=2), nullable=False, server_default="0"),
        sa.Column("batch_number", sa.String(length=100), nullable=True),
        sa.Column("expiry_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["transfer_id"], ["stock_transfers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_stock_transfer_items_transfer_id", "stock_transfer_items", ["transfer_id"])
    op.create_index("ix_stock_transfer_items_product_id", "stock_transfer_items", ["product_id"])

    op.add_column(
        "business_profile",
        sa.Column("auto_stock_in_from_purchases", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "business_profile",
        sa.Column("auto_stock_out_from_sales", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    op.drop_column("business_profile", "auto_stock_out_from_sales")
    op.drop_column("business_profile", "auto_stock_in_from_purchases")
    op.drop_index("ix_stock_transfer_items_product_id", table_name="stock_transfer_items")
    op.drop_index("ix_stock_transfer_items_transfer_id", table_name="stock_transfer_items")
    op.drop_table("stock_transfer_items")
    op.drop_index("ix_stock_transfers_source_id", table_name="stock_transfers")
    op.drop_index("ix_stock_transfers_source_type", table_name="stock_transfers")
    op.drop_index("ix_stock_transfers_warehouse_id", table_name="stock_transfers")
    op.drop_index("ix_stock_transfers_date", table_name="stock_transfers")
    op.drop_index("ix_stock_transfers_transfer_type", table_name="stock_transfers")
    op.drop_index("ix_stock_transfers_number", table_name="stock_transfers")
    op.drop_table("stock_transfers")
    op.drop_index("ix_warehouses_deleted_at", table_name="warehouses")
    op.drop_index("ix_warehouses_active", table_name="warehouses")
    op.drop_index("ix_warehouses_code", table_name="warehouses")
    op.drop_index("ix_warehouses_name", table_name="warehouses")
    op.drop_table("warehouses")
