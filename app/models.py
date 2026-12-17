from sqlalchemy import (
    Column, Integer, String, DateTime, func, 
    Float, JSON,  ForeignKey,
    UniqueConstraint, Numeric, CheckConstraint
)
from sqlalchemy.orm import relationship, DeclarativeBase, Mapped, mapped_column
from datetime import datetime
from decimal import Decimal


class Base(DeclarativeBase):
    pass 

#clients 
class Clients(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    client_name: Mapped[str] = mapped_column(String(64), index=True)
    client_address: Mapped[str | None] = mapped_column(String(120), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(15), nullable=True)
    email: Mapped[str | None ] = mapped_column(nullable=True)

    markup_percentage: Mapped[float | None] = mapped_column(default=0.0)
    labour_rate: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), default=Decimal('0.00'))
    labour_discount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), default=Decimal('0.0'))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),
                                                 server_default=func.now(),
                                                 onupdate=func.now(),
                                                 nullable=True)

    quotes: Mapped[list['Quotes']] = relationship(back_populates="client")
    invoices: Mapped[list['Invoices']] = relationship(back_populates="client")
    
    __table_args__ = (
        UniqueConstraint(
            "client_name",
            "client_address",
            name="uq_client_name_address",
            postgresql_nulls_not_distinct=True
        ),
    )


#Quotes
QUOTE_STATUS = ['pending', 'approved']
class Quotes(Base):
    __tablename__ = "quotes"
    __table_args__ = (CheckConstraint("status IN ('pending', 'approved', 'converted')", name="check_quote_status"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    client_id: Mapped[int | None] = mapped_column(ForeignKey('clients.id'), nullable=True, index=True)
    client_quote_number: Mapped[str | None] = mapped_column(unique=True, nullable=True)

    # Financial Summary 
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal('0.00'))
    tax: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal('0.00'))
    discount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal('0.00'))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal('0.00'))
 
    # labour calculation
    labour_hours: Mapped[float | None] = mapped_column(nullable=True)
    labour_total: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), default=Decimal('0.00'))

    status: Mapped[str] = mapped_column(default='pending')
    quote_data: Mapped[dict | None] = mapped_column(JSON)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), 
                                                 server_default=func.now(),
                                                 onupdate=func.now(),
                                                 nullable=True)
    
    cached_pdf_path: Mapped[str | None]
    request_hash: Mapped[str | None] = mapped_column(unique=True, index=True, nullable=True)
    quote_type: Mapped[str | None]

    # table relationships
    client: Mapped['Clients | None'] = relationship(back_populates='quotes')
    items: Mapped[list['QuoteItems']] = relationship(back_populates='quote', cascade='all, delete-orphan')
    invoices: Mapped[list['Invoices']] = relationship(back_populates="source_quote")
    charges: Mapped[list['QuoteCharges']] = relationship(back_populates='quote', cascade='all, delete-orphan')

# Quote Items
class QuoteItems(Base):
    __tablename__ = "quote_items"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    quote_id: Mapped[int]  = mapped_column(ForeignKey('quotes.id', ondelete='CASCADE'), index = True)

    description: Mapped[str] = mapped_column(String)
    quantity: Mapped[float] = mapped_column(Float, default=1.0)

    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    unit_price_ex_vat: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    unit_price_inc_vat: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))

    markup_percentage: Mapped[float | None] = mapped_column(default= 0.0)
    line_total: Mapped[Decimal | None ] = mapped_column(Numeric(12, 2))

    quote: Mapped['Quotes'] = relationship(back_populates="items")

# Quote Charges
class QuoteCharges(Base):
    __tablename__ = "quote_charges"
    __table_args__ = (CheckConstraint("charge_type IN ('true', 'false')"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    quote_id: Mapped[int] = mapped_column(ForeignKey("quotes.id", ondelete='CASCADE'), index=True)
  
    description: Mapped[str] = mapped_column(String(120))

    # labour, installation, callout, transport, maintenance, other
    charge_type: Mapped[str] = mapped_column(String(20))

    quantity: Mapped[float] = mapped_column(Float, default=1.0)

    # Estimated cost and selling prices
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))

    unit_price_ex_vat: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    unit_price_inc_vat: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    line_total: Mapped[Decimal | None] = mapped_column(Numeric(12 ,2))   

    quote: Mapped['Quotes'] = relationship(back_populates="charges")

