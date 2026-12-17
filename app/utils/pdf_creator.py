import os
import json
from zoneinfo import ZoneInfo

from weasyprint import HTML
from jinja2 import Template

from app.models import Invoices
from app.schemas import InvoiceRequest, QuoteRequest
from .pdf_template import INVOICE_TEMPLATE, QUOTE_TEMPLATE

# Needs `pip install tzdata` on Windows (add tzdata to requirements.txt too)
HARARE = ZoneInfo("Africa/Harare")


def safe_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _local(dt):
    """Timezone-aware database timestamp -> Harare time.
    Still a datetime, so templates that call .strftime() keep working."""
    return dt.astimezone(HARARE) if dt else None


def quote_request_from_db(quote) -> QuoteRequest:
    """Rebuild the original request from a saved quote, its client and its
    quote_items rows, so build_quote_payload() can produce the payload again."""
    from .quote_invoice_generators import QUOTE_TYPE_SCOPE_ONLY

    client = quote.client
    items = {
        str(position): {
            "description": item.description,
            "quantity": item.quantity,
            "unit_price": float(item.unit_price_ex_vat or 0),
        }
        for position, item in enumerate(sorted(quote.items, key=lambda i: i.id), start=1)
    }
    return QuoteRequest(
        client_name=client.client_name if client else "",
        client_address=(client.client_address or "") if client else "",
        items=items,
        show_pricing=quote.quote_type != QUOTE_TYPE_SCOPE_ONLY,
    )


def quote_pdf(quote):
    """`quote` is a Quotes row. Load it with joinedload(Quotes.client) (or while the
    session is still open) so quote.client is available."""
    if not quote:
        return {"error": "Quote not found"}  # CHANGED: message said "Invoice"

    # Imported here to avoid a circular import with the generators module
    from .pdf_template import QUOTE_TEMPLATE

    # CHANGED: quote_data can be NULL, and older rows may hold a JSON string
    data = getattr(quote, "quote_data", None) or {}
    if isinstance(data, str):
        data = json.loads(data)

    # CHANGED: items now live in the quote_items table. If the JSON snapshot has no
    # items (or no longer exists), rebuild the payload from the saved rows.
    if not data.get("items") and quote.items:
        from .quote_invoice_utils import build_quote_payload

        data, _ = build_quote_payload(
            quote_request_from_db(quote), quote.client_quote_number
        )

    client = quote.client  # CHANGED: name/address now live on the Clients row

    os.makedirs("generated_quotes", exist_ok=True)
    pdf_path = f"generated_quotes/{quote.client_quote_number}.pdf"

    html = Template(QUOTE_TEMPLATE).render(
        quote_number=quote.client_quote_number,
        date_created=_local(quote.created_at),  # CHANGED: Harare time
        client_name=client.client_name if client else "",
        client_address=client.client_address if client else "",

        client_city=data.get("client_city"),
        client_email=data.get("client_email") or (client.email if client else None),
        client_number=data.get("client_number"),

        deposit_percent=safe_float(data.get("deposit_percent")),
        terms=data.get("terms", []),

        items=data.get("items", []),
        grand_total=safe_float(data.get("subtotal")),

        # CHANGED: data.get("") always returned None, so prices never showed.
        # Use the saved quote_type (falls back to priced for older rows).
        show_pricing=data.get(
            "show_pricing", quote.quote_type != QUOTE_TEMPLATE
        ),
        total_labour=safe_float(data.get("total_labour")),
    )

    HTML(string=html).write_pdf(pdf_path)
    filename = f"{quote.client_quote_number}.pdf"
    return pdf_path, filename


def invoice_request_from_db(invoice: Invoices) -> InvoiceRequest:
    """Rebuild the original request from a saved invoice, its client and its
    invoice_items rows, so build_invoice_payload() can produce the payload again."""
    client = invoice.client
    items = {
        str(position): {
            "description": item.description,
            "quantity": item.quantity,
            "unit_price": float(item.unit_price_ex_vat or 0),
        }
        for position, item in enumerate(sorted(invoice.items, key=lambda i: i.id), start=1)
    }
    # build_invoice_payload() does `client_rate / 100 + 1`, so it must never be None.
    # Use the markup saved on the invoice items, then the client's default, then 0.
    rate = next(
        (i.markup_percentage for i in invoice.items if i.markup_percentage is not None),
        None,
    )
    if rate is None and client is not None:
        rate = client.markup_percentage
    if rate is None:
        rate = 0.0

    return InvoiceRequest(
        client_name=client.client_name if client else "",
        client_address=(client.client_address or "") if client else "",
        client_email=client.email,
        client_phone =  client.phone,
        client_rate=float(rate),
        items=items,
    )


def invoice_pdf(payload):
    """`payload` is either the dict returned by build_invoice_payload(), or an
    Invoices row. A row is turned into a payload from the invoice, client and
    invoice_items tables (invoice_data no longer exists)."""
    if not payload:
        return {"error": "Invoice not found"}

    if isinstance(payload, Invoices):
        # Imported here to avoid a circular import
        from .quote_invoice_utils import build_invoice_payload

        invoice = payload
        payload, _ = build_invoice_payload(
            invoice_request_from_db(invoice), invoice.invoice_number
        )

    invoice_data = (
        json.loads(payload)
        if isinstance(payload, str)
        else payload
    )

    invoice_number = invoice_data.get("invoice_number")
    os.makedirs("generated_invoices", exist_ok=True)
    pdf_path = f"generated_invoices/{invoice_number}.pdf"

    # CHANGED: removed the unused duplicate `template = Template(INVOICE_TEMPLATE)`
    html = Template(INVOICE_TEMPLATE).render(
        invoice_number=invoice_data.get("invoice_number"),
        client_name=invoice_data.get("client_name"),
        client_address=invoice_data.get("client_address"),
        client_number=invoice_data.get("client_number"),
        date_created=invoice_data.get("created_at"),

        items=invoice_data.get("items", []),
        subtotal=safe_float(invoice_data.get("subtotal")),
        tax=safe_float(invoice_data.get("tax")),
        total=safe_float(invoice_data.get("total")),
        notes=invoice_data.get("notes"),
    )
    HTML(string=html).write_pdf(pdf_path)
    filename = f"{invoice_number}.pdf"

    return pdf_path, filename