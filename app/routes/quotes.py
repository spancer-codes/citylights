import os
import json
import hashlib
from decimal import Decimal, InvalidOperation
from datetime import datetime, date, time, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload
from app.models import Quotes, QuoteItems, QuoteCharges
from app.schemas import QuoteRequest
from app.db.database import get_db
from app.services.get_create_clients import get_or_create_client 
from app.services.quote_invoice_generators import (
    generate_priced_quote_file,
    generate_scope_quote_file,
    QUOTE_TYPE_PRICED,
    QUOTE_TYPE_SCOPE_ONLY,
)
from app.utils.quote_invoice_utils import slugify_name, build_quote_payload
from app.db.locks import acquire_client_lock, make_request_hash

router = APIRouter()

# Needs `pip install tzdata` on Windows (add tzdata to requirements.txt too)
HARARE = ZoneInfo("Africa/Harare")


def _dec(value) -> Decimal:
    """float/str/int -> Decimal without float noise."""
    return Decimal(str(value))


def _money(value) -> Decimal:
    return _dec(value).quantize(Decimal("0.01"))


def _money_or_zero(value) -> Decimal:
    """Money value from a payload; missing or non-numeric becomes 0.00, not NULL."""
    try:
        return _money(value)
    except (InvalidOperation, ValueError, TypeError):
        return Decimal("0.00")


def safe_hours(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _request_hash(data: QuoteRequest, today: date) -> str:
    """Fingerprint of this exact request on this day: client, address, city, every
    item, and show_pricing. A repeat of the same request on the same day (double
    click, retry) returns the same quote; anything different creates a new one."""
    raw = json.dumps(
        {"request": data.model_dump(), "day": today.isoformat()},
        sort_keys=True,
        default=str,
    )
    return hashlib.sha256(raw.encode()).hexdigest()


# Save and download quote
@router.post("/quote/create-quote")
def finalize_quote(data: QuoteRequest, db: Session = Depends(get_db)):
    try:
        today = datetime.now(HARARE).date()
        request_hash = _request_hash(data, today)

        acquire_client_lock(db, data.client_name, today)

        existing = db.query(Quotes).filter(
            Quotes.request_hash == request_hash
        ).first()

        print(
            f"[quote/finalize] hash={request_hash[:10]} "
            f"matched_existing_id={existing.id if existing else None}"
        )
        if existing:
            if existing.cached_pdf_path and os.path.exists(
                existing.cached_pdf_path
            ):
                return FileResponse(
                    existing.cached_pdf_path,
                    media_type="application/pdf",
                    filename=f"{existing.client_quote_number}-quote.pdf",
                )

            if existing.quote_type == QUOTE_TYPE_SCOPE_ONLY:
                result = generate_scope_quote_file(
                    existing.quote_data,
                    existing.client_quote_number
                )
            else:
                result = generate_priced_quote_file(
                    existing.quote_data,
                    existing.client_quote_number
                )

            existing.cached_pdf_path = result["pdf_path"]
            db.commit()

            return FileResponse(
                result["pdf_path"],
                media_type="application/pdf",
                filename=f"{existing.client_quote_number}-quote.pdf",
            )
        
        quote_type = (
            QUOTE_TYPE_PRICED
            if data.show_pricing
            else QUOTE_TYPE_SCOPE_ONLY
        )

        client = get_or_create_client(
            db,
            data.client_name,
            data.client_address,
            data.client_number,
            data.client_email
        )

        now = datetime.now(timezone.utc)

        new_quote = Quotes(
            client_id=client.id,
            status="pending",
            client_quote_number=None,
            total_amount=None,
            quote_data=None,
            cached_pdf_path=None,
            quote_type=quote_type,
            request_hash=request_hash,
            created_at=now,
            updated_at=now,
        )

        db.add(new_quote)
        db.flush()

        slug = slugify_name(data.client_name)
        sequence = f"{new_quote.id:04d}"
        quote_number = f"{slug}-{sequence}"

        payload, total_amount = build_quote_payload(
            data,
            quote_number
        )

        if data.show_pricing:
            result = generate_priced_quote_file(
                payload,
                quote_number
            )
        else:
            result = generate_scope_quote_file(
                payload,
                quote_number
            )

        new_quote.client_quote_number = quote_number
        new_quote.total_amount = _money(total_amount)

        new_quote.subtotal = _money_or_zero(
            payload.get("subtotal")
        )

        new_quote.tax = _money_or_zero(
            payload.get("tax")
        )

        new_quote.discount = _money_or_zero(
            payload.get("discount")
        )

        # Retain these legacy fields for compatibility.
        new_quote.labour_total = _money_or_zero(
            payload.get("total_labour")
        )

        new_quote.labour_hours = safe_hours(
            payload.get("labour_hours")
        )

        new_quote.quote_data = jsonable_encoder(payload)
        new_quote.cached_pdf_path = result["pdf_path"]

        print(
            f"[quote/finalize] new id={new_quote.id} "
            f"number={quote_number} pdf={result['pdf_path']}"
        )

        new_quote.items = [
            QuoteItems(
                description=item["description"],
                quantity=item["quantity"],
                unit_cost=_money(item["unit_cost"]),
                unit_price_ex_vat=_money(item["unit_price"]),
                unit_price_inc_vat=_money(item["unit_price"]),
                markup_percentage=25.0,
                line_total=_money(item["total_price"]),
            )
            for item in payload["items"]
        ]

        new_quote.charges = [
            QuoteCharges(
                description=charge["description"],
                charge_type=charge["charge_type"],
                quantity=charge["quantity"],
                unit_cost=(
                    _money(charge["unit_cost"])
                    if charge["unit_cost"] is not None
                    else None
                ),
                unit_price_ex_vat=_money(charge["unit_price"]),
                unit_price_inc_vat=_money(charge["unit_price"]),
                line_total=_money(charge["line_total"]),
            )
            for charge in payload["charges"]
        ]

        db.commit()
        db.refresh(new_quote)

        return FileResponse(
            result["pdf_path"],
            media_type="application/pdf",
            filename=f"{quote_number}-quote.pdf",
        )

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create quote: {str(e)}"
        )


