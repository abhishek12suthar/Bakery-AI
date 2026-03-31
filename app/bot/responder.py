"""
Conversational bot responder.

Flow per incoming message:
  1. If session is "awaiting_confirmation":
       YES  → save order, reset session, return thank-you
       NO   → go back to collecting
       else → ask again
  2. Otherwise, add message to history and call LLM.
     LLM returns JSON with:
       reply          → text sent back to customer
       order_complete → true when all details are known
       order          → extracted order data (only when complete)
  3. If order_complete, set session to "awaiting_confirmation"
     and store the pending ParsedOrder.

The caller (webhook) only needs to call get_bot_reply() and send back
whatever string it returns.
"""

import json
import logging
import re
from datetime import date
from typing import Optional

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.bot.session import Session, get_session, reset_session
from app.config import settings
from app.models import OrderItem, ParsedOrder

logger = logging.getLogger(__name__)

# ── LLM ───────────────────────────────────────────────────────────────────────

_llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0.4,       # slight warmth for natural conversation
    api_key=settings.openai_api_key,
    max_tokens=300,        # keep replies short — this is SMS/WhatsApp
)

# ── Confirmation keywords per language ────────────────────────────────────────

_YES = {"yes", "oui", "sim", "y", "ok", "yep", "yeah", "confirm", "sure", "yup"}
_NO  = {"no", "non", "nao", "nao", "n", "cancel", "annuler", "cancelar", "nope"}

# ── System prompt ─────────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """\
You are a warm, helpful bakery order assistant on WhatsApp/SMS.
TODAY IS: {today}

AVAILABLE PRODUCTS — use ONLY these exact keys in the order JSON:
  baguette           (en: baguette/bread,  fr: pain/baguette,  pt: pao/paes)
  croissant          (en/fr/pt: croissant)
  chocolate_croissant(en: chocolate croissant, fr: pain au chocolat, pt: croissant de chocolate)
  white_loaf         (en: white loaf,       fr: pain blanc,     pt: pao branco)
  multigrain_loaf    (en: multigrain,        fr: pain multigrain,pt: pao multigrão)

CONVERSATION RULES:
1. Reply in the SAME language the customer writes in.
2. Keep replies SHORT — max 3 lines. This is messaging, not email.
3. Be warm and friendly but efficient.
4. Collect everything needed: product(s) + quantity(ies) + delivery date.
5. If delivery date is missing → assume tomorrow and include it in the summary.
6. If a product is NOT in the catalog → say you don't carry it and offer alternatives.
7. If quantity is missing → ask for it specifically.
8. NEVER accept a product outside the catalog.

CRITICAL RULE ABOUT order_complete:
- Set order_complete = TRUE the moment you have ALL information (products + quantities + date).
- Do NOT ask "is that correct?" first — go straight to the summary with order_complete=true.
- When order_complete=true, your reply MUST be the full order summary ending with:
  "Reply YES to confirm or NO to change."
- Set order_complete = FALSE only when you are STILL missing information.
- Do NOT ask the user to confirm twice.

OUTPUT FORMAT — return ONLY valid JSON, no extra text, no markdown:
{{
  "reply": "your message to the customer",
  "order_complete": false,
  "order": null
}}

When ALL details are known (set immediately — do not ask "is that correct?" first):
{{
  "reply": "Order summary:\\n- 4x baguette\\n- 2x croissant\\nDelivery: 2026-03-28\\nReply YES to confirm or NO to change.",
  "order_complete": true,
  "order": {{
    "delivery_date": "YYYY-MM-DD",
    "items": [
      {{"product": "canonical_key", "quantity": 3}}
    ]
  }}
}}
"""

# ── Public API ────────────────────────────────────────────────────────────────

def get_bot_reply(phone: str, user_message: str) -> tuple[str, Optional[ParsedOrder]]:
    """
    Main entry point called by the webhook.

    Returns:
      (reply_text, confirmed_order_or_None)

    confirmed_order is set only when the customer replies YES to the summary.
    The caller should save it to storage.
    """
    session = get_session(phone)

    # ── Confirmation state: waiting for YES / NO ──────────────────────────────
    if session.state == "awaiting_confirmation":
        return _handle_confirmation(phone, session, user_message)

    # ── Collecting state: normal conversation ─────────────────────────────────
    return _handle_conversation(phone, session, user_message)


# ── Internal helpers ──────────────────────────────────────────────────────────

def _handle_confirmation(
    phone: str, session: Session, user_message: str
) -> tuple[str, Optional[ParsedOrder]]:
    """Handle YES / NO when bot is waiting for order confirmation."""
    normalized = user_message.strip().lower()

    if normalized in _YES:
        order = session.pending_order
        reset_session(phone)
        logger.info("Order confirmed by %s", phone)
        return (
            "Your order is confirmed! Thank you. "
            "We will have everything ready for you.",
            order,
        )

    if normalized in _NO:
        session.state = "collecting"
        session.pending_order = None
        logger.info("Order cancelled by %s — restarting", phone)
        return "No problem! Let's start over. What would you like to order?", None

    # Unclear response — nudge
    return "Please reply YES to confirm your order or NO to change it.", None


def _handle_conversation(
    phone: str, session: Session, user_message: str
) -> tuple[str, Optional[ParsedOrder]]:
    """Send message history + new input to the LLM and process the response."""
    session.history.append({"role": "user", "content": user_message})

    today = date.today().isoformat()
    messages = [SystemMessage(content=_SYSTEM_PROMPT.format(today=today))]

    for entry in session.history:
        if entry["role"] == "user":
            messages.append(HumanMessage(content=entry["content"]))
        else:
            messages.append(AIMessage(content=entry["content"]))

    try:
        response = _llm.invoke(messages)
        raw = response.content.strip()

        if not raw:
            raise ValueError("LLM returned empty response")

        # Strip markdown code fences if LLM wraps output
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.MULTILINE).strip()

        # Find first JSON object in response (guards against extra text)
        json_match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not json_match:
            raise ValueError(f"No JSON found in response: {raw[:100]!r}")

        result = json.loads(json_match.group())

    except Exception as exc:
        logger.error("Bot LLM error for %s: %s | raw=%r", phone, exc,
                     getattr(locals().get("response", None), "content", "N/A"))
        fallback = "Sorry, I had a small problem. Could you repeat your order?"
        fallback_json = json.dumps({"reply": fallback, "order_complete": False, "order": None})
        session.history.append({"role": "assistant", "content": fallback_json})
        return fallback, None

    reply: str = result.get("reply", "Sorry, I did not understand. Could you try again?")
    # Store the FULL JSON string as the assistant turn so the LLM always
    # sees consistent JSON in history and doesn't revert to plain text.
    session.history.append({"role": "assistant", "content": json.dumps(result)})

    # ── Order is ready — move to confirmation state ───────────────────────────
    if result.get("order_complete") and result.get("order"):
        try:
            order_data = result["order"]
            items = [
                OrderItem(product=i["product"], quantity=int(i["quantity"]))
                for i in order_data.get("items", [])
            ]
            session.pending_order = ParsedOrder(
                client_phone=phone,
                delivery_date=order_data.get("delivery_date"),
                items=items,
                unclear=False,
                notes="",
            )
            session.state = "awaiting_confirmation"
            logger.info("Order ready for %s — awaiting confirmation", phone)
        except Exception as exc:
            logger.error("Could not build pending order for %s: %s", phone, exc)

    return reply, None
