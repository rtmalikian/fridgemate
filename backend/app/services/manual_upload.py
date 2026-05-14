from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from fastapi import UploadFile

from backend.app.locations import validate_manual_location
from backend.app.schemas import Detection, Snapshot, new_id
from backend.app.services.vision import process_snapshot
from backend.app.settings import Settings
from backend.app.store import MemoryStore


async def save_and_process_manual_photos(
    settings: Settings,
    store: MemoryStore,
    location: str,
    files: list[UploadFile],
) -> dict[str, object]:
    zone = validate_manual_location(location)
    upload_dir = settings.snapshot_dir / "manual" / zone
    upload_dir.mkdir(parents=True, exist_ok=True)

    snapshots: list[Snapshot] = []
    detections: list[Detection] = []
    stamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")

    for index, upload in enumerate(files, start=1):
        original_name = Path(upload.filename or f"manual_{index}.jpg").name
        target = upload_dir / f"{stamp}_{index:02d}_{original_name}"
        with target.open("wb") as handle:
            handle.write(await upload.read())
        snapshot = Snapshot(
            id=new_id("snap"),
            zone=zone,
            path=str(target),
            captured_at=datetime.utcnow().isoformat(),
            status="ok",
        )
        snapshots.append(snapshot)
        detections.extend(process_snapshot(settings, snapshot, backend="heuristic"))

    store.add_snapshots(snapshots)
    if detections:
        store.add_detections(detections)
    if zone == "pantry":
        store.set_pantry_uploaded_now(datetime.utcnow().isoformat())

    return {
        "location": zone,
        "uploaded": len(snapshots),
        "processed": len(snapshots),
        "detections_created": len(detections),
        "snapshots": [asdict(snapshot) for snapshot in snapshots],
        "detections": [asdict(detection) for detection in detections],
    }
