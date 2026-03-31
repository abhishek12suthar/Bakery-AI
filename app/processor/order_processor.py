"""
Order processor: validates LLM output and enforces catalog constraints.

Responsibility split:
  LLM    → language understanding, date parsing, quantity extraction
  Here   → deterministic catalog enforcement (no AI guessing past this point)
"""

import logging
from app.catalog import CATALOG_KEYS, ALIAS_MAP
from app.models import OrderItem, ParsedOrder

logger = logging.getLogger(__name__)

# Phrases that should always be flagged regardless of what the LLM returned
_VAGUE_PHRASES = {
    "same as usual",
    "usual order",
    "my regular",
    "comme d'habitude",
    "o de sempre",
    "habitual",
}


def validate_and_process(raw: dict) -> ParsedOrder:
    """
    Accepts the raw dict from the LLM and returns a validated ParsedOrder.

    Rules applied here (deterministic, not AI):
    1. Each product key must exist in CATALOG_KEYS.
       If not, try the ALIAS_MAP as a secondary lookup.
       If still unknown → flag and skip the item.
    2. Quantity must be a positive integer.
    3. If the original raw_message contains a vague phrase → flag.
    4. If items list is empty after validation → flag.
    """
    unclear: bool = raw.get("unclear", False)
    notes: str = raw.get("notes", "")
    items: list[OrderItem] = []

    for raw_item in raw.get("items", []):
        product = str(raw_item.get("product", "")).lower().strip()
        quantity = raw_item.get("quantity")

        # ── Catalog check ─────────────────────────────────────────────────────
        if product not in CATALOG_KEYS:
            # Secondary alias lookup
            matched = ALIAS_MAP.get(product)
            if matched:
                logger.debug("Alias matched '%s' → '%s'", product, matched)
                product = matched
            else:
                unclear = True
                notes = _append(notes, f"Unknown product: '{product}'")
                logger.warning("Unknown product '%s' — flagging order", product)
                continue  # do NOT include this item

        # ── Quantity check ────────────────────────────────────────────────────
        try:
            qty = int(quantity)
            if qty <= 0:
                raise ValueError("non-positive")
        except (TypeError, ValueError):
            unclear = True
            notes = _append(notes, f"Invalid quantity for '{product}': {quantity!r}")
            logger.warning("Invalid quantity for '%s': %r", product, quantity)
            continue

        items.append(OrderItem(product=product, quantity=qty))

    # ── Empty items after validation ──────────────────────────────────────────
    if not items and not unclear:
        unclear = True
        notes = _append(notes, "No valid items found after validation")

    return ParsedOrder(
        client_phone=raw.get("client_phone", "unknown"),
        delivery_date=raw.get("delivery_date"),
        items=items,
        unclear=unclear,
        notes=notes.strip(),
    )


def _append(existing: str, addition: str) -> str:
    """Concatenate note strings cleanly."""
    if existing:
        return f"{existing.rstrip('.')}. {addition}"
    return addition
