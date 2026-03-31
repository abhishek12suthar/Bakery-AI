"""
FastAPI application entry point.

Startup:
  - APScheduler starts and registers the daily summary job.
Shutdown:
  - Scheduler is stopped cleanly.
"""

import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routes.webhook import router as webhook_router
from app.scheduler.jobs import send_daily_summaries
from app.storage.store import get_all_orders, get_flagged_orders
from app.summary.daily_summary import (
    generate_baker_summary,
    generate_delivery_summary,
    generate_owner_summary,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

# ── Scheduler ─────────────────────────────────────────────────────────────────

scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler.add_job(
        send_daily_summaries,
        trigger="cron",
        hour=settings.summary_hour,
        minute=settings.summary_minute,
        id="daily_summary",
        replace_existing=True,
    )
    scheduler.start()
    logger.info(
        "Scheduler started — daily summaries at %02d:%02d",
        settings.summary_hour,
        settings.summary_minute,
    )
    yield
    scheduler.shutdown()
    logger.info("Scheduler stopped.")


# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Bakery AI Order Processor",
    version="0.1.0",
    description="Multilingual SMS order processing for bakeries.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(webhook_router, tags=["Orders"])


# ── Health & info ─────────────────────────────────────────────────────────────

@app.get("/", tags=["Health"])
def root():
    return {"status": "running", "service": "Bakery AI Order Processor", "version": "0.1.0"}


# ── Summary endpoints ─────────────────────────────────────────────────────────

@app.get("/summary/baker", tags=["Summaries"])
def baker_summary(date: str | None = None):
    """Get baker production summary for a given date (default: tomorrow)."""
    return {"summary": generate_baker_summary(date)}


@app.get("/summary/delivery", tags=["Summaries"])
def delivery_summary(date: str | None = None):
    """Get delivery summary grouped by client for a given date (default: tomorrow)."""
    return {"summary": generate_delivery_summary(date)}


@app.get("/summary/owner", tags=["Summaries"])
def owner_summary(date: str | None = None):
    """Get owner overview: production totals + flagged orders."""
    return {"summary": generate_owner_summary(date)}


@app.post("/summary/send-now", tags=["Summaries"])
def trigger_summary_now():
    """Manually trigger the daily summary job (sends SMS if Twilio is configured)."""
    send_daily_summaries()
    return {"status": "sent"}


# ── Order inspection ──────────────────────────────────────────────────────────

@app.get("/orders", tags=["Orders"])
def all_orders():
    """List all stored orders."""
    return {"orders": [o.model_dump() for o in get_all_orders()]}


@app.get("/orders/flagged", tags=["Orders"])
def flagged_orders():
    """List orders that were flagged as unclear."""
    return {"flagged": [o.model_dump() for o in get_flagged_orders()]}


@app.get("/sessions", tags=["Bot"])
def active_sessions():
    """Show all active bot conversation sessions (for debugging)."""
    from app.bot.session import get_all_sessions
    sessions = get_all_sessions()
    return {
        "active_sessions": len(sessions),
        "sessions": {
            phone: {
                "state": s.state,
                "turns": len(s.history),
                "history": s.history,
            }
            for phone, s in sessions.items()
        },
    }
