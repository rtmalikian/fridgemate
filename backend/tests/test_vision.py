from __future__ import annotations

import cv2
import numpy as np

from backend.app.schemas import Snapshot
from backend.app.services.vision import identify_with_optional_ai, process_fixture_snapshot, process_heuristic_snapshot, process_snapshot
from backend.app.settings import Settings


def test_fixture_detection_from_snapshot(settings_tmp: Settings) -> None:
    snapshot = Snapshot(id="snap_1", zone="fridge_top", path=str(settings_tmp.fixture_dir / "fridge" / "fridge_top.svg"), captured_at="2026-05-14T00:00:00")
    detections = process_fixture_snapshot(settings_tmp, snapshot)
    assert {detection.label for detection in detections} == {"apples", "spinach"}


def test_ai_identify_disabled_by_default(settings_tmp: Settings) -> None:
    result = identify_with_optional_ai(settings_tmp, "apples")
    assert result["used_cloud"] is False
    assert result["label"] == "apples"


def test_process_snapshot_can_select_fixture_backend(settings_tmp: Settings) -> None:
    snapshot = Snapshot(id="snap_1", zone="fridge_top", path=str(settings_tmp.fixture_dir / "fridge" / "fridge_top.svg"), captured_at="2026-05-14T00:00:00")
    detections = process_snapshot(settings_tmp, snapshot, backend="fixture")
    assert len(detections) == 2


def test_heuristic_snapshot_creates_multiple_review_regions(tmp_path) -> None:
    image = np.full((180, 240, 3), 245, dtype=np.uint8)
    colors = [(40, 80, 210), (60, 170, 80), (210, 80, 60), (70, 180, 200)]
    boxes = [(18, 24, 76, 88), (96, 28, 158, 96), (32, 112, 104, 164), (142, 104, 214, 162)]
    for color, (left, top, right, bottom) in zip(colors, boxes):
        cv2.rectangle(image, (left, top), (right, bottom), color, -1)
    target = tmp_path / "multi.jpg"
    assert cv2.imwrite(str(target), image)

    snapshot = Snapshot(id="snap_multi", zone="fridge_middle", path=str(target), captured_at="2026-05-14T00:00:00")
    detections = process_heuristic_snapshot(snapshot)

    assert len(detections) >= 4
    assert {detection.zone for detection in detections} == {"fridge_middle"}
    assert all(detection.needs_confirmation for detection in detections)
    assert all(detection.crop_path for detection in detections)
    first_crop = cv2.imread(detections[0].crop_path)
    assert first_crop is not None
    assert int(first_crop[:, :, 1].max()) > 180
    assert int(first_crop[:4, :, 1].max()) < 250
