from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _split_csv(value: str, fallback: list[str]) -> list[str]:
    items = [item.strip() for item in value.split(",") if item.strip()]
    return items or fallback


@dataclass(frozen=True)
class Settings:
    profile: str
    data_dir: Path
    database_path: Path
    snapshot_dir: Path
    fixture_dir: Path
    ai_provider: str
    cloud_ai_enabled: bool
    openfoodfacts_user_agent: str
    camera_indexes: list[int]
    camera_zones: list[str]
    cors_allowed_origins: list[str]

    @classmethod
    def from_env(cls) -> "Settings":
        data_dir = Path(os.getenv("FRIDGEMATE_DATA_DIR", "./data"))
        indexes = _split_csv(os.getenv("FRIDGEMATE_CAMERA_INDEXES", "0,1,2,3"), ["0", "1", "2", "3"])
        return cls(
            profile=os.getenv("FRIDGEMATE_PROFILE", "local_dev"),
            data_dir=data_dir,
            database_path=Path(os.getenv("FRIDGEMATE_DATABASE", str(data_dir / "fridgemate.sqlite3"))),
            snapshot_dir=Path(os.getenv("FRIDGEMATE_SNAPSHOT_DIR", str(data_dir / "snapshots"))),
            fixture_dir=Path(os.getenv("FRIDGEMATE_FIXTURE_DIR", "./backend/fixtures")),
            ai_provider=os.getenv("FRIDGEMATE_AI_PROVIDER", "disabled"),
            cloud_ai_enabled=os.getenv("FRIDGEMATE_CLOUD_AI_ENABLED", "false").lower() in {"1", "true", "yes"},
            openfoodfacts_user_agent=os.getenv(
                "FRIDGEMATE_OPENFOODFACTS_USER_AGENT",
                "Fridgemate/0.1 (rtmalikian@gmail.com)",
            ),
            camera_indexes=[int(item) for item in indexes],
            camera_zones=_split_csv(
                os.getenv("FRIDGEMATE_CAMERA_ZONES", "fridge_top,fridge_middle,fridge_bottom,freezer"),
                ["fridge_top", "fridge_middle", "fridge_bottom", "freezer"],
            ),
            cors_allowed_origins=_split_csv(
                os.getenv("FRIDGEMATE_CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"),
                ["http://localhost:5173", "http://127.0.0.1:5173"],
            ),
        )


settings = Settings.from_env()
