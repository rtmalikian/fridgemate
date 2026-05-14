from __future__ import annotations

from datetime import datetime

from backend.app.schemas import InventoryItem
from backend.app.services.recipes import suggest_recipes


def item(name: str, status: str = "fresh") -> InventoryItem:
    now = datetime.utcnow().isoformat()
    return InventoryItem(
        id=f"item_{name}",
        name=name,
        category="test",
        location="pantry",
        first_seen_at=now,
        last_seen_at=now,
        status=status,
        confirmed=True,
    )


def test_recipe_ranking_prioritizes_expiring_ingredients() -> None:
    suggestions = suggest_recipes([item("spinach", "use_soon"), item("rice"), item("carrots")])
    assert suggestions
    assert suggestions[0].recipe.name == "Spinach Rice Bowl"
    assert "spinach" in suggestions[0].uses_soon


def test_recipe_missing_ingredients_are_reported() -> None:
    suggestions = suggest_recipes([item("apples")])
    apple_oats = next(s for s in suggestions if s.recipe.name == "Warm Apple Oats")
    assert "oats" in apple_oats.missing

