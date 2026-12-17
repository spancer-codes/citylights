import os
from decimal import Decimal, InvalidOperation
from datetime import datetime, date, time, timedelta, timezone
from typing import List
from zoneinfo import ZoneInfo
from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload
from app.models import Invoices, InvoiceItems, InvoiceCharges 
from app.schemas import InvoiceRequest, InvoiceOut
from app.db.database import get_db
from app.services.get_create_clients import get_or_create_client
from app.services.quote_invoice_generators import generate_invoice_file
from app.utils.quote_invoice_utils import slugify_name, build_invoice_payload
from app.db.locks import acquire_client_lock, make_request_hash

router = APIRouter()

# Needs `pip install tzdata` on Windows (add tzdata to requirements.txt too)
HARARE = ZoneInfo("Africa/Harare")


def _dec(value) -> Decimal:
    return Decimal(str(value))

def _money(value) -> Decimal:
    return _dec(value).quantize(Decimal("0.01"))

def _money_or_zero(value) -> Decimal:
    """Money value from a payload; missing or non-numeric becomes 0.00, not NULL."""
    try:
        return _money(value)
    except (InvalidOperation, ValueError, TypeError):
        return Decimal("0.00")

def _request_from_invoice(invoice: Invoices) -> InvoiceRequest:
    """Rebuild the original request from the saved invoice, client and item rows,
    so build_invoice_payload() can produce the payload again."""
    client = invoice.client
    items = {
        str(position): {
            "description": item.description,
            "quantity": item.quantity,
            "unit_price": float(item.unit_price_ex_vat or 0),
        }
        for position, item in enumerate(sorted(invoice.items, key=lambda i: i.id), start=1)
    }
    return InvoiceRequest(
        client_name=client.client_name if client else "",
        client_address=(client.client_address or "") if client else "",
        items=items,
    )

@router.post("/create-invoice")
def create_invoice(data: InvoiceRequest, db: Session = Depends(get_db)):
    try:
        today = datetime.now(HARARE).date()
        request_hash = make_request_hash(data)

        acquire_client_lock(db, data.client_name, today)

        existing = db.query(Invoices).filter(
            Invoices.request_hash == request_hash
        ).first()

        if existing:

            if existing.final_pdf_path and os.path.exists(
                existing.final_pdf_path
            ):
                return FileResponse(
                    existing.final_pdf_path,
                    media_type="application/pdf",
                    filename=f"{existing.invoice_number}-invoice.pdf",
                    headers={
                        "X-Invoice-ID": str(existing.id)
                    }
                )

            # Reconstruct the original request, including
            # both materials and charges.
            request_data = _request_from_invoice(existing)

            payload, _ = build_invoice_payload(
                request_data,
                existing.invoice_number
            )

            pdf_path = generate_invoice_file(
                payload,
                existing.invoice_number
            )

            existing.final_pdf_path = pdf_path
            db.commit()

            return FileResponse(
                pdf_path,
                media_type="application/pdf",
                filename=f"{existing.invoice_number}-invoice.pdf",
                headers={
                    "X-Invoice-ID": str(existing.id)
                }
            )

        client = get_or_create_client(
            db,
            data.client_name,
            data.client_address,
            data.client_number,
            data.client_email,
            data.client_rate,
        )

        new_invoice = Invoices(
            client_id=client.id,
            status="issued",
            is_finalized=True,
            invoice_number=None,
            total_amount=None,
            final_pdf_path=None,
            request_hash=request_hash,
            created_at=datetime.now(timezone.utc),
        )

        db.add(new_invoice)
        db.flush()

        slug = slugify_name(data.client_name)
        sequence = f"{new_invoice.id:04d}"
        invoice_number = f"{slug}-{sequence}"

        payload, total_amount = build_invoice_payload(
            data,
            invoice_number
        )

        pdf_path = generate_invoice_file(
            payload,
            invoice_number
        )

        new_invoice.invoice_number = invoice_number
        new_invoice.total_amount = _money(total_amount)

        new_invoice.subtotal = _money_or_zero(
            payload.get("subtotal")
        )

        new_invoice.tax = _money_or_zero(
            payload.get("tax")
        )

        new_invoice.discount = _money_or_zero(
            payload.get("discount")
        )

        new_invoice.final_pdf_path = pdf_path

        new_invoice.total_markup_profit = _money_or_zero(
            payload.get("total_markup_profit")
        )

        new_invoice.items = [
            InvoiceItems(
                description=item["description"],
                quantity=item["quantity"],
                unit_cost=_money(item["unit_cost"]),
                unit_price_ex_vat=_money(
                    item["unit_price_ex_vat"]
                ),
                unit_price_inc_vat=_money(
                    item["unit_price_inc_vat"]
                ),
                markup_percentage=data.client_rate or 0,
                mark_up_percentage_profit=_money(
                    item["quantity"] * (
                        item["unit_price_ex_vat"] - item["unit_cost"]
                    )
                ),
                line_total=_money(item["line_total"]),
            )
            for item in payload["items"]
        ]

        new_invoice.charges = [
            InvoiceCharges(
                description=charge["description"],
                charge_type=charge["discounted"],
                quantity=charge["quantity"],
                unit_cost=(
                    _money(charge["unit_cost"])
                    if charge["unit_cost"] is not None
                    else None
                ),
                unit_price_ex_vat=_money(
                    charge["unit_price_ex_vat"]
                ),
                unit_price_inc_vat=_money(
                    charge["unit_price_inc_vat"]
                ),
                line_total=_money(charge["line_total"]),
            )
            for charge in payload.get("charges", [])
        ]
        db.commit()
        db.refresh(new_invoice)

        return FileResponse(
            pdf_path,
            media_type="application/pdf",
            filename=f"{invoice_number}-invoice.pdf",
            headers={
                "X-Invoice-ID": str(new_invoice.id)
            }
        )

    except Exception as e:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail=f"Failed to create invoice: {str(e)}"
        )


@router.get("/invoice_db", response_model=List[InvoiceOut])
def get_all_invoices(
    db: Session = Depends(get_db),
    limit: int = 5,
    start_date: date = Query(None),
    end_date: date = Query(None)
):
    try:
        query = db.query(Invoices).options(joinedload(Invoices.client))
        if start_date:
            query = query.filter(
                Invoices.created_at >= datetime.combine(start_date, time.min, tzinfo=HARARE)
            )
        if end_date:
            query = query.filter(
                Invoices.created_at < datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=HARARE)
            )
        invoices = query.order_by(Invoices.created_at.desc()).limit(limit).all()

        result = []
        for inv in invoices:
            client_name = inv.client.client_name if inv.client else ""
            client_address = inv.client.client_address if inv.client else ""

            sequence = f"{inv.id:04d}"
            invoice_number = inv.invoice_number or f"{slugify_name(client_name)}-{sequence}"
            pdf_path = inv.final_pdf_path or f"generated_invoices/{invoice_number}.pdf"

            result.append({
                "id": inv.id,
                "invoice_number": invoice_number,
                "client_name": client_name or "",
                "client_address": client_address or "",
                "created_at": inv.created_at,
                # TEMPORARY: only reaches the frontend if InvoiceOut has a
                # client_date field. Remove once the JavaScript reads created_at.
                "client_date": inv.created_at,
                "invoice": pdf_path
            })

        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))