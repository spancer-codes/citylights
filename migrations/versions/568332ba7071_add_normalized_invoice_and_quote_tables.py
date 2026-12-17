"""Normalize quotes, invoices and customers

Revision ID: 568332ba7071
Revises: 37dd9cb43726
"""

import json
from datetime import datetime

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "568332ba7071"
down_revision = "37dd9cb43726"
branch_labels = None
depends_on = None


def parse_json(value):
    """Accept PostgreSQL JSON dictionaries or JSON strings."""
    if isinstance(value, dict):
        return value

    if isinstance(value, str):
        try:
            result = json.loads(value)
            return result if isinstance(result, dict) else {}
        except (json.JSONDecodeError, TypeError):
            return {}

    return {}


def number(value):
    """Convert a value to float without inventing missing values."""
    if value is None or value == "":
        return None

    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def customer_key(name, address):
    """Normalize customer identity for deduplication."""
    return (
        (name or "").strip().casefold(),
        (address or "").strip().casefold()
    )


def is_labour(description):
    description = (description or "").strip().casefold()
    return "labour" in description or "labor" in description


def upgrade():
    conn = op.get_bind()

    # ---------------------------------------------------------
    # 1. CREATE CLIENTS
    # ---------------------------------------------------------

    op.create_table(
        "clients",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("client_name", sa.String(), nullable=False),
        sa.Column("client_address", sa.String(), nullable=True),
        sa.Column("phone", sa.String(), nullable=True),
        sa.Column("email", sa.String(), nullable=True),
        sa.Column("markup_percentage", sa.Float(), nullable=True),
        sa.Column("labour_rate", sa.Float(), nullable=True),
        sa.Column("labour_discount", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint(
            "client_name",
            "client_address",
            name="uq_client_name_address"
        )
    )

    op.create_index(
        "ix_clients_client_name",
        "clients",
        ["client_name"]
    )

    # ---------------------------------------------------------
    # 2. ADD NEW QUOTE AND INVOICE COLUMNS
    # ---------------------------------------------------------

    # Quotes
    op.add_column(
        "quotes",
        sa.Column("client_id", sa.Integer(), nullable=True)
    )
    op.add_column(
        "quotes",
        sa.Column("quote_type", sa.String(), nullable=True)
    )
    op.add_column(
        "quotes",
        sa.Column("subtotal", sa.Float(), nullable=True)
    )
    op.add_column(
        "quotes",
        sa.Column("tax", sa.Float(), nullable=True)
    )
    op.add_column(
        "quotes",
        sa.Column("discount", sa.Float(), nullable=True)
    )
    op.add_column(
        "quotes",
        sa.Column("labour_hours", sa.Float(), nullable=True)
    )
    op.add_column(
        "quotes",
        sa.Column("labour_total", sa.Float(), nullable=True)
    )

    # Invoices
    op.add_column(
        "invoices",
        sa.Column("client_id", sa.Integer(), nullable=True)
    )
    op.add_column(
        "invoices",
        sa.Column("subtotal", sa.Float(), nullable=True)
    )
    op.add_column(
        "invoices",
        sa.Column("tax", sa.Float(), nullable=True)
    )
    op.add_column(
        "invoices",
        sa.Column("discount", sa.Float(), nullable=True)
    )
    op.add_column(
        "invoices",
        sa.Column("labour_hours", sa.Float(), nullable=True)
    )
    op.add_column(
        "invoices",
        sa.Column("labour_total", sa.Float(), nullable=True)
    )
    op.add_column(
        "invoices",
        sa.Column("total_markup_profit", sa.Float(), nullable=True)
    )

    # ---------------------------------------------------------
    # 3. READ EXISTING RECORDS
    # ---------------------------------------------------------

    quote_rows = conn.execute(
        sa.text("""
            SELECT id, client_name, client_address,
                   client_date, created_at, updated_at, quote_data
            FROM quotes
        """)
    ).mappings().all()

    invoice_rows = conn.execute(
        sa.text("""
            SELECT id, client_name, client_number, client_address,
                   client_date, created_at, invoice_data
            FROM invoices
        """)
    ).mappings().all()

    # ---------------------------------------------------------
    # 4. COLLECT AND DEDUPLICATE CUSTOMERS
    # ---------------------------------------------------------

    customers = {}

    def collect_customer(
        name,
        address,
        phone=None,
        markup=None,
        created_at=None,
        updated_at=None
    ):
        if not name or not str(name).strip():
            return None

        name = str(name).strip()
        address = str(address).strip() if address else None

        key = customer_key(name, address)

        if key not in customers:
            customers[key] = {
                "client_name": name,
                "client_address": address,
                "phone": phone,
                "email": None,
                "markup_percentage": None,
                "labour_rate": None,
                "labour_discount": None,
                "created_at": created_at or datetime.utcnow(),
                "updated_at": updated_at or datetime.utcnow(),
                "_markup_date": None
            }

        customer = customers[key]

        if not customer["phone"] and phone:
            customer["phone"] = str(phone)

        if created_at and created_at < customer["created_at"]:
            customer["created_at"] = created_at

        if updated_at and updated_at > customer["updated_at"]:
            customer["updated_at"] = updated_at

        # Keep the most recent historical customer markup.
        if markup is not None:
            markup_date = created_at or datetime.min

            if (
                customer["_markup_date"] is None
                or markup_date >= customer["_markup_date"]
            ):
                customer["markup_percentage"] = markup
                customer["_markup_date"] = markup_date

        return key

    quote_keys = {}
    invoice_keys = {}

    for row in quote_rows:
        data = parse_json(row["quote_data"])

        name = row["client_name"] or data.get("client_name")
        address = row["client_address"] or data.get("client_address")

        quote_keys[row["id"]] = collect_customer(
            name=name,
            address=address,
            created_at=row["created_at"],
            updated_at=row["updated_at"]
        )

    for row in invoice_rows:
        data = parse_json(row["invoice_data"])

        name = row["client_name"] or data.get("client_name")
        address = row["client_address"] or data.get("client_address")
        phone = row["client_number"] or data.get("client_number")
        markup = number(data.get("client_rate"))

        invoice_keys[row["id"]] = collect_customer(
            name=name,
            address=address,
            phone=phone,
            markup=markup,
            created_at=row["created_at"],
            updated_at=row["created_at"]
        )

    # ---------------------------------------------------------
    # 5. INSERT CUSTOMERS
    # ---------------------------------------------------------

    clients_table = sa.Table(
        "clients",
        sa.MetaData(),
        autoload_with=conn
    )

    client_ids = {}

    for key, customer in customers.items():
        customer.pop("_markup_date", None)

        result = conn.execute(
            clients_table.insert()
            .values(**customer)
            .returning(clients_table.c.id)
        )

        client_ids[key] = result.scalar_one()

    # ---------------------------------------------------------
    # 6. CREATE NORMALIZED ITEM AND PAYMENT TABLES
    # ---------------------------------------------------------

    op.create_table(
        "quote_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "quote_id",
            sa.Integer(),
            sa.ForeignKey("quotes.id", ondelete="CASCADE"),
            nullable=False
        ),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("quantity", sa.Float(), nullable=False),
        sa.Column("unit_cost", sa.Float(), nullable=True),
        sa.Column("unit_price_ex_vat", sa.Float(), nullable=True),
        sa.Column("unit_price_inc_vat", sa.Float(), nullable=True),
        sa.Column("markup_percentage", sa.Float(), nullable=True),
        sa.Column("line_total", sa.Float(), nullable=True)
    )

    op.create_table(
        "invoice_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "invoice_id",
            sa.Integer(),
            sa.ForeignKey("invoices.id", ondelete="CASCADE"),
            nullable=False
        ),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("quantity", sa.Float(), nullable=False),
        sa.Column("unit_cost", sa.Float(), nullable=True),
        sa.Column("unit_price_ex_vat", sa.Float(), nullable=True),
        sa.Column("unit_price_inc_vat", sa.Float(), nullable=True),
        sa.Column("markup_percentage", sa.Float(), nullable=True),
        sa.Column("mark_up_percentage_profit", sa.Float(), nullable=True),
        sa.Column("line_total", sa.Float(), nullable=True)
    )

    op.create_table(
        "invoice_payments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "invoice_id",
            sa.Integer(),
            sa.ForeignKey("invoices.id", ondelete="CASCADE"),
            nullable=False
        ),
        sa.Column("amount", sa.Float(), nullable=False),
        sa.Column("payment_date", sa.DateTime(), nullable=True),
        sa.Column("payment_method", sa.String(), nullable=True),
        sa.Column("reference", sa.String(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True)
    )

    # Foreign-key indexes
    op.create_index("ix_quote_items_quote_id", "quote_items", ["quote_id"])
    op.create_index("ix_invoice_items_invoice_id", "invoice_items", ["invoice_id"])
    op.create_index("ix_invoice_payments_invoice_id", "invoice_payments", ["invoice_id"])

    # ---------------------------------------------------------
    # 7. LINK EXISTING QUOTES TO CUSTOMERS
    # ---------------------------------------------------------

    for row in quote_rows:
        data = parse_json(row["quote_data"])
        key = quote_keys[row["id"]]
        client_id = client_ids.get(key) if key else None

        conn.execute(
            sa.text("""
                UPDATE quotes
                SET client_id = :client_id,
                    subtotal = :subtotal,
                    tax = :tax,
                    discount = :discount
                WHERE id = :id
            """),
            {
                "client_id": client_id,
                "subtotal": number(data.get("subtotal")),
                "tax": number(data.get("tax")),
                "discount": number(data.get("discount")),
                "id": row["id"]
            }
        )

    # ---------------------------------------------------------
    # 8. LINK EXISTING INVOICES TO CUSTOMERS
    # ---------------------------------------------------------

    for row in invoice_rows:
        data = parse_json(row["invoice_data"])
        key = invoice_keys[row["id"]]
        client_id = client_ids.get(key) if key else None

        conn.execute(
            sa.text("""
                UPDATE invoices
                SET client_id = :client_id,
                    subtotal = :subtotal,
                    tax = :tax,
                    discount = :discount
                WHERE id = :id
            """),
            {
                "client_id": client_id,
                "subtotal": number(data.get("subtotal")),
                "tax": number(data.get("tax")),
                "discount": number(data.get("discount")),
                "id": row["id"]
            }
        )

    # ---------------------------------------------------------
    # 9. MIGRATE HISTORICAL QUOTE ITEMS
    # ---------------------------------------------------------

    quote_items_table = sa.Table(
        "quote_items",
        sa.MetaData(),
        autoload_with=conn
    )

    for row in quote_rows:
        data = parse_json(row["quote_data"])
        items = data.get("items") or []

        if not isinstance(items, list):
            continue

        for item in items:
            if not isinstance(item, dict):
                continue

            description = item.get("description")

            if not description:
                continue

            conn.execute(
                quote_items_table.insert().values(
                    quote_id=row["id"],
                    description=str(description),
                    quantity=number(item.get("quantity")) or 1.0,
                    unit_cost=number(item.get("unit_cost")),
                    unit_price_ex_vat=number(
                        item.get("unit_price_ex_vat")
                    ),
                    # Historical quote unit_price was confirmed
                    # to be VAT-inclusive.
                    unit_price_inc_vat=number(
                        item.get("unit_price_inc_vat")
                        if item.get("unit_price_inc_vat") is not None
                        else item.get("unit_price")
                    ),
                    markup_percentage=number(
                        item.get("markup_percentage")
                    ),
                    line_total=number(item.get("line_total"))
                )
            )

    # ---------------------------------------------------------
    # 10. MIGRATE HISTORICAL INVOICE ITEMS
    # ---------------------------------------------------------

    invoice_items_table = sa.Table(
        "invoice_items",
        sa.MetaData(),
        autoload_with=conn
    )

    for row in invoice_rows:
        data = parse_json(row["invoice_data"])
        items = data.get("items") or []
        customer_markup = number(data.get("client_rate"))

        if not isinstance(items, list):
            continue

        for item in items:
            if not isinstance(item, dict):
                continue

            description = item.get("description")

            if not description:
                continue

            # Customer markup applies to products, not labour.
            item_markup = (
                customer_markup
                if not is_labour(description)
                else number(item.get("markup_percentage"))
            )

            conn.execute(
                invoice_items_table.insert().values(
                    invoice_id=row["id"],
                    description=str(description),
                    quantity=number(item.get("quantity")) or 1.0,
                    unit_cost=number(item.get("unit_cost")),
                    unit_price_ex_vat=number(
                        item.get("unit_price_ex_vat")
                    ),
                    unit_price_inc_vat=number(
                        item.get("unit_price_inc_vat")
                    ),
                    markup_percentage=item_markup,
                    # Historical unit costs are unavailable.
                    # Therefore historical markup profit is unknown.
                    mark_up_percentage_profit=None,
                    line_total=number(item.get("line_total"))
                )
            )

    # ---------------------------------------------------------
    # 11. ADD CLIENT FOREIGN KEYS AND INDEXES
    # ---------------------------------------------------------

    op.create_index("ix_quotes_client_id", "quotes", ["client_id"])
    op.create_index("ix_invoices_client_id", "invoices", ["client_id"])

    op.create_foreign_key(
        "fk_quotes_client_id_clients",
        "quotes",
        "clients",
        ["client_id"],
        ["id"]
    )

    op.create_foreign_key(
        "fk_invoices_client_id_clients",
        "invoices",
        "clients",
        ["client_id"],
        ["id"]
    )

    # ---------------------------------------------------------
    # 12. VERIFY LINKS BEFORE DROPPING LEGACY CUSTOMER COLUMNS
    # ---------------------------------------------------------

    unlinked_quotes = conn.execute(
        sa.text("""
            SELECT COUNT(*)
            FROM quotes
            WHERE client_name IS NOT NULL
              AND client_id IS NULL
        """)
    ).scalar_one()

    unlinked_invoices = conn.execute(
        sa.text("""
            SELECT COUNT(*)
            FROM invoices
            WHERE client_name IS NOT NULL
              AND client_id IS NULL
        """)
    ).scalar_one()

    if unlinked_quotes or unlinked_invoices:
        raise RuntimeError(
            "Customer migration incomplete. "
            f"Unlinked quotes: {unlinked_quotes}; "
            f"unlinked invoices: {unlinked_invoices}. "
            "Legacy customer columns have not been dropped."
        )

    # ---------------------------------------------------------
    # 13. DROP OLD CUSTOMER COLUMNS
    # ---------------------------------------------------------

    inspector = inspect(conn)

    existing_indexes = {
        table: {index["name"] for index in inspector.get_indexes(table)}
        for table in ("quotes", "invoices")
    }

    for index_name in (
        "ix_quotes_client_name",
        "ix_quotes_client_address"
    ):
        if index_name in existing_indexes["quotes"]:
            op.drop_index(index_name, table_name="quotes")

    for index_name in (
        "ix_invoices_client_name",
        "ix_invoices_client_address",
        "ix_invoices_client_number"
    ):
        if index_name in existing_indexes["invoices"]:
            op.drop_index(index_name, table_name="invoices")

    op.drop_column("quotes", "client_name")
    op.drop_column("quotes", "client_address")

    op.drop_column("invoices", "client_name")
    op.drop_column("invoices", "client_address")
    op.drop_column("invoices", "client_number")


