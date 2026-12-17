from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models import Clients  # CHANGED: read customers from Clients, not Quotes/Invoices
from app.schemas import QuoteCustomerReuse, InvoiceCustomerReuse

router = APIRouter(prefix="/customers", tags=["Customers"])


def _all_clients(db: Session):
    # CHANGED: Clients is already unique on (client_name, client_address), so the
    # old loop that scanned every quote/invoice and de-duplicated in Python is gone.
    # Newest client first, as before.
    return (
        db.query(Clients)
        .order_by(Clients.id.desc())
        .all()
    )


@router.get("/quotes", response_model=list[QuoteCustomerReuse])
def get_quote_customers(db: Session = Depends(get_db)):
    """
    Return saved customer details for reuse when creating a new quote.
    """
    return [
        QuoteCustomerReuse(
            client_name=(c.client_name or "").strip(),
            client_address=(c.client_address or "").strip(),
        )
        for c in _all_clients(db)
        if c.client_name or c.client_address  # skip empty records
    ]


@router.get("/invoices", response_model=list[InvoiceCustomerReuse])
def get_invoice_customers(db: Session = Depends(get_db)):
    """
    Return saved customer details for reuse when creating a new invoice.
    """
    return [
        InvoiceCustomerReuse(
            client_name=(c.client_name or "").strip(),
            client_address=(c.client_address or "").strip(),
            client_number=(c.phone),
            client_email = (c.email)
        )
        for c in _all_clients(db)
        if c.client_name or c.client_address
    ]