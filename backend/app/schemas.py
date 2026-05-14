from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal
from uuid import uuid4

AlertLevel = Literal["fresh", "use_soon", "likely_spoiled", "unknown", "needs_confirmation", "camera_attention", "pantry_photo_due"]
Location = Literal["fridge_top", "fridge_middle", "fridge_bottom", "freezer", "pantry", "unknown"]


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


@dataclass
class Snapshot:
    id: str
    zone: str
    path: str
    captured_at: str
    status: str = "ok"
    brightness: float | None = None
    blur_score: float | None = None
    message: str | None = None


@dataclass
class Detection:
    id: str
    snapshot_id: str
    label: str
    confidence: float
    bbox: list[float]
    zone: str
    source: str = "fixture"
    crop_path: str | None = None
    needs_confirmation: bool = False


@dataclass
class InventoryItem:
    id: str
    name: str
    category: str
    location: str
    quantity: float = 1
    unit: str = "item"
    first_seen_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    last_seen_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    expected_use_by_date: str | None = None
    confidence: float = 0.0
    source: str = "manual"
    status: str = "unknown"
    confirmed: bool = False
    barcode: str | None = None


@dataclass
class InventoryEvent:
    id: str
    item_id: str
    event_type: str
    occurred_at: str
    details: dict[str, Any]


@dataclass
class Alert:
    id: str
    level: AlertLevel
    item_id: str | None
    title: str
    message: str
    created_at: str
    acknowledged_at: str | None = None


@dataclass
class Recipe:
    id: str
    name: str
    ingredients: list[str]
    optional_ingredients: list[str]
    tags: list[str]
    steps: list[str]
    budget_stretch: bool = False


@dataclass
class RecipeSuggestion:
    recipe: Recipe
    score: float
    available: list[str]
    missing: list[str]
    uses_soon: list[str]

