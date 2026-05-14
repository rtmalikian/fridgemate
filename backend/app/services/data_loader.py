from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from backend.app.schemas import Recipe

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


@lru_cache(maxsize=1)
def shelf_life_rules() -> dict[str, dict[str, Any]]:
    rows = load_json(DATA_DIR / "shelf_life_rules.json")
    return {row["name"].lower(): row for row in rows}


@lru_cache(maxsize=1)
def recipes() -> list[Recipe]:
    rows = load_json(DATA_DIR / "recipes.json")
    return [Recipe(**row) for row in rows]

