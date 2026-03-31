"""
SMS / WhatsApp webhook routes.

POST /sms-webhook
  Real Twilio webhook (form-encoded: From, Body).
  Runs the conversational bot and replies via TwiML.
  Works for both SMS and WhatsApp Sandbox — same format.

POST /test-order
  JSON endpoint for local testing without Twilio.
  Simulates a single message through the bot.

POST /test-conversation
  JSON endpoint to simulate a full multi-turn conversation locally.
"""

import logging

from fastapi import APIRouter, Form
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from app.bot.responder import get_bot_reply
from app.bot.session import reset_session
from app.processor.order_processor import validate_and_process
from app.storage.store import save_order

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Twilio webhook (SMS + WhatsApp) ───────────────────────────────────────────

@router.post("/sms-webhook", response_class=PlainTextResponse)
async def sms_webhook(
    From: str = Form(...),
    Body: str = Form(...),
) -> str:
    """
    Receives inbound SMS or WhatsApp message from Twilio.
    Runs it through the conversational bot.
    Returns TwiML with the bot's reply — Twilio sends it back to the customer.
    """
    logger.info("Inbound | from=%s | body=%r", From, Body)

    reply_text, confirmed_order = get_bot_reply(phone=From, message=Body)

    if confirmed_order:
        validated = validate_and_process(confirmed_order.model_dump())
        save_order(validated, raw_message=Body)
        logger.info("Order saved for %s", From)

    # TwiML response — Twilio reads this and sends the reply to the customer
    twiml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f"<Message>{_escape(reply_text)}</Message>"
        "</Response>"
    )
    return twiml


# ── Local test: single message ────────────────────────────────────────────────

class MessageRequest(BaseModel):
    phone: str
    message: str


@router.post("/test-order")
async def test_order(req: MessageRequest) -> dict:
    """
    Send a single message through the bot.
    Returns the bot's reply and any confirmed order.
    """
    logger.info("Test | phone=%s | message=%r", req.phone, req.message)

    reply, confirmed_order = get_bot_reply(phone=req.phone, message=req.message)
    saved = False

    if confirmed_order:
        validated = validate_and_process(confirmed_order.model_dump())
        save_order(validated, raw_message=req.message)
        saved = True
        logger.info("Order saved for %s", req.phone)

    return {
        "bot_reply": reply,
        "order_saved": saved,
        "confirmed_order": confirmed_order.model_dump() if confirmed_order else None,
    }


# ── Local test: full conversation simulation ──────────────────────────────────

class ConversationRequest(BaseModel):
    phone: str
    messages: list[str]  # list of customer messages in order


@router.post("/test-conversation")
async def test_conversation(req: ConversationRequest) -> dict:
    """
    Simulate a full multi-turn conversation by sending a list of messages.
    Resets the session first so each test is clean.
    Returns the full transcript.
    """
    reset_session(req.phone)
    transcript = []

    for msg in req.messages:
        reply, confirmed_order = get_bot_reply(phone=req.phone, message=msg)

        turn = {"customer": msg, "bot": reply}

        if confirmed_order:
            validated = validate_and_process(confirmed_order.model_dump())
            save_order(validated, raw_message=msg)
            turn["order_saved"] = confirmed_order.model_dump()

        transcript.append(turn)

    return {"phone": req.phone, "transcript": transcript}


@router.delete("/session/{phone}")
async def clear_session(phone: str) -> dict:
    """Reset a customer's conversation session (useful for testing)."""
    reset_session(phone)
    return {"status": "session cleared", "phone": phone}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _escape(text: str) -> str:
    """Escape special XML characters for safe TwiML embedding."""
    return (
        text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#39;")
    )
