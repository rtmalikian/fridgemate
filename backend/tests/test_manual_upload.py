from __future__ import annotations

import io

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.store import store


def simple_jpeg() -> bytes:
    image = np.full((96, 128, 3), 242, dtype=np.uint8)
    encoded, payload = cv2.imencode(".jpg", image)
    assert encoded
    return payload.tobytes()


@pytest.fixture(autouse=True)
def clear_store():
    original_snapshots = list(store.snapshots)
    original_detections = list(store.detections)
    original_inventory = list(store.inventory)
    original_events = list(store.events)
    original_pantry_last_uploaded_at = store.pantry_last_uploaded_at
    store.snapshots = []
    store.detections = []
    store.inventory = []
    store.events = []
    store.pantry_last_uploaded_at = None
    store._save()
    yield
    store.snapshots = original_snapshots
    store.detections = original_detections
    store.inventory = original_inventory
    store.events = original_events
    store.pantry_last_uploaded_at = original_pantry_last_uploaded_at
    store._save()


def upload(client: TestClient, location: str = "fridge_door"):
    return client.post(
        "/manual/photos",
        data={"location": location},
        files=[("files", ("fridge.jpg", io.BytesIO(simple_jpeg()), "image/jpeg"))],
    )


def test_manual_photo_upload_saves_selected_location() -> None:
    client = TestClient(app)
    response = upload(client, "fridge_door")
    assert response.status_code == 200
    payload = response.json()
    assert payload["uploaded"] == 1
    assert payload["location"] == "fridge_door"
    assert payload["snapshots"][0]["zone"] == "fridge_door"
    assert "/manual/fridge_door/" in payload["snapshots"][0]["path"]
    assert payload["detections_created"] >= 6
    assert payload["detections"][0]["zone"] == "fridge_door"
    assert payload["detections"][0]["needs_confirmation"] is True
    assert payload["detections"][0]["crop_path"]
    inventory = client.get("/inventory").json()
    assert inventory[0]["review_image_url"].startswith("/snapshots/manual/fridge_door/")
    assert "/crops/" in inventory[0]["review_image_url"]
    assert inventory[0]["detection_id"] == payload["detections"][0]["id"]


def test_manual_photo_upload_rejects_invalid_location() -> None:
    client = TestClient(app)
    response = upload(client, "garage")
    assert response.status_code == 422
    assert "Unsupported location" in response.text


def test_pantry_photos_route_through_manual_pipeline() -> None:
    client = TestClient(app)
    response = client.post(
        "/pantry/photos",
        files=[("files", ("pantry.jpg", io.BytesIO(simple_jpeg()), "image/jpeg"))],
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["location"] == "pantry"
    assert payload["snapshots"][0]["zone"] == "pantry"
    assert payload["detections_created"] >= 6
    assert payload["detections"][0]["zone"] == "pantry"
    assert client.get("/pantry/reminder").json()["due"] is False


def test_config_exposes_manual_upload_locations() -> None:
    client = TestClient(app)
    locations = client.get("/config/profile").json()["manual_upload_locations"]
    values = {location["value"] for location in locations}
    assert {"fridge_top_drawer", "fridge_bottom_drawer", "fridge_door", "freezer_drawer"} <= values


def test_confirming_manual_detection_updates_training_label() -> None:
    client = TestClient(app)
    upload_response = upload(client, "fridge_top_drawer")
    detection_id = upload_response.json()["detections"][0]["id"]
    item = client.get("/inventory").json()[0]

    response = client.patch(f"/inventory/{item['id']}", json={"name": "apples", "confirmed": True})

    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "apples"
    assert payload["confirmed"] is True
    detection = next(entry for entry in store.detections if entry.id == detection_id)
    assert detection.label == "apples"
    events = client.get(f"/inventory/{item['id']}/events").json()
    assert events[-1]["event_type"] == "user_training_correction"
    assert events[-1]["details"]["corrected_name"] == "apples"


def test_manual_detection_can_be_marked_not_food() -> None:
    client = TestClient(app)
    upload_response = upload(client, "freezer_drawer")
    detection_id = upload_response.json()["detections"][0]["id"]
    item = client.get("/inventory").json()[0]

    response = client.patch(
        f"/inventory/{item['id']}",
        json={"name": "not_food", "category": "not_food", "status": "not_food", "confirmed": True},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["category"] == "not_food"
    assert payload["status"] == "not_food"
    assert payload["confirmed"] is True
    detection = next(entry for entry in store.detections if entry.id == detection_id)
    assert detection.label == "not_food"
