"""bank card numbers, supplier bank accounts and barcode lookup key

Revision ID: 202612280001
Revises: 202612250001
Create Date: 2026-12-28 00:00:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "202612280001"
down_revision: str | None = "202612250001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("bank_accounts", sa.Column("card_number", sa.String(length=50), nullable=True))
    op.add_column("business_profile", sa.Column("barcodenest_api_key", sa.String(length=255), nullable=True))

    op.create_table(
        "supplier_bank_accounts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("supplier_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("bank_name", sa.String(length=255), nullable=True),
        sa.Column("account_number", sa.String(length=50), nullable=True),
        sa.Column("iban", sa.String(length=34), nullable=True),
        sa.Column("card_number", sa.String(length=50), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_supplier_bank_accounts_supplier_id", "supplier_bank_accounts", ["supplier_id"])
    op.create_index("ix_supplier_bank_accounts_deleted_at", "supplier_bank_accounts", ["deleted_at"])

    with op.batch_alter_table("payments") as batch_op:
        batch_op.add_column(sa.Column("supplier_bank_account_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_payments_supplier_bank_account_id",
            "supplier_bank_accounts",
            ["supplier_bank_account_id"],
            ["id"],
            ondelete="SET NULL",
        )
    op.create_index("ix_payments_supplier_bank_account_id", "payments", ["supplier_bank_account_id"])


def downgrade() -> None:
    op.drop_index("ix_payments_supplier_bank_account_id", table_name="payments")
    with op.batch_alter_table("payments") as batch_op:
        batch_op.drop_constraint("fk_payments_supplier_bank_account_id", type_="foreignkey")
        batch_op.drop_column("supplier_bank_account_id")
    op.drop_index("ix_supplier_bank_accounts_deleted_at", table_name="supplier_bank_accounts")
    op.drop_index("ix_supplier_bank_accounts_supplier_id", table_name="supplier_bank_accounts")
    op.drop_table("supplier_bank_accounts")
    op.drop_column("business_profile", "barcodenest_api_key")
    op.drop_column("bank_accounts", "card_number")