# invoices
class Invoices(Base):
    __tablename__ = "invoices"
    __table_args__ = (CheckConstraint("status IN ('pending', 'paid')", name="check_quote_status"),)

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    client_id: Mapped[int | None] = mapped_column(ForeignKey("clients.id"),nullable=True,index=True)

    source_quote_id: Mapped[int | None] = mapped_column(ForeignKey("quotes.id"),nullable=True,index=True)

    invoice_number: Mapped[str | None] = mapped_column(String(64), unique=True,index=True)

    # Financial summary
    subtotal: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    tax: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    discount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    total_amount: Mapped[Decimal| None] = mapped_column(Numeric(12, 2))

    # Labour calculation
    labour_hours: Mapped[float | None]
    labour_total: Mapped[Decimal | None] = mapped_column(Numeric(12, 2)) 

    # Total profit from product markups
    total_markup_profit: Mapped[Decimal | None ] = mapped_column(Numeric(12, 2), default=Decimal("0.0"))

    status: Mapped[str] = mapped_column(default="pending")
    is_finalized: Mapped[bool] = mapped_column(default=False)

    # Retain existing JSON during migration
    #invoice_data = Column(JSON, nullable=True)

    final_pdf_path: Mapped[str | None]

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    request_hash: Mapped[str | None] = mapped_column(unique=True,index=True)

    client: Mapped['Clients | None'] = relationship(back_populates="invoices")

    source_quote: Mapped["Quotes | None"] = relationship(back_populates="invoices")

    items: Mapped[list['InvoiceItems']]= relationship(
        back_populates="invoice",
        cascade="all, delete-orphan"
    )

    payments: Mapped[list['InvoicePayments']] = relationship(
        back_populates="invoice",
        passive_deletes=True
    )
    charges: Mapped[list['InvoiceCharges']] = relationship(
        back_populates="invoice",
        cascade="all, delete-orphan"
    )
    expenses: Mapped[list['Expenses']] = relationship(
        back_populates='invoice',
        cascade='all, delete-orphan'
    )

# Invoice Items
class InvoiceItems(Base):
    __tablename__ = "invoice_items"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("invoices.id", ondelete="CASCADE"),
        index=True
    )

    description: Mapped[str]= mapped_column(String)
    quantity: Mapped[float] = mapped_column(default=1.0)

    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    unit_price_ex_vat: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    unit_price_inc_vat: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    markup_percentage: Mapped[float | None]

    # Monetary profit generated by this item's markup
    mark_up_percentage_profit: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    line_total: Mapped[Decimal | None] = mapped_column(Numeric(12 , 2))

    invoice: Mapped['Invoices'] = relationship(
        back_populates="items"
    )

# Invoice Payments
class InvoicePayments(Base):
    __tablename__ = "invoice_payments"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("invoices.id", ondelete="CASCADE"),
        index=True
    )

    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    payment_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    payment_method: Mapped[str | None]
    reference: Mapped[str | None]
    notes: Mapped[str | None] = mapped_column(String)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    invoice: Mapped['Invoices'] = relationship(
        back_populates="payments"
    )

# Invoice Charges
class InvoiceCharges(Base):
    __tablename__ = "invoice_charges"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("invoices.id", ondelete="CASCADE"),
        index=True
    )

    description: Mapped[str] = mapped_column(String)

    # labour, installation, callout, transport, maintenance, other
    charge_type: Mapped[str] = mapped_column(default="other")

    quantity: Mapped[float] = mapped_column(default=1.0)

    # Actual or estimated cost and selling prices
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    unit_price_ex_vat: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    unit_price_inc_vat: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))

    line_total: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    invoice: Mapped['Invoices'] = relationship(
        back_populates="charges"
    )

# Expenses table
class Expenses(Base):
    __tablename__ = 'expenses'

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    description: Mapped[str] = mapped_column(String)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),  index = True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey('invoices.id', ondelete='CASCADE'), index=True)
    
    invoice: Mapped["Invoices"] = relationship(
        back_populates='expenses'
    )

# Whatsapp generated quote models
class AIGeneratedQuote(Base):
    __tablename__ = "ai_generated_quotes"

    id = Column(Integer, primary_key=True, index=True)
    source = Column(String, default="whatsapp")  # whatsapp, email, manual
    raw_message = Column(String, nullable=False)

    extracted_client_name = Column(String, nullable=True)
    selected_client_name = Column(String, nullable=True)
    client_address = Column(String, nullable=True)
    client_city = Column(String, nullable=True)

    job_type = Column(String, nullable=True)
    location = Column(String, nullable=True)

    extracted_items = Column(JSON, nullable=True) # raw AI extracted items
    edited_items_json = Column(JSON, nullable=True)      # final reviewed items

    subtotal = Column(Float, nullable=True)
    tax = Column(Float, default=0)
    discount = Column(Float, default=0)
    total = Column(Float, nullable=True)

    status = Column(String, default="pending_review")
    # pending_client, pending_review, approved, rejected, converted

    validation_notes = Column(String, nullable=True)

    final_quote_id = Column(Integer, ForeignKey("quotes.id"), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)