"""
In-memory storage backend — the default for the MVP.

All data lives in a module-level list.  Restarting the server clears it.
For production, replace this with the SheetsStore or a real database.
"""

import logging
from app.models import ParsedOrder, StoredOrder

logger = logging.getLogger(__name__)

_orders: list[StoredOrder] = []


def save_order(order: ParsedOrder, raw_message: str) -> None:
    """Expand a ParsedOrder into individual line items and append to store."""
    if not order.items:
        # Still store flagged/empty orders so nothing is silently lost
        record = StoredOrder(
            client_phone=order.client_phone,
            delivery_date=order.delivery_date,
            product="__none__",
            quantity=0,
            unclear=order.unclear,
            notes=order.notes,
            raw_message=raw_message,
        )
        _orders.append(record)
        logger.info("Stored empty/flagged order for %s", order.client_phone)
        return

    for item in order.items:
        record = StoredOrder(
            client_phone=order.client_phone,
            delivery_date=order.delivery_date,
            product=item.product,
            quantity=item.quantity,
            unclear=order.unclear,
            notes=order.notes,
            raw_message=raw_message,
        )
        _orders.append(record)

    logger.info(
        "Stored %d item(s) for %s (unclear=%s)",
        len(order.items),
        order.client_phone,
        order.unclear,
    )


def get_orders_for_date(delivery_date: str) -> list[StoredOrder]:
    """Return confirmed (non-flagged) orders for a given date."""
    return [
        o for o in _orders
        if o.delivery_date == delivery_date
        and not o.unclear
        and o.product != "__none__"
    ]


def get_all_orders() -> list[StoredOrder]:
    return list(_orders)


def get_flagged_orders() -> list[StoredOrder]:
    return [o for o in _orders if o.unclear]


def clear_all() -> None:
    """Used in tests."""
    _orders.clear()
