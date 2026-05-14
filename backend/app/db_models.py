from __future__ import annotations

from typing import Optional

from sqlmodel import Field, SQLModel


class InventoryItemRow(SQLModel, table=True):
    """SQLModel table shape reserved for moving from JSON state to relational rows."""

    id: str = Field(primary_key=True)
    name: str
    category: str = "unknown"
    location: str = "unknown"
    quantity: float = 1
    unit: str = "item"
    first_seen_at: str
    last_seen_at: str
    expected_use_by_date: Optional[str] = None
    confidence: float = 0
    source: str = "manual"
    status: str = "unknown"
    confirmed: bool = False
    barcode: Optional[str] = None


class SnapshotRow(SQLModel, table=True):
    id: str = Field(primary_key=True)
    zone: str
    path: str
    captured_at: str
    status: str = "ok"
    brightness: Optional[float] = None
    blur_score: Optional[float] = None
    message: Optional[str] = None
