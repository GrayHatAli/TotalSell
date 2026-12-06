"""purchase returns (supplier credit notes)

Revision ID: b7f2c9d4e6a1
Revises: a1b2c3d4e5f6
Create Date: 2026-12-06 10:00:00.000000

Phase 2 gap: purchases could be posted but never reversed. A purchase return
consumes the original invoice's FIFO lots and reverses the purchase journal.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'b7f2c9d4e6a1'
down_revision: str | None = 'a1b2c3d4e5f6'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'purchase_returns',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('number', sa.String(length=50), nullable=False),
        sa.Column('purchase_invoice_id', sa.Integer(), nullable=False),
        sa.Column('date', sa.DateTime(timezone=True), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('subtotal', sa.Numeric(precision=15, scale=2), nullable=False, server_default='0'),
        sa.Column('tax_amount', sa.Numeric(precision=15, scale=2), nullable=False, server_default='0'),
        sa.Column('total', sa.Numeric(precision=15, scale=2), nullable=False, server_default='0'),
        sa.Column('journal_entry_id', sa.Integer(), nullable=True),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.ForeignKeyConstraint(['purchase_invoice_id'], ['purchase_invoices.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['journal_entry_id'], ['journal_entries.id']),
        sa.ForeignKeyConstraint(['created_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_purchase_returns_id'), 'purchase_returns', ['id'], unique=False)
    op.create_index(op.f('ix_purchase_returns_number'), 'purchase_returns', ['number'], unique=True)
    op.create_index(op.f('ix_purchase_returns_purchase_invoice_id'), 'purchase_returns', ['purchase_invoice_id'], unique=False)
    op.create_index(op.f('ix_purchase_returns_date'), 'purchase_returns', ['date'], unique=False)

    op.create_table(
        'purchase_return_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('return_id', sa.Integer(), nullable=False),
        sa.Column('product_id', sa.Integer(), nullable=True),
        sa.Column('quantity', sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column('unit_cost', sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column('tax_pct', sa.Numeric(precision=5, scale=2), nullable=False, server_default='0'),
        sa.Column('line_total', sa.Numeric(precision=15, scale=2), nullable=False, server_default='0'),
        sa.ForeignKeyConstraint(['return_id'], ['purchase_returns.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_purchase_return_items_id'), 'purchase_return_items', ['id'], unique=False)
    op.create_index(op.f('ix_purchase_return_items_return_id'), 'purchase_return_items', ['return_id'], unique=False)
    op.create_index(op.f('ix_purchase_return_items_product_id'), 'purchase_return_items', ['product_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_purchase_return_items_product_id'), table_name='purchase_return_items')
    op.drop_index(op.f('ix_purchase_return_items_return_id'), table_name='purchase_return_items')
    op.drop_index(op.f('ix_purchase_return_items_id'), table_name='purchase_return_items')
    op.drop_table('purchase_return_items')
    op.drop_index(op.f('ix_purchase_returns_date'), table_name='purchase_returns')
    op.drop_index(op.f('ix_purchase_returns_purchase_invoice_id'), table_name='purchase_returns')
    op.drop_index(op.f('ix_purchase_returns_number'), table_name='purchase_returns')
    op.drop_index(op.f('ix_purchase_returns_id'), table_name='purchase_returns')
    op.drop_table('purchase_returns')
