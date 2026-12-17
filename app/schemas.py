from pydantic import AliasChoices, BaseModel, ConfigDict, Field
from typing import Optional, Dict, List, Literal
from datetime import date, datetime
from decimal import Decimal
from pydantic.alias_generators import to_camel

class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)

# Clients
class ClientOut(CamelModel):
    id: int
    client_name: str
    client_address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    markup_percentage: Optional[float] = None
    labour_rate: Optional[float] = None
    labour_discount: Optional[Decimal] = None


# Charges: labour, installation, call-out, transport, etc.
class ChargeItem(CamelModel):
    description: str
    quantity: float = Field(1.0, gt=0)
    unit_price: Decimal = Field(..., ge=0)
    unit_cost: Optional[Decimal] = Field(None, ge=0)
    discounted: bool = False

    
# Quote schemas
class QuoteItem(CamelModel):
    description: str
    quantity: float = Field(..., gt=0)
    unit_cost: Decimal = Field(
        ...,
        ge=0,
        validation_alias=AliasChoices(
            "unit_cost",
            "unit_price",
            "unitCost",
            "unitPrice",
        ),
    )

class QuoteRequest(CamelModel):
    client_name: str
    client_address: str
    client_number: str
    client_email: str

    items: Dict[str, QuoteItem]
    charges: Optional[Dict[str, ChargeItem]] = Field(default_factory=dict)

    show_pricing: bool = True

class QuoteUpdateRequest(CamelModel):
    # Changing these should re-link the quote to a different client.
    client_name: Optional[str] = None
    client_address: Optional[str] = None
    client_city: Optional[str] = None

    items: Optional[Dict[str, QuoteItem]] = None
    charges: Optional[Dict[str, ChargeItem]] = None

    status: Optional[Literal["pending", "approved"]] = None

class QuoteOut(CamelModel):
    client_quote_number: Optional[str] = ""
    client_name: Optional[str] = ""
    client_address: Optional[str] = ""
    created_at: Optional[datetime] = None
    total_amount: Optional[float] = 0.0
    cached_pdf_path: Optional[str] = ""
    convert: Optional[str] = ""

# Invoice schemas
class InvoiceItem(CamelModel):
    description: str
    quantity: float = Field(..., gt=0)
    unit_price: float = Field(..., ge=0)

class InvoiceRequest(CamelModel):
    client_name: str
    client_address: str
    client_email: str
    client_number: Optional[str] = None
    client_rate: Optional[float] = None

    items: Dict[str, InvoiceItem]
    charges: Optional[Dict[str, ChargeItem]] = Field(default_factory=dict)

class InvoiceFromQuoteRequest(CamelModel):
    source_quote_id: int
    client_number: Optional[str] = None

class InvoiceOut(CamelModel):
    id: int
    invoice_number: Optional[str] = ""
    client_name: Optional[str] = ""
    client_address: Optional[str] = ""
    client_date: Optional[datetime] = None
    invoice: Optional[str] = ""

# Customer Reuse schemas
class QuoteCustomerReuse(CamelModel):
    client_name: Optional[str] = None
    client_address: Optional[str] = None
    client_email: Optional[str] = None
    client_number: Optional[str] = None

class InvoiceCustomerReuse(CamelModel):
    client_name: Optional[str] = None
    client_address: Optional[str] = None
    client_number: Optional[str] = None
    client_email: Optional[str] = None

# Expense schemas 
class ExpenseItemCreate(CamelModel):
    description: str = Field(..., min_length=1)
    amount: Decimal = Field(..., gt=0)

class InvoiceExpensesCreate(CamelModel):
    invoice_id: int = Field(..., gt=0)
    expenses: List[ExpenseItemCreate] = Field(..., min_length=1)

class ExpenseResponse(CamelModel):
    id: int
    invoice_id: int
    description: str
    amount: Decimal

class InvoiceExpensesResponse(CamelModel):
    message: str
    invoice_id: int
    expenses: List[ExpenseResponse]

# Payment schemas
class PaymentCreate(CamelModel):
    amount: Decimal = Field(..., gt=0)
    # The form sends a calendar date. The column is a timezone-aware datetime, so
    # convert in the route (see reply). Leave it out to use the database default.
    payment_date: Optional[date] = None
    payment_method: Optional[str] = None
    reference: Optional[str] = None
    notes: Optional[str] = None

class PaymentOut(CamelModel):
    id: int
    invoice_id: int
    amount: Decimal
    payment_date: datetime  # was `date`: the column stores a full timestamp
    payment_method: Optional[str] = None
    reference: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime


# ---------------------------------------------------------------------------
# Profit / loss
# ProfitLossEntryOut was removed: there is no matching model any more. Compute
# the summary from invoices, payments and expenses instead.
# ---------------------------------------------------------------------------
class ProfitLossSummaryOut(CamelModel):
    total_income: Decimal
    total_expenses: Decimal
    net_profit_loss: Decimal

# WhatsApp AI quote schemas
class ExtractedItem(BaseModel):
    name: str
    quantity: Optional[float] = None
    unit_price: Optional[float] = None

class WhatsAppExtractRequest(BaseModel):
    message: str

class AIGeneratedQuoteResponse(BaseModel):
    id: int
    extracted_client_name: Optional[str]
    selected_client_name: Optional[str]
    location: Optional[str]
    job_type: Optional[str]
    extracted_items: List[ExtractedItem] = []
    status: str

    model_config = ConfigDict(from_attributes=True)

class SelectClientRequest(BaseModel):
    client_name: str

class ApproveQuoteRequest(BaseModel):
    reviewed_items: List[ExtractedItem]