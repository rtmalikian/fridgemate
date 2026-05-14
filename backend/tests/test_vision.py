from __future__ import annotations

from backend.app.schemas import Snapshot
from backend.app.services.vision import identify_with_optional_ai, process_fixture_snapshot, process_snapshot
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
