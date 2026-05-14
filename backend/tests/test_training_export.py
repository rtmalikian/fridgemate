from __future__ import annotations

from datetime import datetime

from backend.app.schemas import Detection, InventoryItem
from backend.app.services.training_export import export_training_candidates


def test_training_candidate_export_writes_confirmed_items(tmp_path) -> None:
    now = datetime.utcnow().isoformat()
    item = InventoryItem(
        id="item_1",
        name="apples",
        category="produce",
        location="fridge_top",
        first_seen_at=now,
        last_seen_at=now,
        confirmed=True,
    )
    detection = Detection(
        id="det_1",
        snapshot_id="snap_1",
        label="apples",
        confidence=0.9,
        bbox=[0.1, 0.2, 0.3, 0.4],
        zone="fridge_top",
    )
    target = export_training_candidates(tmp_path, [item], [detection])
    assert target.exists()
    assert '"label": "apples"' in target.read_text(encoding="utf-8")
