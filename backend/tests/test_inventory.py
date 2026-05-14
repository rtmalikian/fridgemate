from __future__ import annotations

from backend.app.schemas import Detection
from backend.app.services.inventory import build_alerts, merge_detections


def detection(label: str, confidence: float = 0.9) -> Detection:
    return Detection(
        id=f"det_{label}",
        snapshot_id="snap_1",
        label=label,
        confidence=confidence,
        bbox=[0.1, 0.1, 0.3, 0.3],
        zone="fridge_top",
        needs_confirmation=confidence < 0.75,
    )


def test_merge_detections_creates_items_and_events() -> None:
    items, events = merge_detections([], [detection("apples")])
    assert len(items) == 1
    assert items[0].name == "apples"
    assert events[0].event_type == "first_seen"


def test_low_confidence_detection_needs_confirmation_alert() -> None:
    items, _ = merge_detections([], [detection("spinach", 0.6)])
    alerts = build_alerts(items)
    assert any(alert["level"] == "needs_confirmation" for alert in alerts)

