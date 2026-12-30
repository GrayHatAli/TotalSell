"""fiscal years with dates and close date

Revision ID: 202612290001
Revises: 202612280001
Create Date: 2026-12-29 23:59:00.000000
"""
from collections.abc import Sequence
from datetime import UTC, date, datetime

import sqlalchemy as sa
from alembic import op

revision: str = '202612290001'
down_revision: str | None = '202612280001'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


fiscal_years = sa.table(
    'fiscal_years',
    sa.column('title', sa.String),
    sa.column('start_date', sa.Date),
    sa.column('end_date', sa.Date),
    sa.column('lock_date', sa.DateTime(timezone=True)),
    sa.column('locked_by', sa.Integer),
    sa.column('created_at', sa.DateTime(timezone=True)),
    sa.column('updated_at', sa.DateTime(timezone=True)),
)
old_locks = sa.table(
    'fiscal_year_locks',
    sa.column('year', sa.Integer),
    sa.column('locked_by', sa.Integer),
    sa.column('created_at', sa.DateTime(timezone=True)),
    sa.column('updated_at', sa.DateTime(timezone=True)),
)
business_profile = sa.table('business_profile', sa.column('fiscal_year', sa.Integer))


def upgrade() -> None:
    op.create_table(
        'fiscal_years',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('start_date', sa.Date(), nullable=False),
        sa.Column('end_date', sa.Date(), nullable=False),
        sa.Column('lock_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('locked_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.ForeignKeyConstraint(['locked_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_fiscal_years_id'), 'fiscal_years', ['id'], unique=False)
    op.create_index(op.f('ix_fiscal_years_start_date'), 'fiscal_years', ['start_date'], unique=False)
    op.create_index(op.f('ix_fiscal_years_end_date'), 'fiscal_years', ['end_date'], unique=False)

    conn = op.get_bind()
    now = datetime.now(UTC)
    covered_years: set[int] = set()
    for lock in conn.execute(
        sa.select(old_locks.c.year, old_locks.c.locked_by, old_locks.c.created_at, old_locks.c.updated_at)
    ).all():
        conn.execute(
            fiscal_years.insert().values(
                title=f'Fiscal year {lock.year}',
                start_date=date(lock.year, 1, 1),
                end_date=date(lock.year, 12, 31),
                lock_date=lock.created_at,
                locked_by=lock.locked_by,
                created_at=lock.created_at,
                updated_at=lock.updated_at,
            )
        )
        covered_years.add(lock.year)

    for row in conn.execute(sa.select(business_profile.c.fiscal_year)).all():
        year = row.fiscal_year
        if not year or year in covered_years:
            continue
        conn.execute(
            fiscal_years.insert().values(
                title=f'Fiscal year {year}',
                start_date=date(year, 1, 1),
                end_date=date(year, 12, 31),
                lock_date=None,
                locked_by=None,
                created_at=now,
                updated_at=now,
            )
        )
        covered_years.add(year)

    op.drop_table('fiscal_year_locks')


def downgrade() -> None:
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

    conn = op.get_bind()
    for row in conn.execute(
        sa.select(
            fiscal_years.c.start_date,
            fiscal_years.c.locked_by,
            fiscal_years.c.lock_date,
            fiscal_years.c.created_at,
        ).where(fiscal_years.c.lock_date.is_not(None))
    ).all():
        conn.execute(
            old_locks.insert().values(
                year=row.start_date.year,
                locked_by=row.locked_by,
                created_at=row.lock_date or row.created_at,
                updated_at=row.lock_date or row.created_at,
            )
        )

    op.drop_index(op.f('ix_fiscal_years_end_date'), table_name='fiscal_years')
    op.drop_index(op.f('ix_fiscal_years_start_date'), table_name='fiscal_years')
    op.drop_index(op.f('ix_fiscal_years_id'), table_name='fiscal_years')
    op.drop_table('fiscal_years')