def downgrade():
    # Restore the legacy customer columns.
    op.add_column(
        "quotes",
        sa.Column("client_name", sa.String(), nullable=True)
    )
    op.add_column(
        "quotes",
        sa.Column("client_address", sa.String(), nullable=True)
    )

    op.add_column(
        "invoices",
        sa.Column("client_name", sa.String(), nullable=True)
    )
    op.add_column(
        "invoices",
        sa.Column("client_address", sa.String(), nullable=True)
    )
    op.add_column(
        "invoices",
        sa.Column("client_number", sa.String(), nullable=True)
    )

    conn = op.get_bind()

    # Restore customer details from clients.
    conn.execute(sa.text("""
        UPDATE quotes q
        SET client_name = c.client_name,
            client_address = c.client_address
        FROM clients c
        WHERE q.client_id = c.id
    """))

    conn.execute(sa.text("""
        UPDATE invoices i
        SET client_name = c.client_name,
            client_address = c.client_address,
            client_number = c.phone
        FROM clients c
        WHERE i.client_id = c.id
    """))

    # Remove customer foreign keys and indexes.
    op.drop_constraint(
        "fk_quotes_client_id_clients",
        "quotes",
        type_="foreignkey"
    )
    op.drop_constraint(
        "fk_invoices_client_id_clients",
        "invoices",
        type_="foreignkey"
    )

    op.drop_index("ix_quotes_client_id", table_name="quotes")
    op.drop_index("ix_invoices_client_id", table_name="invoices")

    # Restore legacy indexes.
    op.create_index(
        "ix_quotes_client_name",
        "quotes",
        ["client_name"]
    )
    op.create_index(
        "ix_quotes_client_address",
        "quotes",
        ["client_address"]
    )
    op.create_index(
        "ix_invoices_client_name",
        "invoices",
        ["client_name"]
    )
    op.create_index(
        "ix_invoices_client_address",
        "invoices",
        ["client_address"]
    )
    op.create_index(
        "ix_invoices_client_number",
        "invoices",
        ["client_number"]
    )

    # Remove normalized tables.
    op.drop_index(
        "ix_invoice_payments_invoice_id",
        table_name="invoice_payments"
    )
    op.drop_index(
        "ix_invoice_items_invoice_id",
        table_name="invoice_items"
    )
    op.drop_index(
        "ix_quote_items_quote_id",
        table_name="quote_items"
    )

    op.drop_table("invoice_payments")
    op.drop_table("invoice_items")
    op.drop_table("quote_items")

    # Remove newly introduced columns.
    for column in (
        "client_id",
        "quote_type",
        "subtotal",
        "tax",
        "discount",
        "labour_hours",
        "labour_total"
    ):
        op.drop_column("quotes", column)

    for column in (
        "client_id",
        "subtotal",
        "tax",
        "discount",
        "labour_hours",
        "labour_total",
        "total_markup_profit"
    ):
        op.drop_column("invoices", column)

    op.drop_index("ix_clients_client_name", table_name="clients")
    op.drop_table("clients")
    op.alter_column(
        "invoices", "total_amount",
        type_=sa.Numeric(12, 2),
        postgresql_using="round(total_amount::numeric, 2)",
    )