from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from pathlib import Path

from backend.app.schemas import Detection, InventoryEvent, InventoryItem, Snapshot
from backend.app.services.inventory import merge_detections


class MemoryStore:
    def __init__(self) -> None:
        self.database_path: Path | None = None
        self.snapshots: list[Snapshot] = []
        self.detections: list[Detection] = []
        self.inventory: list[InventoryItem] = []
        self.events: list[InventoryEvent] = []
        self.pantry_last_uploaded_at: str | None = None

    def configure(self, database_path: Path) -> None:
        self.database_path = database_path
        database_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(database_path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS app_state (
                    name TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                )
                """
            )
        self._load()

    def _load(self) -> None:
        if not self.database_path or not self.database_path.exists():
            return
        with sqlite3.connect(self.database_path) as connection:
            rows = dict(connection.execute("SELECT name, payload FROM app_state").fetchall())
        self.snapshots = [Snapshot(**row) for row in json.loads(rows.get("snapshots", "[]"))]
        self.detections = [Detection(**row) for row in json.loads(rows.get("detections", "[]"))]
        self.inventory = [InventoryItem(**row) for row in json.loads(rows.get("inventory", "[]"))]
        self.events = [InventoryEvent(**row) for row in json.loads(rows.get("events", "[]"))]
        self.pantry_last_uploaded_at = json.loads(rows.get("pantry_last_uploaded_at", "null"))

    def _save(self) -> None:
        if not self.database_path:
            return
        payloads = {
            "snapshots": [asdict(snapshot) for snapshot in self.snapshots],
            "detections": [asdict(detection) for detection in self.detections],
            "inventory": [asdict(item) for item in self.inventory],
            "events": [asdict(event) for event in self.events],
            "pantry_last_uploaded_at": self.pantry_last_uploaded_at,
        }
        with sqlite3.connect(self.database_path) as connection:
            for name, payload in payloads.items():
                connection.execute(
                    "INSERT OR REPLACE INTO app_state (name, payload) VALUES (?, ?)",
                    (name, json.dumps(payload)),
                )

    def add_snapshots(self, snapshots: list[Snapshot]) -> list[Snapshot]:
        self.snapshots.extend(snapshots)
        self._save()
        return snapshots

    def add_detections(self, detections: list[Detection]) -> list[Detection]:
        self.detections.extend(detections)
        self.inventory, events = merge_detections(self.inventory, detections)
        self.events.extend(events)
        self._save()
        return detections

    def upsert_item(self, item: InventoryItem) -> InventoryItem:
        for index, existing in enumerate(self.inventory):
            if existing.id == item.id:
                self.inventory[index] = item
                self._save()
                return item
        self.inventory.append(item)
        self._save()
        return item

    def delete_item(self, item_id: str) -> bool:
        before = len(self.inventory)
        self.inventory = [item for item in self.inventory if item.id != item_id]
        changed = len(self.inventory) != before
        if changed:
            self._save()
        return changed

    def set_pantry_uploaded_now(self, timestamp: str) -> None:
        self.pantry_last_uploaded_at = timestamp
        self._save()

    def item_events(self, item_id: str) -> list[InventoryEvent]:
        return [event for event in self.events if event.item_id == item_id]

    def export_payload(self) -> dict[str, object]:
        return {
            "snapshots": [asdict(snapshot) for snapshot in self.snapshots],
            "detections": [asdict(detection) for detection in self.detections],
            "inventory": [asdict(item) for item in self.inventory],
            "events": [asdict(event) for event in self.events],
            "pantry_last_uploaded_at": self.pantry_last_uploaded_at,
        }


store = MemoryStore()
