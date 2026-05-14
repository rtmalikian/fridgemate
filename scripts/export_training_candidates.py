#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path

from backend.app.services.training_export import export_training_candidates
from backend.app.settings import settings
from backend.app.store import MemoryStore


def main() -> None:
    store = MemoryStore()
    store.configure(settings.database_path)
    target = export_training_candidates(
        output_dir=settings.data_dir / "training_candidates",
        inventory=store.inventory,
        detections=store.detections,
    )
    print(target)


if __name__ == "__main__":
    main()
