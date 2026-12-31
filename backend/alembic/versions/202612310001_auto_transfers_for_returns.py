"""automatic transfer settings for sale and purchase returns

Revision ID: 202612310001
Revises: 202612300001
Create Date: 2026-12-31 00:00:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "202612310001"
down_revision: str | None = "202612300001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "business_profile",
        sa.Column(
            "auto_stock_in_from_sale_returns",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.add_column(
        "business_profile",
        sa.Column(
            "auto_stock_out_from_purchase_returns",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )


def downgrade() -> None:
    op.drop_column("business_profile", "auto_stock_out_from_purchase_returns")
    op.drop_column("business_profile", "auto_stock_in_from_sale_returns")
