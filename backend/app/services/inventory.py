from __future__ import annotations

from datetime import datetime

from backend.app.schemas import Detection, InventoryEvent, InventoryItem, new_id
from backend.app.services.freshness import expected_use_by, freshness_status


def merge_detections(existing: list[InventoryItem], detections: list[Detection]) -> tuple[list[InventoryItem], list[InventoryEvent]]:
    items = list(existing)
    events: list[InventoryEvent] = []
    by_key = {(item.name.lower(), item.location): item for item in items}
    now = datetime.utcnow().isoformat()

    for detection in detections:
        normalized_label = detection.label.lower()
        key_label = f"{normalized_label}:{detection.id}" if normalized_label == "unknown" else normalized_label
        key = (key_label, detection.zone)
        item = by_key.get(key)
        if item:
            item.last_seen_at = now
            item.confidence = max(item.confidence, detection.confidence)
            item.status = freshness_status(item.name, item.first_seen_at)
            events.append(
                InventoryEvent(
                    id=new_id("evt"),
                    item_id=item.id,
                    event_type="seen_again",
                    occurred_at=now,
                    details={"detection_id": detection.id, "confidence": detection.confidence},
                )
            )
        else:
            first_seen = now
            item = InventoryItem(
                id=new_id("item"),
                name=detection.label,
                category="unknown",
                location=detection.zone,
                first_seen_at=first_seen,
                last_seen_at=now,
                expected_use_by_date=expected_use_by(detection.label, first_seen),
                confidence=detection.confidence,
                source=detection.source,
                status=freshness_status(detection.label, first_seen),
                confirmed=not detection.needs_confirmation,
            )
            items.append(item)
            by_key[key] = item
            events.append(
                InventoryEvent(
                    id=new_id("evt"),
                    item_id=item.id,
                    event_type="first_seen",
                    occurred_at=now,
                    details={"detection_id": detection.id, "confidence": detection.confidence},
                )
            )

    return items, events


def build_alerts(items: list[InventoryItem]) -> list[dict[str, object]]:
    alerts: list[dict[str, object]] = []
    now = datetime.utcnow().isoformat()
    for item in items:
        item.status = freshness_status(item.name, item.first_seen_at)
        if not item.confirmed:
            alerts.append(
                {
                    "id": new_id("alert"),
                    "level": "needs_confirmation",
                    "item_id": item.id,
                    "title": "Confirm item",
                    "message": f"Please confirm {item.name} when you have a moment.",
                    "created_at": now,
                    "acknowledged_at": None,
                }
            )
        if item.status in {"use_soon", "likely_spoiled", "unknown"}:
            title = "Use soon" if item.status == "use_soon" else "Check freshness"
            alerts.append(
                {
                    "id": new_id("alert"),
                    "level": item.status,
                    "item_id": item.id,
                    "title": title,
                    "message": f"{item.name.title()} status is {item.status.replace('_', ' ')}. This is an estimate.",
                    "created_at": now,
                    "acknowledged_at": None,
                }
            )
    return alerts
