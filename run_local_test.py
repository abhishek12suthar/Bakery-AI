"""
Local test runner — no server, no Twilio, no HTTP.

Calls the parser, processor, storage, and summary functions directly.
Run with:  python run_local_test.py
"""

from app.parser.llm_parser import parse_order
from app.processor.order_processor import validate_and_process
from app.storage.memory_store import save_order, clear_all
from app.summary.daily_summary import (
    generate_baker_summary,
    generate_delivery_summary,
    generate_owner_summary,
)

# ── Test messages ─────────────────────────────────────────────────────────────

TEST_CASES = [
    {
        "label": "Test 1 — French",
        "phone": "+33600000001",
        "message": "Demain 12 baguettes et 6 croissants",
    },
    {
        "label": "Test 2 — English",
        "phone": "+44700000002",
        "message": "Tomorrow 5 white loaves",
    },
    {
        "label": "Test 3 — Portuguese",
        "phone": "+351900000003",
        "message": "Amanhã 10 pães e 3 croissants",
    },
    {
        "label": "Test 4 — Vague (must be flagged)",
        "phone": "+33600000004",
        "message": "Same as usual + 2 croissants",
    },
    {
        "label": "Test 5 — Mixed EN products",
        "phone": "+33600000005",
        "message": "Need 8 white loaves + 4 multigrain for Monday",
    },
    {
        "label": "Test 6 — Pain au chocolat (FR alias)",
        "phone": "+33600000006",
        "message": "Demain: 10 pains au chocolat et 20 baguettes",
    },
]


# ── Helpers ───────────────────────────────────────────────────────────────────

def separator(title: str = "") -> None:
    width = 60
    if title:
        side = (width - len(title) - 2) // 2
        print(f"\n{'-' * side} {title} {'-' * side}")
    else:
        print("-" * width)


def run_test(label: str, phone: str, message: str) -> None:
    separator(label)
    print(f"  Phone   : {phone}")
    print(f"  Message : {message}")
    print()

    # Step 1 — LLM parsing
    raw = parse_order(phone=phone, message=message)

    # Step 2 — deterministic validation
    order = validate_and_process(raw)

    # Step 3 — store
    save_order(order, raw_message=message)

    # Step 4 — display result
    status = "[FLAGGED]" if order.unclear else "[SUCCESS]"
    print(f"  Status        : {status}")
    print(f"  Delivery date : {order.delivery_date or 'not specified'}")

    if order.items:
        print("  Items:")
        for item in order.items:
            print(f"    - {item.product:<22} x {item.quantity}")
    else:
        print("  Items         : none")

    if order.notes:
        print(f"  Notes         : {order.notes}")


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    clear_all()

    print("\n===  BAKERY AI - LOCAL TEST RUN  ===")
    separator()

    for tc in TEST_CASES:
        run_test(**tc)

    # ── Summaries ─────────────────────────────────────────────────────────────
    separator("DAILY SUMMARIES")

    print("\nBAKER SUMMARY (production totals):\n")
    print(generate_baker_summary())

    print("\nDELIVERY SUMMARY (per client):\n")
    print(generate_delivery_summary())

    print("\nOWNER SUMMARY:\n")
    print(generate_owner_summary())

    separator()
    print("Done.\n")
