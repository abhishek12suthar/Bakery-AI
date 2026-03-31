"""
Unit tests for the order processor (catalog validation layer).

These tests do NOT call the OpenAI API — they test the deterministic
processor logic using pre-built "LLM output" dicts.

Run:  pytest tests/ -v
"""

import pytest
from datetime import date, timedelta

from app.processor.order_processor import validate_and_process
from app.storage.memory_store import clear_all, get_all_orders, save_order


# ── Helpers ───────────────────────────────────────────────────────────────────

def tomorrow() -> str:
    return (date.today() + timedelta(days=1)).isoformat()


def make_raw(
    phone="+33600000001",
    delivery_date=None,
    items=None,
    unclear=False,
    notes="",
) -> dict:
    return {
        "client_phone": phone,
        "delivery_date": delivery_date or tomorrow(),
        "items": items or [],
        "unclear": unclear,
        "notes": notes,
    }


# ── Test cases ────────────────────────────────────────────────────────────────

class TestValidOrders:
    """Test case 1: "Demain 12 baguettes et 6 croissants" (FR)"""

    def test_french_baguettes_croissants(self):
        raw = make_raw(
            items=[
                {"product": "baguette", "quantity": 12},
                {"product": "croissant", "quantity": 6},
            ]
        )
        order = validate_and_process(raw)
        assert order.unclear is False
        assert len(order.items) == 2
        products = {i.product: i.quantity for i in order.items}
        assert products["baguette"] == 12
        assert products["croissant"] == 6

    """Test case 2: "Tomorrow 5 white loaves" (EN)"""

    def test_english_white_loaves(self):
        raw = make_raw(
            items=[{"product": "white_loaf", "quantity": 5}]
        )
        order = validate_and_process(raw)
        assert order.unclear is False
        assert order.items[0].product == "white_loaf"
        assert order.items[0].quantity == 5

    """Test case 3: "Amanhã 10 pães e 3 croissants" (PT)"""

    def test_portuguese_paes_croissants(self):
        # LLM should map "pães" → "baguette" and return canonical key
        raw = make_raw(
            items=[
                {"product": "baguette", "quantity": 10},
                {"product": "croissant", "quantity": 3},
            ]
        )
        order = validate_and_process(raw)
        assert order.unclear is False
        assert len(order.items) == 2

    def test_mixed_products(self):
        raw = make_raw(
            items=[
                {"product": "baguette", "quantity": 8},
                {"product": "multigrain_loaf", "quantity": 4},
                {"product": "chocolate_croissant", "quantity": 6},
            ]
        )
        order = validate_and_process(raw)
        assert order.unclear is False
        assert len(order.items) == 3

    def test_alias_fallback_in_processor(self):
        """Processor should resolve aliases the LLM missed."""
        raw = make_raw(
            items=[{"product": "pain au chocolat", "quantity": 5}]  # alias, not key
        )
        order = validate_and_process(raw)
        assert order.unclear is False
        assert order.items[0].product == "chocolate_croissant"


class TestFlaggedOrders:
    """Test case 4: "Same as usual + 2 croissants" → must be flagged"""

    def test_same_as_usual_flagged(self):
        raw = make_raw(
            unclear=True,
            notes="Message contains vague reference: 'same as usual'",
            items=[{"product": "croissant", "quantity": 2}],
        )
        order = validate_and_process(raw)
        assert order.unclear is True
        assert "same as usual" in order.notes.lower() or "vague" in order.notes.lower()

    def test_unknown_product_flagged(self):
        raw = make_raw(
            items=[{"product": "sourdough_rye", "quantity": 3}]  # not in catalog
        )
        order = validate_and_process(raw)
        assert order.unclear is True
        assert len(order.items) == 0  # unknown item dropped

    def test_zero_quantity_flagged(self):
        raw = make_raw(
            items=[{"product": "baguette", "quantity": 0}]
        )
        order = validate_and_process(raw)
        assert order.unclear is True

    def test_missing_quantity_flagged(self):
        raw = make_raw(
            items=[{"product": "baguette", "quantity": None}]
        )
        order = validate_and_process(raw)
        assert order.unclear is True

    def test_empty_items_flagged(self):
        raw = make_raw(items=[])
        order = validate_and_process(raw)
        assert order.unclear is True


class TestStorage:
    def setup_method(self):
        clear_all()

    def test_save_and_retrieve(self):
        raw = make_raw(
            phone="+33600000099",
            items=[{"product": "baguette", "quantity": 10}],
        )
        order = validate_and_process(raw)
        save_order(order, raw_message="Demain 10 baguettes")
        all_orders = get_all_orders()
        assert len(all_orders) == 1
        assert all_orders[0].product == "baguette"
        assert all_orders[0].quantity == 10

    def test_multiple_items_stored_as_rows(self):
        raw = make_raw(
            items=[
                {"product": "baguette", "quantity": 12},
                {"product": "croissant", "quantity": 6},
            ]
        )
        order = validate_and_process(raw)
        save_order(order, raw_message="test")
        assert len(get_all_orders()) == 2
