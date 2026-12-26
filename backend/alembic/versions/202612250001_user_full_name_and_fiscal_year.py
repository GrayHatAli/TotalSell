"""user full name and business profile fiscal year

Revision ID: 202612250001
Revises: 202612240001
Create Date: 2026-12-25 00:00:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "202612250001"
down_revision: str | None = "202612240001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("full_name", sa.String(length=200), nullable=True))
    op.add_column(
        "business_profile",
        sa.Column("fiscal_year", sa.Integer(), nullable=False, server_default="2026"),
    )


def downgrade() -> None:
    op.drop_column("business_profile", "fiscal_year")
    op.drop_column("users", "full_name")
