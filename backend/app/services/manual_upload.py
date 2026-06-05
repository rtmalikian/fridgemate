from __future__ import annotations

import re
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from fastapi import UploadFile

from backend.app.locations import validate_manual_location
from backend.app.schemas import Detection, Snapshot, new_id
from backend.app.services.vision import process_snapshot
from backend.app.settings import Settings
from backend.app.store import MemoryStore

ALLOWED_IMAGE_EXTENSIONS: set[str] = {
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff", ".tif",
}
MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024  # 10 MB per file
_FILENAME_SAFE_RE = re.compile(r"[^a-zA-Z0-9._-]")


def _sanitize_filename(name: str, fallback: str) -> str:
    """Strip directory components and unsafe characters from a user-supplied filename."""
    name = Path(name).name  # remove any directory components
    name = _FILENAME_SAFE_RE.sub("_", name)
    # collapse repeated underscores / dots
    name = re.sub(r"[._]{2,}", "_", name)
    name = name.strip("_.")
    if not name:
        return fallback
    return name


def validate_upload_file(upload: UploadFile, content: bytes) -> None:
    """Reject files that are too large or not an allowed image type."""
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError(
            f"File exceeds the {MAX_UPLOAD_BYTES // (1024 * 1024)} MB upload limit."
        )
    ext = Path(upload.filename or "").suffix.lower()
    if ext and ext not in ALLOWED_IMAGE_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_IMAGE_EXTENSIONS))
        raise ValueError(
            f"File extension '{ext}' is not allowed. Accepted types: {allowed}"
        )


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
        content = await upload.read()
        validate_upload_file(upload, content)
        safe_name = _sanitize_filename(
            upload.filename or f"manual_{index}.jpg",
            f"manual_{index}.jpg",
        )
        ext = Path(safe_name).suffix.lower()
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            safe_name = Path(safe_name).stem + ".jpg"
        target = upload_dir / f"{stamp}_{index:02d}_{safe_name}"
        with target.open("wb") as handle:
            handle.write(content)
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
