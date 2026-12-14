"""fiscal year locks

Revision ID: 4c7a1e9b2d30
Revises: b7f2c9d4e6a1
Create Date: 2026-12-14 22:30:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '4c7a1e9b2d30'
down_revision: str | None = 'b7f2c9d4e6a1'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'fiscal_year_locks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('year', sa.Integer(), nullable=False),
        sa.Column('locked_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.ForeignKeyConstraint(['locked_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_fiscal_year_locks_id'), 'fiscal_year_locks', ['id'], unique=False)
    op.create_index(op.f('ix_fiscal_year_locks_year'), 'fiscal_year_locks', ['year'], unique=True)


def downgrade() -> None:
    op.drop_index(op.f('ix_fiscal_year_locks_year'), table_name='fiscal_year_locks')
    op.drop_index(op.f('ix_fiscal_year_locks_id'), table_name='fiscal_year_locks')
    op.drop_table('fiscal_year_locks')
