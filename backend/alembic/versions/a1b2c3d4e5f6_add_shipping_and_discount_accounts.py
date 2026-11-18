"""add shipping expense and purchase discounts accounts

Purchase invoices with shipping or discounts now post dedicated journal
lines (shipping expense and a contra-expense purchase-discounts account).
Existing databases need these accounts before they can post such invoices,
so insert them here as well as in ``app.seed``.

Revision ID: a1b2c3d4e5f6
Revises: f3b7d8e9c1a2
Create Date: 2026-11-18 00:00:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: str | None = "f3b7d8e9c1a2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


ACCOUNTS = (
    ("5230", "Shipping Expense"),
    ("5300", "Purchase Discounts"),
)


def upgrade() -> None:
    for code, name in ACCOUNTS:
        op.execute(
            sa.text(
                """
                INSERT INTO accounts
                    (code, name, account_type, parent_id, is_active, created_at, updated_at)
                SELECT :code, :name, 'EXPENSE', NULL, TRUE, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                WHERE NOT EXISTS (SELECT 1 FROM accounts WHERE code = :code)
                """
            ).bindparams(code=code, name=name)
        )


def downgrade() -> None:
    op.execute(
        sa.text(
            """
            DELETE FROM accounts
            WHERE code IN ('5230', '5300')
              AND NOT EXISTS (
                  SELECT 1 FROM journal_lines WHERE journal_lines.account_id = accounts.id
              )
            """
        )
    )
