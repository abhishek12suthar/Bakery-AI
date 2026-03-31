"""
Scheduled jobs.

The daily summary job fires at the configured hour (default 18:00).
Twilio credentials are required for actual SMS sending.
If credentials are missing the summaries are logged instead.
"""

import logging

from app.config import settings
from app.summary.daily_summary import (
    generate_baker_summary,
    generate_delivery_summary,
    generate_owner_summary,
)

logger = logging.getLogger(__name__)


def _send_sms(to: str, body: str) -> None:
    """Send an SMS via Twilio, or log if credentials are not configured."""
    if not all([settings.twilio_account_sid, settings.twilio_auth_token, settings.twilio_from_number]):
        logger.info("[SMS simulation] To: %s\n%s", to, body)
        return

    from twilio.rest import Client  # deferred import — optional dependency path

    client = Client(settings.twilio_account_sid, settings.twilio_auth_token)
    message = client.messages.create(
        body=body,
        from_=settings.twilio_from_number,
        to=to,
    )
    logger.info("SMS sent to %s — SID: %s", to, message.sid)


def send_daily_summaries() -> None:
    """
    Runs at the scheduled time.
    Sends three SMS messages: baker, delivery driver, owner.
    """
    logger.info("Running daily summary job...")

    baker_text = generate_baker_summary()
    delivery_text = generate_delivery_summary()
    owner_text = generate_owner_summary()

    if settings.baker_phone:
        _send_sms(settings.baker_phone, baker_text)
    else:
        logger.warning("BAKER_PHONE not set — baker summary not sent:\n%s", baker_text)

    if settings.delivery_phone:
        _send_sms(settings.delivery_phone, delivery_text)
    else:
        logger.warning("DELIVERY_PHONE not set — delivery summary not sent:\n%s", delivery_text)

    if settings.owner_phone:
        _send_sms(settings.owner_phone, owner_text)
    else:
        logger.info("OWNER_PHONE not set — owner summary:\n%s", owner_text)

    logger.info("Daily summary job complete.")
