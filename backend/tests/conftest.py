from __future__ import annotations

from pathlib import Path

import pytest

from backend.app.settings import Settings


@pytest.fixture()
def settings_tmp(tmp_path: Path) -> Settings:
    return Settings(
        profile="local_dev",
        data_dir=tmp_path,
        database_path=tmp_path / "fridgemate.sqlite3",
        snapshot_dir=tmp_path / "snapshots",
        fixture_dir=Path(__file__).resolve().parents[1] / "fixtures",
        ai_provider="disabled",
        cloud_ai_enabled=False,
        openfoodfacts_user_agent="FridgemateTests/0.1",
        camera_indexes=[0, 1, 2, 3],
        camera_zones=["fridge_top", "fridge_middle", "fridge_bottom", "freezer"],
        cors_allowed_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    )
