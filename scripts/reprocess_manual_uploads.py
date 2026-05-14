#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from backend.app.schemas import Detection, InventoryEvent, Snapshot, new_id
from backend.app.services.inventory import merge_detections
from backend.app.services.vision import process_snapshot
from backend.app.settings import settings
from backend.app.store import MemoryStore


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
REPROCESS_SOURCES = {"heuristic", "heuristic_fallback", "heuristic_grid"}


def is_manual_snapshot(snapshot: Snapshot) -> bool:
    path = Path(snapshot.path)
    parts = set(path.parts)
    return path.suffix.lower() in IMAGE_EXTENSIONS and ("manual" in parts or "pantry" in parts)


def upload_files() -> list[Path]:
    paths: list[Path] = []
    paths.extend(path for path in (settings.snapshot_dir / "pantry").glob("*") if path.suffix.lower() in IMAGE_EXTENSIONS)
    manual_dir = settings.snapshot_dir / "manual"
    if manual_dir.exists():
        paths.extend(path for path in manual_dir.glob("*/*") if path.suffix.lower() in IMAGE_EXTENSIONS and path.parent.name != "crops")
    return sorted(paths)


def zone_for_upload(path: Path) -> str:
    if path.parent.parent.name == "manual":
        return path.parent.name
    return "pantry"


def captured_at_for_upload(path: Path) -> str:
    stamp = path.name.split("_", 1)[0]
    try:
        return datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").isoformat()
    except ValueError:
        return datetime.utcnow().isoformat()


def missing_upload_files(store: MemoryStore) -> list[Path]:
    known_paths = {snapshot.path for snapshot in store.snapshots}
    return [path for path in upload_files() if str(path) not in known_paths]


def add_missing_upload_snapshots(store: MemoryStore, paths: list[Path]) -> list[Snapshot]:
    snapshots = [
        Snapshot(
            id=new_id("snap"),
            zone=zone_for_upload(path),
            path=str(path),
            captured_at=captured_at_for_upload(path),
            status="ok",
        )
        for path in paths
    ]
    store.snapshots.extend(snapshots)
    return snapshots


def duplicate_snapshot_paths(snapshots: list[Snapshot]) -> dict[str, list[str]]:
    by_path: dict[str, list[str]] = defaultdict(list)
    for snapshot in snapshots:
        by_path[snapshot.path].append(snapshot.id)
    return {path: ids for path, ids in by_path.items() if len(ids) > 1}


def linked_item_ids(events: list[InventoryEvent], detection_ids: set[str]) -> set[str]:
    item_ids: set[str] = set()
    for event in events:
        if event.details.get("detection_id") in detection_ids:
            item_ids.add(event.item_id)
    return item_ids


def snapshot_report(store: MemoryStore, snapshots: list[Snapshot]) -> dict[str, object]:
    snapshot_ids = {snapshot.id for snapshot in snapshots}
    detections = [detection for detection in store.detections if detection.snapshot_id in snapshot_ids]
    detection_ids = {detection.id for detection in detections}
    items = [item for item in store.inventory if item.id in linked_item_ids(store.events, detection_ids)]
    return {
        "snapshots": len(snapshots),
        "detections": len(detections),
        "unconfirmed_items": len([item for item in items if not item.confirmed]),
        "confirmed_items_preserved": len([item for item in items if item.confirmed]),
        "sources": dict(Counter(detection.source for detection in detections)),
    }


def reprocess(store: MemoryStore, apply: bool) -> dict[str, object]:
    missing_files = missing_upload_files(store)
    if apply and missing_files:
        add_missing_upload_snapshots(store, missing_files)

    manual_snapshots = [snapshot for snapshot in store.snapshots if is_manual_snapshot(snapshot) and Path(snapshot.path).exists()]
    duplicates = duplicate_snapshot_paths(store.snapshots)
    before = snapshot_report(store, manual_snapshots)

    if not apply:
        return {
            "mode": "dry_run",
            "manual_snapshots": len(manual_snapshots),
            "missing_upload_files": [str(path) for path in missing_files],
            "duplicate_snapshot_paths": duplicates,
            "before": before,
        }

    snapshot_ids = {snapshot.id for snapshot in manual_snapshots}
    old_detection_ids = {
        detection.id
        for detection in store.detections
        if detection.snapshot_id in snapshot_ids and detection.source in REPROCESS_SOURCES
    }
    removable_item_ids = linked_item_ids(store.events, old_detection_ids)
    confirmed_item_ids = {item.id for item in store.inventory if item.confirmed}
    removable_item_ids -= confirmed_item_ids

    store.detections = [detection for detection in store.detections if detection.id not in old_detection_ids]
    store.inventory = [item for item in store.inventory if item.id not in removable_item_ids]
    store.events = [
        event
        for event in store.events
        if event.details.get("detection_id") not in old_detection_ids and event.item_id not in removable_item_ids
    ]

    new_detections: list[Detection] = []
    for snapshot in manual_snapshots:
        new_detections.extend(process_snapshot(settings, snapshot, backend="heuristic"))

    new_inventory, new_events = merge_detections(store.inventory, new_detections)
    store.inventory = new_inventory
    store.detections.extend(new_detections)
    store.events.extend(new_events)
    store._save()

    return {
        "mode": "apply",
        "manual_snapshots": len(manual_snapshots),
        "added_missing_snapshots": len(missing_files),
        "duplicate_snapshot_paths": duplicates,
        "removed_detections": len(old_detection_ids),
        "removed_unconfirmed_items": len(removable_item_ids),
        "added_detections": len(new_detections),
        "after": snapshot_report(store, manual_snapshots),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Reprocess existing manual and pantry uploads into multi-region review detections.")
    parser.add_argument("--apply", action="store_true", help="Apply the migration. Without this flag, only print a dry-run report.")
    args = parser.parse_args()

    store = MemoryStore()
    store.configure(settings.database_path)

    if args.apply:
        backup = settings.data_dir / f"fridgemate_reprocess_backup_{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}.json"
        backup.write_text(json.dumps(store.export_payload(), indent=2, sort_keys=True), encoding="utf-8")

    report = reprocess(store, apply=args.apply)
    if args.apply:
        report["backup_path"] = str(backup)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
