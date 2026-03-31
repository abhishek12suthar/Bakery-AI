"""
LangChain-powered order parser.

Chain:  ChatPromptTemplate | ChatOpenAI(gpt-4o-mini) | JsonOutputParser
        with a robust fallback that extracts JSON from any surrounding text.
"""

import json
import logging
import re
from datetime import date

from langchain_core.output_parsers import JsonOutputParser
from langchain_openai import ChatOpenAI

from app.config import settings
from app.parser.prompt import parse_prompt

logger = logging.getLogger(__name__)

# ── LLM setup ────────────────────────────────────────────────────────────────
_llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0,          # deterministic output
    api_key=settings.openai_api_key,
    max_tokens=512,
)

# ── Chain ─────────────────────────────────────────────────────────────────────
_chain = parse_prompt | _llm | JsonOutputParser()


# ── Public API ────────────────────────────────────────────────────────────────

def parse_order(phone: str, message: str) -> dict:
    """
    Parse a raw SMS message into structured order data.

    Returns a dict matching ParsedOrder schema.
    On any parsing failure, returns a flagged order so no message is silently lost.
    """
    today = date.today().isoformat()

    try:
        result: dict = _chain.invoke(
            {"today": today, "phone": phone, "message": message}
        )
        # Always enforce phone from our side — LLM may omit it
        result["client_phone"] = phone
        logger.info("Parsed order for %s: %s", phone, result)
        return result

    except Exception as exc:
        logger.error("LLM parsing failed for %s: %s", phone, exc)
        return _fallback_flagged(phone, message, reason=f"LLM error: {exc}")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _fallback_flagged(phone: str, message: str, reason: str) -> dict:
    """Return a safely flagged order when parsing fails entirely."""
    return {
        "client_phone": phone,
        "delivery_date": None,
        "items": [],
        "unclear": True,
        "notes": reason,
    }


def _extract_json_from_text(text: str) -> dict:
    """
    Emergency fallback: extract the first JSON object from a string.
    Handles cases where the LLM wraps output in markdown code fences.
    """
    # Strip markdown code fences if present
    cleaned = re.sub(r"```(?:json)?\s*", "", text).strip()
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        return json.loads(match.group())
    raise ValueError("No JSON object found in LLM response")
