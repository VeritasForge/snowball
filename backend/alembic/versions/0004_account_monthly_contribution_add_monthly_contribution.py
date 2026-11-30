"""add account.monthly_contribution

Adds a NOT NULL FLOAT `monthly_contribution` column (server default 0) to
`account`. Skips when the column already exists, because prod environments
bootstrapped with SQLModel.metadata.create_all may already have it.

Revision ID: 0004_account_monthly_contribution
Revises: 0003_preset_tables
Create Date: 2026-11-30
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0004_account_monthly_contribution'
down_revision: Union[str, Sequence[str], None] = '0003_preset_tables'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _account_has_column() -> bool:
    inspector = sa.inspect(op.get_bind())
    return "monthly_contribution" in {
        c["name"] for c in inspector.get_columns("account")
    }


def upgrade() -> None:
    if _account_has_column():
        return
    with op.batch_alter_table("account") as batch_op:
        batch_op.add_column(
            sa.Column(
                "monthly_contribution", sa.Float(), nullable=False,
                server_default="0",
            )
        )


def downgrade() -> None:
    if not _account_has_column():
        return
    with op.batch_alter_table("account") as batch_op:
        batch_op.drop_column("monthly_contribution")
