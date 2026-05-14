from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from backend.app.schemas import Snapshot, new_id
from backend.app.settings import Settings


FIXTURE_ZONE_FILES = {
    "fridge_top": "fridge/fridge_top.svg",
    "fridge_middle": "fridge/fridge_middle.svg",
    "fridge_bottom": "fridge/fridge_bottom.svg",
    "freezer": "fridge/freezer.svg",
}


def capture_fixture_snapshots(settings: Settings) -> list[Snapshot]:
    settings.snapshot_dir.mkdir(parents=True, exist_ok=True)
    captured: list[Snapshot] = []
    stamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    for zone in settings.camera_zones:
        relative = FIXTURE_ZONE_FILES.get(zone)
        if not relative:
            continue
        source = settings.fixture_dir / relative
        target = settings.snapshot_dir / f"{stamp}_{zone}{source.suffix}"
        shutil.copyfile(source, target)
        captured.append(
            Snapshot(
                id=new_id("snap"),
                zone=zone,
                path=str(target),
                captured_at=datetime.utcnow().isoformat(),
                status="ok",
                brightness=0.72,
                blur_score=0.88,
            )
        )
    return captured


def capture_usb_snapshots(settings: Settings) -> list[Snapshot]:
    settings.snapshot_dir.mkdir(parents=True, exist_ok=True)
    captured: list[Snapshot] = []
    try:
        import cv2  # type: ignore
    except Exception as exc:
        now = datetime.utcnow().isoformat()
        return [
            Snapshot(
                id=new_id("snap"),
                zone=zone,
                path="",
                captured_at=now,
                status="error",
                message=f"OpenCV is unavailable: {exc}",
            )
            for zone in settings.camera_zones
        ]

    stamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    for index, zone in zip(settings.camera_indexes, settings.camera_zones):
        target = settings.snapshot_dir / f"{stamp}_{zone}.jpg"
        capture = cv2.VideoCapture(index)
        ok, frame = capture.read()
        capture.release()
        if ok and frame is not None:
            cv2.imwrite(str(target), frame)
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            brightness = float(gray.mean() / 255.0)
            blur_score = float(min(1.0, cv2.Laplacian(gray, cv2.CV_64F).var() / 800.0))
            status = "ok" if brightness >= 0.18 and blur_score >= 0.12 else "attention"
            message = None if status == "ok" else "Image may be too dark or blurry for reliable detection."
            captured.append(
                Snapshot(
                    id=new_id("snap"),
                    zone=zone,
                    path=str(target),
                    captured_at=datetime.utcnow().isoformat(),
                    status=status,
                    brightness=round(brightness, 3),
                    blur_score=round(blur_score, 3),
                    message=message,
                )
            )
        else:
            captured.append(
                Snapshot(
                    id=new_id("snap"),
                    zone=zone,
                    path=str(target),
                    captured_at=datetime.utcnow().isoformat(),
                    status="error",
                    message=f"Unable to read USB camera index {index}.",
                )
            )
    return captured


def camera_status(settings: Settings, snapshots: list[Snapshot]) -> list[dict[str, object]]:
    latest_by_zone = {snapshot.zone: snapshot for snapshot in snapshots}
    statuses: list[dict[str, object]] = []
    for index, zone in zip(settings.camera_indexes, settings.camera_zones):
        latest = latest_by_zone.get(zone)
        attention = latest is None or latest.status != "ok"
        statuses.append(
            {
                "zone": zone,
                "index": index,
                "status": "needs_attention" if attention else "ok",
                "last_capture_at": latest.captured_at if latest else None,
                "last_snapshot_path": latest.path if latest else None,
                "brightness": latest.brightness if latest else None,
                "blur_score": latest.blur_score if latest else None,
                "message": "No capture yet." if attention else "Camera capture looks usable.",
            }
        )
    return statuses