# quotes preview router (unchanged)
@router.post("/quote/preview")

@router.post("/quote/preview")
def preview_quote(data: QuoteRequest):
    slug = slugify_name(data.client_name)
    preview_number = f"{slug}-preview"

    payload, _ = build_quote_payload(
        data,
        preview_number
    )
    if data.show_pricing:
        result = generate_priced_quote_file(
            payload,
            preview_number
        )
    else:
        result = generate_scope_quote_file(
            payload,
            preview_number
        )

    return FileResponse(
        result["pdf_path"],
        media_type="application/pdf",
        filename="quote-preview.pdf"
    )



# get all quotes in the db
@router.get("/quote_db")
def get_all_quotes(
    db: Session = Depends(get_db),
    limit: int = 5,
    start_date: date = Query(None),
    end_date: date = Query(None)
):
    # CHANGED: load the client in the same query (avoids one query per quote)
    query = db.query(Quotes).options(joinedload(Quotes.client))

    # CHANGED: filter on Harare calendar days. The end date is inclusive, and a
    # start or end date given on its own is now respected.
    if start_date:
        query = query.filter(
            Quotes.created_at >= datetime.combine(start_date, time.min, tzinfo=HARARE)
        )
    if end_date:
        query = query.filter(
            Quotes.created_at < datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=HARARE)
        )

    quotes = query.order_by(Quotes.created_at.desc()).limit(limit).all()

    return [
        {
            "id": q.id,
            "client_quote_number": q.client_quote_number or "",
            # CHANGED: name and address come from the related client
            "client_name": q.client.client_name if q.client else "",
            "client_address": q.client.client_address if q.client else "",
            "created_at": q.created_at,
            # TEMPORARY: keeps the old key so the frontend doesn't break.
            # Remove once the JavaScript reads created_at.
            "client_date": q.created_at,
            "total_amount": float(q.total_amount or 0.0),
            "cached_pdf_path": q.cached_pdf_path or f"generated_quotes/{q.client_quote_number}.pdf" or "",
            "status": q.status or "pending",
            "quote_type": q.quote_type or QUOTE_TYPE_PRICED,  # CHANGED: uncommented
        }
        for q in quotes
    ]