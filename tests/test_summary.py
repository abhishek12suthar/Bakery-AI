"""
Unit tests for the daily summary generator.
"""

import pytest
from datetime import date, timedelta

from app.processor.order_processor import validate_and_process
from app.storage.memory_store import clear_all, save_order
from app.summary.daily_summary import (
    generate_baker_summary,
    generate_delivery_summary,
    generate_owner_summary,
)


def tomorrow() -> str:
    return (date.today() + timedelta(days=1)).isoformat()


def seed_orders():
    """Insert a known set of orders for testing summaries."""
    clear_all()
    td = tomorrow()

    orders_data = [
        ("+33600000001", td, [("baguette", 12), ("croissant", 6)]),
        ("+33600000002", td, [("baguette", 8), ("chocolate_croissant", 4)]),
        ("+33600000003", td, [("white_loaf", 5), ("multigrain_loaf", 3)]),
    ]

    for phone, d, items in orders_data:
        raw = {
            "client_phone": phone,
            "delivery_date": d,
            "items": [{"product": p, "quantity": q} for p, q in items],
            "unclear": False,
            "notes": "",
        }
        order = validate_and_process(raw)
        save_order(order, raw_message="test")


class TestBakerSummary:
    def setup_method(self):
        seed_orders()

    def test_contains_date(self):
        summary = generate_baker_summary(tomorrow())
        assert tomorrow() in summary

    def test_correct_totals(self):
        summary = generate_baker_summary(tomorrow())
        # baguette: 12 + 8 = 20
        assert "Baguette: 20" in summary
        # croissant: 6
        assert "Croissant: 6" in summary
        # chocolate_croissant: 4
        assert "Chocolate Croissant: 4" in summary

    def test_empty_date_returns_no_orders(self):
        summary = generate_baker_summary("2000-01-01")
        assert "No confirmed orders" in summary


class TestDeliverySummary:
    def setup_method(self):
        seed_orders()

    def test_contains_all_clients(self):
        summary = generate_delivery_summary(tomorrow())
        assert "+33600000001" in summary
        assert "+33600000002" in summary
        assert "+33600000003" in summary

    def test_items_in_delivery(self):
        summary = generate_delivery_summary(tomorrow())
        assert "baguette" in summary
        assert "croissant" in summary


class TestOwnerSummary:
    def setup_method(self):
        clear_all()

    def test_no_flagged_orders(self):
        seed_orders()
        summary = generate_owner_summary(tomorrow())
        assert "No flagged orders" in summary

    def test_flagged_orders_shown(self):
        # Add a flagged order
        raw_flagged = {
            "client_phone": "+33600000099",
            "delivery_date": tomorrow(),
            "items": [],
            "unclear": True,
            "notes": "Vague message",
        }
        order = validate_and_process(raw_flagged)
        save_order(order, raw_message="same as usual")

        summary = generate_owner_summary(tomorrow())
        assert "flagged order" in summary.lower()
        assert "+33600000099" in summary
