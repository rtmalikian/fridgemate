from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.app.locations import MANUAL_UPLOAD_LOCATIONS
from backend.app.schemas import InventoryEvent, InventoryItem, Snapshot, new_id
from backend.app.services.barcode import lookup_openfoodfacts
from backend.app.services.camera import camera_status, capture_fixture_snapshots, capture_usb_snapshots
from backend.app.services.exporter import write_backup
from backend.app.services.inventory import build_alerts
from backend.app.services.manual_upload import save_and_process_manual_photos
from backend.app.services.recipes import suggest_recipes
from backend.app.services.vision import identify_with_optional_ai, process_snapshot
from backend.app.settings import settings
from backend.app.store import store

LOCAL_ORIGINS: list[str] = [
    "http://localhost",
    "http://localhost:5173",
    "http://localhost:8000",
    "http://127.0.0.1",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:8000",
    "http://fridgemate.local",
    "http://fridgemate.local:5173",
    "http://fridgemate.local:8000",
]

app = FastAPI(title="Fridgemate", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=LOCAL_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

settings.data_dir.mkdir(parents=True, exist_ok=True)
settings.snapshot_dir.mkdir(parents=True, exist_ok=True)
store.configure(settings.database_path)
app.mount("/snapshots", StaticFiles(directory=str(settings.snapshot_dir)), name="snapshots")


class ItemPayload(BaseModel):
    name: str
    category: str = "unknown"
    location: str = "unknown"
    quantity: float = 1
    unit: str = "item"
    confirmed: bool = True
    barcode: str | None = None


class ItemPatch(BaseModel):
    name: str | None = None
    category: str | None = None
    location: str | None = None
    quantity: float | None = None
    unit: str | None = None
    confirmed: bool | None = None
    status: str | None = None


class BarcodePayload(BaseModel):
    barcode: str


class IdentifyPayload(BaseModel):
    label_hint: str | None = None


def _snapshot_url(snapshot_path: str | None) -> str | None:
    if not snapshot_path:
        return None
    path = Path(snapshot_path)
    snapshot_root = settings.snapshot_dir
    try:
        relative = path.resolve().relative_to(snapshot_root.resolve())
    except ValueError:
        try:
            relative = path.relative_to(snapshot_root)
        except ValueError:
            return None
    return f"/snapshots/{relative.as_posix()}"


def _latest_detection_context(item_id: str) -> dict[str, Any]:
    events = [event for event in store.events if event.item_id == item_id]
    for event in reversed(events):
        detection_id = event.details.get("detection_id")
        if not detection_id:
            continue
        detection = next((entry for entry in store.detections if entry.id == detection_id), None)
        if not detection:
            continue
        snapshot = next((entry for entry in store.snapshots if entry.id == detection.snapshot_id), None)
        return {
            "detection_id": detection.id,
            "detection_label": detection.label,
            "detection_bbox": detection.bbox,
            "review_image_url": _snapshot_url(detection.crop_path or (snapshot.path if snapshot else None)),
            "review_snapshot_id": snapshot.id if snapshot else None,
            "review_snapshot_path": snapshot.path if snapshot else None,
        }
    return {
        "detection_id": None,
        "detection_label": None,
        "detection_bbox": None,
        "review_image_url": None,
        "review_snapshot_id": None,
        "review_snapshot_path": None,
    }


def _inventory_row(item: InventoryItem) -> dict[str, Any]:
    return {**asdict(item), **_latest_detection_context(item.id)}


def _record_training_correction(item: InventoryItem, previous_name: str) -> None:
    context = _latest_detection_context(item.id)
    detection_id = context.get("detection_id")
    if not detection_id:
        return
    detection = next((entry for entry in store.detections if entry.id == detection_id), None)
    if detection:
        detection.label = item.name
        detection.needs_confirmation = False
        detection.confidence = max(detection.confidence, item.confidence)
    store.events.append(
        InventoryEvent(
            id=new_id("evt"),
            item_id=item.id,
            event_type="user_training_correction",
            occurred_at=datetime.utcnow().isoformat(),
            details={
                "detection_id": detection_id,
                "previous_name": previous_name,
                "corrected_name": item.name,
                "category": item.category,
                "location": item.location,
                "snapshot_id": context.get("review_snapshot_id"),
                "snapshot_path": context.get("review_snapshot_path"),
                "bbox": context.get("detection_bbox"),
            },
        )
    )
    store._save()


@app.get("/health")
def health() -> dict[str, object]:
    return {"ok": True, "service": "fridgemate", "profile": settings.profile}


@app.get("/config/profile")
def config_profile() -> dict[str, object]:
    return {
        "profile": settings.profile,
        "camera_zones": settings.camera_zones,
        "camera_indexes": settings.camera_indexes,
        "cloud_ai_enabled": settings.cloud_ai_enabled,
        "ai_provider": settings.ai_provider,
        "manual_upload_locations": [
            {"value": value, "label": label}
            for value, label in MANUAL_UPLOAD_LOCATIONS.items()
        ],
    }


@app.get("/cameras/status")
def cameras_status() -> list[dict[str, object]]:
    return camera_status(settings, store.snapshots)


@app.post("/captures/run")
def run_capture() -> list[dict[str, Any]]:
    snapshots = capture_fixture_snapshots(settings) if settings.profile == "local_dev" else capture_usb_snapshots(settings)
    store.add_snapshots(snapshots)
    return [asdict(snapshot) for snapshot in snapshots]


@app.get("/captures")
def captures() -> list[dict[str, Any]]:
    return [asdict(snapshot) for snapshot in store.snapshots]


@app.get("/captures/latest")
def latest_captures() -> list[dict[str, Any]]:
    latest: dict[str, Snapshot] = {}
    for snapshot in store.snapshots:
        latest[snapshot.zone] = snapshot
    return [asdict(snapshot) for snapshot in latest.values()]


@app.post("/detections/process/{snapshot_id}")
def process_detection(snapshot_id: str, backend: str = "fixture") -> list[dict[str, Any]]:
    snapshot = next((item for item in store.snapshots if item.id == snapshot_id), None)
    if not snapshot:
        raise HTTPException(status_code=404, detail="Snapshot not found.")
    detections = process_snapshot(settings, snapshot, backend=backend)
    store.add_detections(detections)
    return [asdict(detection) for detection in detections]


@app.get("/inventory")
def inventory() -> list[dict[str, Any]]:
    return [_inventory_row(item) for item in store.inventory]


@app.post("/inventory")
def create_inventory_item(payload: ItemPayload) -> dict[str, Any]:
    now = datetime.utcnow().isoformat()
    item = InventoryItem(
        id=new_id("item"),
        name=payload.name,
        category=payload.category,
        location=payload.location,
        quantity=payload.quantity,
        unit=payload.unit,
        first_seen_at=now,
        last_seen_at=now,
        confidence=1.0,
        source="manual",
        status="unknown",
        confirmed=payload.confirmed,
        barcode=payload.barcode,
    )
    store.upsert_item(item)
    return asdict(item)


@app.patch("/inventory/{item_id}")
def patch_inventory_item(item_id: str, payload: ItemPatch) -> dict[str, Any]:
    item = next((entry for entry in store.inventory if entry.id == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Inventory item not found.")
    previous_name = item.name
    previously_confirmed = item.confirmed
    updates = payload.model_dump(exclude_unset=True)
    for key, value in updates.items():
        setattr(item, key, value)
    store.upsert_item(item)
    if item.confirmed and (previous_name != item.name or (not previously_confirmed and "confirmed" in updates)):
        _record_training_correction(item, previous_name)
    return _inventory_row(item)


@app.delete("/inventory/{item_id}")
def delete_inventory_item(item_id: str) -> dict[str, object]:
    return {"deleted": store.delete_item(item_id)}


@app.get("/inventory/{item_id}/events")
def inventory_events(item_id: str) -> list[dict[str, Any]]:
    return [asdict(event) for event in store.item_events(item_id)]


@app.get("/alerts")
def alerts() -> list[dict[str, object]]:
    camera_alerts = []
    for status in camera_status(settings, store.snapshots):
        if status["status"] != "ok":
            camera_alerts.append(
                {
                    "id": new_id("alert"),
                    "level": "camera_attention",
                    "item_id": None,
                    "title": "Camera needs attention",
                    "message": f"{status['zone']} has not captured a usable image yet.",
                    "created_at": datetime.utcnow().isoformat(),
                    "acknowledged_at": None,
                }
            )
    pantry_due = []
    if not store.pantry_last_uploaded_at:
        pantry_due.append(
            {
                "id": new_id("alert"),
                "level": "pantry_photo_due",
                "item_id": None,
                "title": "Pantry photo due",
                "message": "Take pantry photos this week when it is convenient.",
                "created_at": datetime.utcnow().isoformat(),
                "acknowledged_at": None,
            }
        )
    return camera_alerts + pantry_due + build_alerts(store.inventory)


@app.patch("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: str) -> dict[str, object]:
    return {"id": alert_id, "acknowledged_at": datetime.utcnow().isoformat()}


@app.get("/recipes/suggestions")
def recipe_suggestions() -> list[dict[str, Any]]:
    return [
        {
            "recipe": asdict(suggestion.recipe),
            "score": suggestion.score,
            "available": suggestion.available,
            "missing": suggestion.missing,
            "uses_soon": suggestion.uses_soon,
        }
        for suggestion in suggest_recipes(store.inventory)
    ]


@app.post("/pantry/photos")
async def upload_pantry_photos(files: list[UploadFile] = File(...)) -> dict[str, object]:
    return await save_and_process_manual_photos(settings, store, "pantry", files)


@app.post("/manual/photos")
async def upload_manual_photos(
    location: str = Form(...),
    files: list[UploadFile] = File(...),
) -> dict[str, object]:
    try:
        return await save_and_process_manual_photos(settings, store, location, files)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/pantry/reminder")
def pantry_reminder() -> dict[str, object]:
    due = True
    if store.pantry_last_uploaded_at:
        due = datetime.fromisoformat(store.pantry_last_uploaded_at) + timedelta(days=7) <= datetime.utcnow()
    return {"due": due, "last_uploaded_at": store.pantry_last_uploaded_at}


@app.patch("/pantry/reminder")
def patch_pantry_reminder() -> dict[str, object]:
    store.set_pantry_uploaded_now(datetime.utcnow().isoformat())
    return {"due": False, "last_uploaded_at": store.pantry_last_uploaded_at}


@app.post("/barcode/lookup")
def barcode_lookup(payload: BarcodePayload) -> dict[str, object]:
    return lookup_openfoodfacts(payload.barcode, settings.openfoodfacts_user_agent)


@app.post("/ai/identify")
def ai_identify(payload: IdentifyPayload) -> dict[str, object]:
    return identify_with_optional_ai(settings, payload.label_hint)


@app.get("/caregiver/summary")
def caregiver_summary() -> dict[str, object]:
    active_alerts = alerts()
    return {
        "inventory_count": len(store.inventory),
        "use_soon_count": len([item for item in store.inventory if item.status == "use_soon"]),
        "needs_confirmation_count": len([item for item in store.inventory if not item.confirmed]),
        "active_alerts": active_alerts[:8],
    }


@app.post("/exports/backup")
def export_backup() -> dict[str, object]:
    target = write_backup(settings.data_dir, store.export_payload())
    return {"path": str(target)}


@app.get("/mobile/pairing-qr")
def mobile_pairing_qr() -> dict[str, object]:
    return {
        "server_url": "http://fridgemate.local:8000",
        "qr_payload": "fridgemate://pair?server=http://fridgemate.local:8000",
        "note": "Render this payload as a QR code in the web dashboard.",
    }
