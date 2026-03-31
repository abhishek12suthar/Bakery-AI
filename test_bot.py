"""
Standalone conversational bot test.
No server needed — calls bot logic directly.

Run: python test_bot.py
"""

import time

from app.bot.responder import get_bot_reply
from app.bot.session import reset_session
from app.processor.order_processor import validate_and_process
from app.storage.memory_store import clear_all, save_order

DIVIDER = "-" * 55


def run_conversation(label: str, phone: str, messages: list[str]) -> None:
    print(f"\n{'=' * 55}")
    print(f"  {label}")
    print(f"  Phone: {phone}")
    print("=" * 55)

    reset_session(phone)

    for msg in messages:
        print(f"\n  You : {msg}")
        time.sleep(0.5)   # small pause to avoid rate-limit bursts
        reply, confirmed_order = get_bot_reply(phone=phone, user_message=msg)
        print(f"  Bot : {reply}")

        if confirmed_order:
            validated = validate_and_process(confirmed_order.model_dump())
            save_order(validated, raw_message=msg)
            print()
            print("  *** ORDER SAVED ***")
            print(f"  Date  : {validated.delivery_date}")
            print(f"  Items : {[(i.product, i.quantity) for i in validated.items]}")

    print()


if __name__ == "__main__":
    clear_all()

    # ── Test 1: Clean English order ───────────────────────────────────────────
    run_conversation(
        label="Test 1 - Clean English order",
        phone="+919999000001",
        messages=[
            "Hi, I want 4 baguettes and 2 croissants for tomorrow",
            "yes",      # confirm summary
        ],
    )

    # ── Test 2: Missing quantity — bot asks ───────────────────────────────────
    run_conversation(
        label="Test 2 - Missing quantity",
        phone="+919999000002",
        messages=[
            "I need some croissants for Friday",
            "6 please",
            "yes",      # confirm summary
        ],
    )

    # ── Test 3: Unknown product — bot redirects ───────────────────────────────
    run_conversation(
        label="Test 3 - Product not in catalog (your number)",
        phone="+916376222134",
        messages=[
            "i want two strawberry pastry by tomorrow",
            "ok give me 2 chocolate croissants instead",
            "yes",      # confirm summary
        ],
    )

    # ── Test 4: French order ──────────────────────────────────────────────────
    run_conversation(
        label="Test 4 - French order",
        phone="+33600000010",
        messages=[
            "Bonjour, je voudrais 10 baguettes et 6 croissants pour demain",
            "oui",      # confirm summary
        ],
    )

    # ── Test 5: Customer cancels then reorders ────────────────────────────────
    run_conversation(
        label="Test 5 - Cancel then reorder",
        phone="+919999000005",
        messages=[
            "5 white loaves tomorrow",
            "no",
            "3 white loaves and 4 baguettes tomorrow",
            "yes",      # confirm summary
        ],
    )

    print(DIVIDER)
    print("All tests done.")
    print(DIVIDER)
