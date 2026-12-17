import json
import unittest
from decimal import Decimal

from fastapi.encoders import jsonable_encoder
from sqlalchemy import Float

from app.models import QuoteItems
from app.schemas import QuoteRequest
from app.utils.quote_invoice_utils import build_quote_payload, calculate_quote_totals


def quote_request(item):
    return QuoteRequest.model_validate({
        "client_name": "Test Client",
        "client_address": "1 Main Street",
        "client_number": "123",
        "client_email": "test@example.com",
        "items": {"item1": item},
        "charges": {
            "labour1": {
                "description": "Labour",
                "quantity": 2.5,
                "unit_price": "200",
                "discounted": True,
            },
            "travel1": {
                "description": "Travel",
                "quantity": 0.5,
                "unit_price": "80",
                "discounted": True,
            },
        },
    })


class QuotePayloadTests(unittest.TestCase):
    def test_quote_items_accept_unit_cost_and_legacy_unit_price(self):
        canonical = quote_request({
            "description": "Cable",
            "quantity": 1.5,
            "unit_cost": "80",
        })
        legacy = quote_request({
            "description": "Cable",
            "quantity": 1.5,
            "unit_price": "80",
        })

        self.assertEqual(canonical.items["item1"].unit_cost, Decimal("80"))
        self.assertEqual(legacy.items["item1"].unit_cost, Decimal("80"))

    def test_quote_totals_preserve_fractional_quantities_and_discounts(self):
        data = quote_request({
            "description": "Cable",
            "quantity": 1.5,
            "unit_cost": "80",
        })

        total, items, charges, discount = calculate_quote_totals(
            data.items,
            data.charges,
        )

        self.assertEqual(total, Decimal("540.00"))
        self.assertEqual(discount, Decimal("150.00"))
        self.assertEqual(items[0]["quantity"], 1.5)
        self.assertEqual(charges[0]["line_total"], Decimal("350.00"))
        self.assertEqual(charges[0]["charge_type"], "true")
        self.assertEqual(charges[1]["line_total"], Decimal("40.00"))
        self.assertIsInstance(QuoteItems.__table__.c.quantity.type, Float)

    def test_discount_cannot_make_a_low_rate_charge_negative(self):
        data = QuoteRequest.model_validate({
            "client_name": "Test Client",
            "client_address": "1 Main Street",
            "client_number": "123",
            "client_email": "test@example.com",
            "items": {"item1": {
                "description": "Cable",
                "quantity": 1,
                "unit_cost": 0,
            }},
            "charges": {"charge1": {
                "description": "Labour",
                "quantity": 3,
                "unit_price": 80,
                "discounted": True,
            }},
        })

        total, _, charges, discount = calculate_quote_totals(
            data.items,
            data.charges,
        )

        self.assertEqual(total, Decimal("80.00"))
        self.assertEqual(charges[0]["line_total"], Decimal("80.00"))
        self.assertEqual(discount, Decimal("160.00"))

    def test_quote_payload_is_json_serializable_and_summarizes_labour(self):
        data = quote_request({
            "description": "Cable",
            "quantity": 1.5,
            "unit_cost": "80",
        })

        payload, total = build_quote_payload(data, "test-0001")
        encoded = jsonable_encoder(payload)
        json.dumps(encoded)

        self.assertEqual(total, Decimal("540.00"))
        self.assertEqual(payload["labour_hours"], 2.5)
        self.assertEqual(payload["total_labour"], Decimal("350.00"))
        self.assertNotIn("deposit_percent", payload)


if __name__ == "__main__":
    unittest.main()
