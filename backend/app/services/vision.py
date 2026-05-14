from __future__ import annotations

import json
from pathlib import Path

from backend.app.schemas import Detection, Snapshot, new_id
from backend.app.settings import Settings


MIN_MANUAL_REVIEW_REGIONS = 6
MAX_HEURISTIC_REGIONS = 12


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


def _normalized_bbox(x: int, y: int, w: int, h: int, width: int, height: int) -> list[float]:
    return [
        round(max(0, x) / width, 4),
        round(max(0, y) / height, 4),
        round(min(width, x + w) / width, 4),
        round(min(height, y + h) / height, 4),
    ]


def _bbox_area(bbox: list[float]) -> float:
    return max(0.0, bbox[2] - bbox[0]) * max(0.0, bbox[3] - bbox[1])


def _bbox_iou(first: list[float], second: list[float]) -> float:
    left = max(first[0], second[0])
    top = max(first[1], second[1])
    right = min(first[2], second[2])
    bottom = min(first[3], second[3])
    intersection = max(0.0, right - left) * max(0.0, bottom - top)
    union = _bbox_area(first) + _bbox_area(second) - intersection
    return intersection / union if union else 0.0


def _dedupe_boxes(boxes: list[list[float]], limit: int) -> list[list[float]]:
    kept: list[list[float]] = []
    for box in sorted(boxes, key=_bbox_area, reverse=True):
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        if any(_bbox_iou(box, existing) > 0.35 for existing in kept):
            continue
        kept.append(box)
        if len(kept) >= limit:
            break
    return kept


def _grid_boxes(width: int, height: int) -> list[list[float]]:
    columns = 3 if width >= height else 2
    rows = 2 if width >= height else 3
    boxes: list[list[float]] = []
    pad_x = width * 0.025
    pad_y = height * 0.025
    cell_w = width / columns
    cell_h = height / rows
    for row in range(rows):
        for column in range(columns):
            x = int(column * cell_w + pad_x)
            y = int(row * cell_h + pad_y)
            w = int(cell_w - 2 * pad_x)
            h = int(cell_h - 2 * pad_y)
            boxes.append(_normalized_bbox(x, y, w, h, width, height))
    return boxes


def _write_crop(cv2: object, image: object, snapshot: Snapshot, detection_id: str, bbox: list[float]) -> str | None:
    if not snapshot.path:
        return None
    source = Path(snapshot.path)
    if not source.exists():
        return None
    height, width = image.shape[:2]
    left = max(0, int(bbox[0] * width))
    top = max(0, int(bbox[1] * height))
    right = min(width, int(bbox[2] * width))
    bottom = min(height, int(bbox[3] * height))
    if right <= left or bottom <= top:
        return None
    crop = image[top:bottom, left:right]
    crop_dir = source.parent / "crops"
    crop_dir.mkdir(parents=True, exist_ok=True)
    target = crop_dir / f"{source.stem}_{detection_id}.jpg"
    if cv2.imwrite(str(target), crop):
        return str(target)
    return None


def _detection_from_bbox(cv2: object, image: object, snapshot: Snapshot, bbox: list[float], confidence: float, source: str) -> Detection:
    detection_id = new_id("det")
    crop_path = _write_crop(cv2, image, snapshot, detection_id, bbox)
    return Detection(
        id=detection_id,
        snapshot_id=snapshot.id,
        label="unknown",
        confidence=confidence,
        bbox=bbox,
        zone=snapshot.zone,
        source=source,
        crop_path=crop_path,
        needs_confirmation=True,
    )


def process_heuristic_snapshot(snapshot: Snapshot) -> list[Detection]:
    try:
        import cv2  # type: ignore
        import numpy as np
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
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    saturation_mask = cv2.inRange(hsv[:, :, 1], 35, 255)
    edge_mask = cv2.dilate(edges, np.ones((5, 5), np.uint8), iterations=1)
    combined = cv2.morphologyEx(cv2.bitwise_or(edge_mask, saturation_mask), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    contours, _ = cv2.findContours(combined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes: list[list[float]] = []
    image_area = width * height
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        area = w * h
        if area < (image_area * 0.015) or area > (image_area * 0.75):
            continue
        if w < width * 0.08 or h < height * 0.08:
            continue
        boxes.append(_normalized_bbox(x, y, w, h, width, height))

    boxes = _dedupe_boxes(boxes, MAX_HEURISTIC_REGIONS)
    contour_box_keys = {tuple(box) for box in boxes}
    if len(boxes) < MIN_MANUAL_REVIEW_REGIONS:
        boxes = _dedupe_boxes(boxes + _grid_boxes(width, height), MIN_MANUAL_REVIEW_REGIONS)

    detections: list[Detection] = []
    for bbox in boxes[:MAX_HEURISTIC_REGIONS]:
        source = "heuristic" if tuple(bbox) in contour_box_keys else "heuristic_grid"
        confidence = 0.28 if source == "heuristic" else 0.18
        detections.append(_detection_from_bbox(cv2, image, snapshot, bbox, confidence, source))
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
