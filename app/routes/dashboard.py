from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.db.database import get_db
from app.services.dashboard_service import get_dashboard_data
from app.models import Invoices, Expenses
from datetime import date

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

@router.get("/")
def dashboard(db: Session = Depends(get_db)):
    return get_dashboard_data(db)

@router.get("/profit-loss")
def get_profit_loss(
    start_date: date = Query(...),
    end_date: date = Query(...),
    db: Session = Depends(get_db)
):

    # 1. Total revenue
    revenue = (
        db.query(func.sum(Invoices.total_amount))
        .filter(
            Invoices.status == "issued",
            Invoices.created_at >= start_date,
            Invoices.created_at < end_date
        )
        .scalar()
    ) or 0

    # 2. Gross profit
    gross_profit = (
        db.query(func.sum(Invoices.total_markup_profit))
        .filter(
            Invoices.status == "issued",
            Invoices.created_at >= start_date,
            Invoices.created_at < end_date
        )
        .scalar()
    ) or 0

    # 3. Operating expenses
    expenses = (
        db.query(func.sum(Expenses.amount))
        .filter(
            Expenses.date >= start_date,
            Expenses.date < end_date
        )
        .scalar()
    ) or 0

    # 4. Net profit
    net_profit = float(gross_profit) - float(expenses)

    # 5. Profit margin
    profit_margin = (
        (net_profit / float(revenue)) * 100
        if revenue else 0
    )

    return {
        "total_revenue": float(revenue),
        "gross_profit": float(gross_profit),
        "operating_expenses": float(expenses),
        "net_profit": net_profit,
        "profit_margin": round(profit_margin, 2)
    }

def expenses(db:Session = Depends(get_db)):
    pass