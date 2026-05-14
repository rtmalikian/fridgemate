from __future__ import annotations

import json
from pathlib import Path

from backend.app.schemas import Detection, Snapshot, new_id
from backend.app.settings import Settings


def _load_fixture_detection_map(settings: Settings, snapshot: Snapshot) -> list[dict[str, object]]:
    fixture_group = "pantry" if snapshot.zone == "pantry" else "fridge"
    detection_file = settings.fixture_dir / fixture_group / "detections.json"
    if not detection_file.exists():
        return []
    with detection_file.open("r", encoding="utf-8") as handle:
        detection_map = json.load(handle)
    return detection_map.get(Path(snapshot.path).name, []) or detection_map.get(Path(snapshot.path).name.split("_", 1)[-1], [])


def process_fixture_snapshot(settings: Settings, snapshot: Snapshot) -> list[Detection]:
    detections: list[Detection] = []
    for row in _load_fixture_detection_map(settings, snapshot):
        confidence = float(row["confidence"])
        detections.append(
            Detection(
                id=new_id("det"),
                snapshot_id=snapshot.id,
                label=str(row["label"]),
                confidence=confidence,
                bbox=[float(value) for value in row["bbox"]],
                zone=snapshot.zone,
                source="fixture",
                needs_confirmation=confidence < 0.75,
            )
        )
    return detections


def process_heuristic_snapshot(snapshot: Snapshot) -> list[Detection]:
    try:
        import cv2  # type: ignore
    except Exception:
        return []
    if not snapshot.path or not Path(snapshot.path).exists():
        return []
    image = cv2.imread(snapshot.path)
    if image is None:
        return []
    height, width = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (7, 7), 0)
    edges = cv2.Canny(blurred, 40, 120)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    detections: list[Detection] = []
    for contour in contours[:12]:
        x, y, w, h = cv2.boundingRect(contour)
        area = w * h
        if area < (width * height * 0.01):
            continue
        detections.append(
            Detection(
                id=new_id("det"),
                snapshot_id=snapshot.id,
                label="unknown",
                confidence=0.25,
                bbox=[round(x / width, 4), round(y / height, 4), round((x + w) / width, 4), round((y + h) / height, 4)],
                zone=snapshot.zone,
                source="heuristic",
                needs_confirmation=True,
            )
        )
    if not detections:
        detections.append(
            Detection(
                id=new_id("det"),
                snapshot_id=snapshot.id,
                label="unknown",
                confidence=0.15,
                bbox=[0.05, 0.05, 0.95, 0.95],
                zone=snapshot.zone,
                source="heuristic_fallback",
                needs_confirmation=True,
            )
        )
    return detections


def process_snapshot(settings: Settings, snapshot: Snapshot, backend: str = "fixture") -> list[Detection]:
    if backend == "heuristic":
        return process_heuristic_snapshot(snapshot)
    return process_fixture_snapshot(settings, snapshot)


def identify_with_optional_ai(settings: Settings, label_hint: str | None = None) -> dict[str, object]:
    if not settings.cloud_ai_enabled or settings.ai_provider == "disabled":
        return {
            "provider": "disabled",
            "used_cloud": False,
            "label": label_hint or "unknown",
            "confidence": 0.0,
            "message": "Cloud AI is disabled. Confirm this item manually or enable a provider explicitly.",
        }
    return {
        "provider": settings.ai_provider,
        "used_cloud": True,
        "label": label_hint or "unknown",
        "confidence": 0.0,
        "message": "Provider interface is configured but no concrete vendor call is implemented in v1.",
    }
