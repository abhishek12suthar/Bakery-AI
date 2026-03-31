"""
Daily summary generator.

Produces three SMS-ready text blocks:
  A. Baker summary   — total quantities per product
  B. Delivery summary — orders grouped by client phone
  C. Owner summary    — A + flagged order count
"""

import logging
from collections import defaultdict
from datetime import date, timedelta

from app.storage.store import get_flagged_orders, get_orders_for_date

logger = logging.getLogger(__name__)


def _tomorrow() -> str:
    return (date.today() + timedelta(days=1)).isoformat()


# ── A. Baker summary ──────────────────────────────────────────────────────────

def generate_baker_summary(delivery_date: str | None = None) -> str:
    """
    Returns a plain-text SMS for the baker showing production totals.

    Example output:
        PRODUCTION - 2024-03-28:
        • Baguette: 34
        • Chocolate Croissant: 48
        • Croissant: 96
    """
    target = delivery_date or _tomorrow()
    orders = get_orders_for_date(target)

    totals: dict[str, int] = defaultdict(int)
    for order in orders:
        totals[order.product] += order.quantity

    if not totals:
        return f"PRODUCTION - {target}:\nNo confirmed orders."

    lines = [f"PRODUCTION - {target}:"]
    for product in sorted(totals):
        label = product.replace("_", " ").title()
        lines.append(f"  - {label}: {totals[product]}")

    summary = "\n".join(lines)
    logger.info("Baker summary for %s:\n%s", target, summary)
    return summary


# ── B. Delivery summary ───────────────────────────────────────────────────────

def generate_delivery_summary(delivery_date: str | None = None) -> str:
    """
    Returns a plain-text SMS for the delivery driver grouped by client.

    Example output:
        DELIVERIES - 2024-03-28:
        +33600000001 → 12x baguette, 6x croissant
        +33600000002 → 8x baguette, 24x croissant
    """
    target = delivery_date or _tomorrow()
    orders = get_orders_for_date(target)

    by_client: dict[str, list[str]] = defaultdict(list)
    for order in orders:
        label = f"{order.quantity}x {order.product.replace('_', ' ')}"
        by_client[order.client_phone].append(label)

    if not by_client:
        return f"DELIVERIES - {target}:\nNo confirmed deliveries."

    lines = [f"DELIVERIES - {target}:"]
    for phone in sorted(by_client):
        items_str = ", ".join(by_client[phone])
        lines.append(f"  {phone}: {items_str}")

    summary = "\n".join(lines)
    logger.info("Delivery summary for %s:\n%s", target, summary)
    return summary


# ── C. Owner summary ──────────────────────────────────────────────────────────

def generate_owner_summary(delivery_date: str | None = None) -> str:
    """
    Returns a combined summary for the owner:
    production totals + count of flagged orders needing review.
    """
    baker = generate_baker_summary(delivery_date)
    flagged = get_flagged_orders()

    if flagged:
        flag_section = (
            f"\n\n[!] {len(flagged)} flagged order(s) need review:\n"
            + "\n".join(
                f"  - {o.client_phone}: {o.raw_message!r} ({o.notes})"
                for o in flagged
            )
        )
    else:
        flag_section = "\n\nNo flagged orders."

    return baker + flag_section
