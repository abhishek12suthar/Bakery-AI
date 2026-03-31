"""
Google Sheets storage backend (optional).

Setup:
  1. Create a Google Cloud service account and download credentials JSON.
  2. Share your Google Sheet with the service account email.
  3. Set in .env:
       STORAGE_BACKEND=sheets
       GOOGLE_SHEETS_ID=<your-sheet-id>
       GOOGLE_CREDENTIALS_PATH=credentials.json

Sheet structure (auto-created if worksheet is empty):
  client_phone | delivery_date | product | quantity | unclear | notes | raw_message | created_at
"""

import logging
from datetime import datetime

import gspread
from google.oauth2.service_account import Credentials

from app.config import settings
from app.models import ParsedOrder, StoredOrder

logger = logging.getLogger(__name__)

_SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

_HEADERS = [
    "client_phone",
    "delivery_date",
    "product",
    "quantity",
    "unclear",
    "notes",
    "raw_message",
    "created_at",
]


def _get_worksheet() -> gspread.Worksheet:
    creds = Credentials.from_service_account_file(
        settings.google_credentials_path, scopes=_SCOPES
    )
    client = gspread.authorize(creds)
    sheet = client.open_by_key(settings.google_sheets_id)
    try:
        ws = sheet.worksheet("orders")
    except gspread.WorksheetNotFound:
        ws = sheet.add_worksheet(title="orders", rows=1000, cols=len(_HEADERS))
        ws.append_row(_HEADERS)
        logger.info("Created 'orders' worksheet with headers")
    return ws


def save_order(order: ParsedOrder, raw_message: str) -> None:
    ws = _get_worksheet()
    now = datetime.utcnow().isoformat()

    if not order.items:
        ws.append_row(
            [
                order.client_phone,
                order.delivery_date or "",
                "__none__",
                0,
                str(order.unclear),
                order.notes,
                raw_message,
                now,
            ]
        )
        return

    for item in order.items:
        ws.append_row(
            [
                order.client_phone,
                order.delivery_date or "",
                item.product,
                item.quantity,
                str(order.unclear),
                order.notes,
                raw_message,
                now,
            ]
        )
    logger.info("Saved %d row(s) to Google Sheets", len(order.items))


def get_orders_for_date(delivery_date: str) -> list[StoredOrder]:
    ws = _get_worksheet()
    records = ws.get_all_records()
    return [
        StoredOrder(**{**r, "unclear": r["unclear"] == "True"})
        for r in records
        if r["delivery_date"] == delivery_date
        and r["unclear"] == "False"
        and r["product"] != "__none__"
    ]


def get_all_orders() -> list[StoredOrder]:
    ws = _get_worksheet()
    records = ws.get_all_records()
    return [StoredOrder(**{**r, "unclear": r["unclear"] == "True"}) for r in records]


def get_flagged_orders() -> list[StoredOrder]:
    ws = _get_worksheet()
    records = ws.get_all_records()
    return [
        StoredOrder(**{**r, "unclear": r["unclear"] == "True"})
        for r in records
        if r["unclear"] == "True"
    ]


def clear_all() -> None:
    ws = _get_worksheet()
    ws.clear()
    ws.append_row(_HEADERS)
