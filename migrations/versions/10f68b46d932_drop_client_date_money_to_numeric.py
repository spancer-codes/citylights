"""drop client_date, money to numeric

Revision ID: 10f68b46d932
Revises: 568332ba7071
Create Date: 2026-11-20 15:08:29.565723

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '10f68b46d932'
down_revision: Union[str, Sequence[str], None] = '568332ba7071'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PRESERVE_CLIENT_DATE = False

TZ = "Africa/Harare"
MONEY = sa.Numeric(12, 2)

def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass

# If True, rows where client_date (read as Harare local time) falls on a different
# calendar day from created_at get created_at overwritten with client_date before
# the column is dropped. Leave False to just drop the column.


# Percentages and quantities stay Float; only currency amounts are listed here.
MONEY_COLUMNS = {
    "quotes": ["subtotal", "tax", "discount", "total_amount", "labour_total"],
    "quote_items": ["unit_cost", "unit_price_ex_vat", "unit_price_inc_vat", "line_total"],
    "invoices": [
        "subtotal", "tax", "discount", "total_amount",
        "labour_total", "total_markup_profit",
    ],
    "invoice_items": [
        "unit_cost", "unit_price_ex_vat", "unit_price_inc_vat",
        "mark_up_percentage_profit", "line_total",
    ],
    "invoice_payments": ["amount"],
    "ai_generated_quotes": ["subtotal", "tax", "discount", "total"],
}


def upgrade():
    conn = op.get_bind()

    # 1. client_date -> created_at (dropping the column also drops its index)
    for table in ("quotes", "invoices"):
        differing = conn.execute(sa.text(
            f"SELECT count(*) FROM {table} "
            f"WHERE client_date IS NOT NULL "
            f"AND (created_at AT TIME ZONE '{TZ}')::date <> client_date::date"
        )).scalar()
        print(f"[{table}] rows where client_date differs from created_at: {differing}")

        if PRESERVE_CLIENT_DATE and differing:
            conn.execute(sa.text(
                f"UPDATE {table} SET created_at = client_date AT TIME ZONE '{TZ}' "
                f"WHERE client_date IS NOT NULL "
                f"AND (created_at AT TIME ZONE '{TZ}')::date <> client_date::date"
            ))

        op.drop_column(table, "client_date")

    # quotes.created_at is now the date column, so index it (invoices already has one)
    op.create_index("ix_quotes_created_at", "quotes", ["created_at"])

    # 2. Float -> Numeric(12, 2)
    for table, columns in MONEY_COLUMNS.items():
        for col in columns:
            op.alter_column(
                table,
                col,
                type_=MONEY,
                existing_type=sa.Float(),
                postgresql_using=f"round({col}::numeric, 2)",
            )


def downgrade():
    # 2. Numeric -> Float
    for table, columns in MONEY_COLUMNS.items():
        for col in columns:
            op.alter_column(
                table,
                col,
                type_=sa.Float(),
                existing_type=MONEY,
                postgresql_using=f"{col}::double precision",
            )

    op.drop_index("ix_quotes_created_at", table_name="quotes")

    # 1. Restore client_date, filled from created_at (Harare local time)
    conn = op.get_bind()
    for table in ("quotes", "invoices"):
        op.add_column(table, sa.Column("client_date", sa.DateTime(), nullable=True))
        conn.execute(sa.text(
            f"UPDATE {table} SET client_date = created_at AT TIME ZONE '{TZ}'"
        ))
        op.create_index(f"ix_{table}_client_date", table, ["client_date"])

