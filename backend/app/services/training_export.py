from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from backend.app.schemas import Detection, InventoryItem


def export_training_candidates(
    output_dir: Path,
    inventory: list[InventoryItem],
    detections: list[Detection],
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / f"training_candidates_{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}.jsonl"
    confirmed_names = {item.name.lower(): item for item in inventory if item.confirmed}
    with target.open("w", encoding="utf-8") as handle:
        for detection in detections:
            item = confirmed_names.get(detection.label.lower())
            if not item:
                continue
            row = {
                "label": item.name,
                "category": item.category,
                "location": item.location,
                "bbox": detection.bbox,
                "confidence": detection.confidence,
                "source": detection.source,
                "snapshot_id": detection.snapshot_id,
                "crop_path": detection.crop_path,
                "inventory_item": asdict(item),
            }
            handle.write(json.dumps(row, sort_keys=True) + "\n")
    return target

