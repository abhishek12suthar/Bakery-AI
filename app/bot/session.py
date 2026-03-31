"""
Per-phone conversation session store.

Each customer gets their own session that tracks:
  - conversation history  (sent to LLM on every turn)
  - state                 (collecting | awaiting_confirmation | done)
  - pending_order         (filled when LLM says order is complete, cleared after YES)

All data is in-memory — clears on server restart.
For production, swap _sessions for a Redis/DB-backed store.
"""

from dataclasses import dataclass, field
from typing import Optional
from app.models import ParsedOrder


@dataclass
class Session:
    # Full chat history [{"role": "user"|"assistant", "content": "..."}]
    history: list[dict] = field(default_factory=list)

    # "collecting"            → still gathering order details
    # "awaiting_confirmation" → summary sent, waiting for YES/NO
    # "done"                  → order confirmed and saved (session resets)
    state: str = "collecting"

    # Holds the extracted ParsedOrder while waiting for customer confirmation
    pending_order: Optional[ParsedOrder] = None


# phone number → Session
_sessions: dict[str, Session] = {}


def get_session(phone: str) -> Session:
    if phone not in _sessions:
        _sessions[phone] = Session()
    return _sessions[phone]


def reset_session(phone: str) -> None:
    """Call after a confirmed order or explicit cancel."""
    _sessions[phone] = Session()


def get_all_sessions() -> dict[str, Session]:
    """For debugging/admin purposes."""
    return dict(_sessions)
