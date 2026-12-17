from datetime import date, timedelta
from app.schemas import QuoteRequest, InvoiceRequest
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
ONE = Decimal("1")

def money(value):
    if value is None:
        return ZERO
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def slugify_name(name: str):
    import re
    name = name.lower()
    name = re.sub(r'[^a-z0-9]', '', name)
    return name
# qute functions

def calculate_quote_totals(items: dict, charges: dict = None):
    subtotal = ZERO
    total_discount = ZERO
    structured_items = []
    structured_charges = []

    # Quote item unit_cost is the purchase cost; retain the existing 25% markup.
    for item in items.values():
        unit_cost = money(item.unit_cost)
        unit_price = money(unit_cost * Decimal("1.25"))
        quantity = Decimal(str(item.quantity))

        line_total = money(quantity * unit_price)
        subtotal += line_total

        structured_items.append({
            "description": item.description,
            "quantity": float(quantity),
            "unit_cost": unit_cost,
            "unit_price": unit_price,
            "unit_price_ex_vat": unit_price,
            "unit_price_inc_vat": unit_price,
            "markup_percentage": 25.0,
            "total_price": line_total,
            "line_total": line_total,
        })

    # Calculate labour and other charges separately.
    for charge in (charges or {}).values():
        unit_price = money(charge.unit_price)
        quantity = Decimal(str(charge.quantity))

        unit_cost = (
            money(charge.unit_cost)
            if charge.unit_cost is not None
            else None
        )

        if charge.discounted:
            first_hour_quantity = min(quantity, ONE)
            extra_hours = max(quantity - ONE, ZERO)
            discounted_hour_price = max(
                unit_price - Decimal("100"),
                ZERO,
            )
            line_total = money(
                first_hour_quantity * unit_price
                + extra_hours * discounted_hour_price
            )
        else:
            line_total = money(quantity * unit_price)

        discount = money(quantity * unit_price - line_total)
        subtotal += line_total
        total_discount += discount

        structured_charges.append({
            "description": charge.description,
            "quantity": float(quantity),
            "unit_cost": unit_cost,
            "unit_price": unit_price,
            "line_total": line_total,
            "discount": discount,
            "discounted": charge.discounted,
            "charge_type": str(charge.discounted).lower(),
        })

    return (
        money(subtotal),
        structured_items,
        structured_charges,
        money(total_discount),
    )



def build_quote_payload(data: QuoteRequest, quote_number: str):
    total_amount, structured_items, structured_charges, discount = (
        calculate_quote_totals(
            data.items,
            data.charges
        )
    )

    today = date.today()
    labour_items = [
        line
        for line in structured_items + structured_charges
        if "labour" in line["description"].casefold()
        or "labor" in line["description"].casefold()
    ]
    labour_charges = [
        line
        for line in structured_charges
        if "labour" in line["description"].casefold()
        or "labor" in line["description"].casefold()
    ]

    payload = {
        "quote_number": quote_number,
        "client_name": data.client_name,
        "client_address": data.client_address,
        "client_number": data.client_number,
        "client_email": data.client_email,

        "date_created": today.isoformat(),
        "valid_until": (today + timedelta(days=14)).isoformat(),

        "currency": "R",

        "items": structured_items,
        "charges": structured_charges,

        "subtotal": total_amount,
        "tax": ZERO,
        "discount": discount,
        "total": total_amount,

        "labour_hours": float(sum(
            (Decimal(str(line["quantity"])) for line in labour_charges),
            ZERO,
        )),
        "total_labour": money(sum(
            (line["line_total"] for line in labour_items),
            ZERO,
        )),
        "notes": "Quotation valid for 14 days",

        "show_pricing": data.show_pricing,
    }

    return payload, total_amount

# Invoice functions
def calculate_invoice_totals(data: InvoiceRequest):
    markup_rate = money(data.client_rate) / Decimal("100")

    materials_subtotal = ZERO
    charges_subtotal = ZERO

    structured_items = []
    structured_charges = []

    for item in data.items.values():

        unit_cost = money(item.unit_price)

        unit_price_ex_vat = money(
            unit_cost * (ONE + markup_rate)
        )

        # VAT is currently zero.
        unit_price_inc_vat = unit_price_ex_vat
        quantity = money(item.quantity)

        line_total = money(
            quantity * unit_price_inc_vat
        )

        materials_subtotal += line_total

        structured_items.append({
            "description": item.description,
            "quantity": quantity,
            "unit_cost": unit_cost,
            "unit_price_ex_vat": unit_price_ex_vat,
            "unit_price_inc_vat": unit_price_inc_vat,
            "line_total": line_total,
        })

    for charge in (data.charges or {}).values():

        unit_price = money(charge.unit_price)

        # VAT is currently zero.
        unit_price_ex_vat = unit_price
        unit_price_inc_vat = unit_price

        quantity = money(charge.quantity)

        norm_total = unit_price_inc_vat * quantity

        if charge.discounted:
            line_total = money(
                unit_price_inc_vat
                + ((quantity - ONE) * (unit_price_inc_vat - Decimal("100")))
            )
        else:
            line_total = money(
                quantity * unit_price_inc_vat
            )

        unit_cost = (
            money(charge.unit_cost)
            if charge.unit_cost is not None
            else None
        )

        charge_discount = money(norm_total - line_total)

        charges_subtotal += line_total

        structured_charges.append({
            "description": charge.description,
            "quantity": quantity,
            "unit_cost": unit_cost,
            "unit_price_ex_vat": unit_price_ex_vat,
            "unit_price_inc_vat": unit_price_inc_vat,
            "discounted": charge.discounted,
            "line_total": line_total,
            "discount": charge_discount,
        })

    subtotal = money(materials_subtotal + charges_subtotal)

    # Material markup profit only.
    total_markup_profit = money(
        sum(
            (
                item["quantity"] *
                (item["unit_price_ex_vat"] - item["unit_cost"])
                for item in structured_items
            ),
            ZERO
        )
    )

    return (
        subtotal,
        structured_items,
        structured_charges,
        total_markup_profit
    )



def build_invoice_payload(data: InvoiceRequest, invoice_number: str):
    (
        total_amount,
        structured_items,
        structured_charges,
        total_markup_profit
    ) = calculate_invoice_totals(data)
    discount = money(sum(
        charge["discount"]
        for charge in structured_charges
    ))
    payload = {
        "invoice_number": invoice_number,
        "client_name": data.client_name,
        "client_address": data.client_address,
        "client_number": data.client_number,
        "date_created": date.today().isoformat(),
        "currency": "R",
        "client_rate": data.client_rate,
        "items": structured_items,
        "charges": structured_charges,
        "subtotal": total_amount,
        "tax": ZERO,
        "discount": discount,
        "total": total_amount,
        "total_markup_profit": total_markup_profit,
        "notes": "Finalized invoice",
    }

    return payload, total_amount
