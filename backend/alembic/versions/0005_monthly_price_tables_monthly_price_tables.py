"""monthly price tables

Creates `monthly_price` (month-end close per ticker) and
`price_history_fetch` (last fetch time and found flag per ticker). Skips a
table that already exists, because prod environments bootstrapped with
SQLModel.metadata.create_all may already have it.

Revision ID: 0005_monthly_price_tables
Revises: 0004_account_monthly_contribution
Create Date: 2026-11-30
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0005_monthly_price_tables'
down_revision: Union[str, Sequence[str], None] = '0004_account_monthly_contribution'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(table: str) -> bool:
    inspector = sa.inspect(op.get_bind())
    return table in inspector.get_table_names()


def upgrade() -> None:
    if not _table_exists("monthly_price"):
        op.create_table(
            "monthly_price",
            sa.Column("code", sa.String(), nullable=False),
            sa.Column("month", sa.String(), nullable=False),
            sa.Column("close", sa.Float(), nullable=False),
            sa.PrimaryKeyConstraint("code", "month"),
        )
    if not _table_exists("price_history_fetch"):
        op.create_table(
            "price_history_fetch",
            sa.Column("code", sa.String(), nullable=False),
            sa.Column("fetched_at", sa.DateTime(), nullable=False),
            sa.Column("found", sa.Boolean(), nullable=False),
            sa.PrimaryKeyConstraint("code"),
        )


def downgrade() -> None:
    if _table_exists("price_history_fetch"):
        op.drop_table("price_history_fetch")
    if _table_exists("monthly_price"):
        op.drop_table("monthly_price")
