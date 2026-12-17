from sqlalchemy.orm import Session
from sqlalchemy import func, text
from app.models import Quotes, Invoices, Expenses,Clients
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo

HARARE = ZoneInfo("Africa/Harare")    

def get_basic_stats(db: Session) -> dict:
    total_quotes = db.query(func.count(Quotes.id)).scalar()
    total_invoices = db.query(func.count(Invoices.id)).scalar()
    converted_quotes = db.query(func.count(Invoices.id))\
        .filter(Invoices.source_quote_id.is_not(None))\
        .scalar()
    if total_quotes > 0:
        conversion_rate = (converted_quotes / total_quotes)
   
    return {
        "total_quotes": total_quotes,
        "total_invoices": total_invoices,
        "total_quotes_converted": converted_quotes,
        "conversion_rate": conversion_rate
    }

def get_invoices_per_month(db: Session) -> list:
    results = db.query(func.to_char(Invoices.created_at, "Mon YYYY").label('month'),
                       func.count(Invoices.id).label("count")
                       )\
                       .group_by(func.to_char(Invoices.created_at, "Mon YYYY"))\
                       .order_by(func.min(Invoices.created_at))\
                       .all()
    return [
        {
            "month": row.month,
            "count": row.count
        }
        for row in results
    ]

def get_dashboard_data(db: Session) -> dict:
    return{
        **get_basic_stats(db),
        "invoices_per_month": get_invoices_per_month(db)
    }