from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime, timezone


class OrderItem(BaseModel):
    product: str = Field(..., description="Canonical product name from catalog")
    quantity: int = Field(..., gt=0)


class ParsedOrder(BaseModel):
    """Output of the LLM parser after validation."""

    client_phone: str
    delivery_date: Optional[str] = Field(None, description="YYYY-MM-DD or null")
    items: list[OrderItem] = []
    unclear: bool = False
    notes: str = ""


class StoredOrder(BaseModel):
    """A single line item as stored in the backend."""

    client_phone: str
    delivery_date: Optional[str]
    product: str
    quantity: int
    unclear: bool
    notes: str
    raw_message: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
