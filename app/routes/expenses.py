from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.models import Expenses, Invoices
from app.schemas import (InvoiceExpensesCreate, InvoiceExpensesResponse)

router = APIRouter()

@router.post("/log-expenses",response_model=InvoiceExpensesResponse)
def create_expenses(data: InvoiceExpensesCreate,db: Session = Depends(get_db)):
    
    invoice = db.query(Invoices).filter(
        Invoices.id == data.invoice_id
    ).first()

    if not invoice:
        raise HTTPException(
            status_code=404,
            detail="Invoice not found."
        )
    try:
        new_expenses = [
            Expenses(
                description=expense.description.strip(),
                amount=expense.amount,
                invoice_id=data.invoice_id
            )
            for expense in data.expenses
        ]
        db.add_all(new_expenses)
        db.commit()

        for expense in new_expenses:
            db.refresh(expense)

        return {
            "message": "Expenses logged successfully.",
            "invoice_id": data.invoice_id,
            "expenses": new_expenses
        }

    except Exception as e:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail=f"Failed to log expenses: {str(e)}"
        )