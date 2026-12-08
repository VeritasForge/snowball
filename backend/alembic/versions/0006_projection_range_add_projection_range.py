"""add account.projection_interval_years and account.projection_end_years

Adds two NOT NULL INTEGER columns to `account` (server defaults 10 and 30,
the current 10/20/30-year screen) with value checks: interval in (2, 5, 10),
end year between 1 and 50. Skips when the columns already exist, because prod
environments bootstrapped with SQLModel.metadata.create_all may already have
them.

Revision ID: 0006_projection_range
Revises: 0005_monthly_price_tables
Create Date: 2026-12-09
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = '0006_projection_range'
down_revision: str | Sequence[str] | None = '0005_monthly_price_tables'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _account_has_column() -> bool:
    inspector = sa.inspect(op.get_bind())
    return "projection_interval_years" in {
        c["name"] for c in inspector.get_columns("account")
    }


def upgrade() -> None:
    if _account_has_column():
        return
    with op.batch_alter_table("account") as batch_op:
        batch_op.add_column(
            sa.Column(
                "projection_interval_years", sa.Integer(), nullable=False,
                server_default="10",
            )
        )
        batch_op.add_column(
            sa.Column(
                "projection_end_years", sa.Integer(), nullable=False,
                server_default="30",
            )
        )
        batch_op.create_check_constraint(
            "ck_account_projection_interval",
            "projection_interval_years IN (2, 5, 10)",
        )
        batch_op.create_check_constraint(
            "ck_account_projection_end_years",
            "projection_end_years BETWEEN 1 AND 50",
        )


def downgrade() -> None:
    if not _account_has_column():
        return
    with op.batch_alter_table("account") as batch_op:
        batch_op.drop_constraint("ck_account_projection_end_years", type_="check")
        batch_op.drop_constraint("ck_account_projection_interval", type_="check")
        batch_op.drop_column("projection_end_years")
        batch_op.drop_column("projection_interval_years")
