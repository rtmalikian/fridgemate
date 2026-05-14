from __future__ import annotations

from backend.app.schemas import InventoryItem, RecipeSuggestion
from backend.app.services.data_loader import recipes


def _norm(value: str) -> str:
    return value.strip().lower()


def suggest_recipes(items: list[InventoryItem]) -> list[RecipeSuggestion]:
    available_names = {_norm(item.name) for item in items}
    use_soon_names = {_norm(item.name) for item in items if item.status in {"use_soon", "likely_spoiled"}}
    suggestions: list[RecipeSuggestion] = []

    for recipe in recipes():
        required = {_norm(item) for item in recipe.ingredients}
        available = sorted(required & available_names)
        missing = sorted(required - available_names)
        uses_soon = sorted(required & use_soon_names)
        if not available:
            continue
        coverage = len(available) / max(1, len(required))
        urgency = len(uses_soon) * 0.35
        budget = 0.1 if recipe.budget_stretch else 0.0
        missing_penalty = len(missing) * 0.08
        score = round(max(0.0, coverage + urgency + budget - missing_penalty), 3)
        suggestions.append(
            RecipeSuggestion(
                recipe=recipe,
                score=score,
                available=available,
                missing=missing,
                uses_soon=uses_soon,
            )
        )

    return sorted(suggestions, key=lambda suggestion: suggestion.score, reverse=True)

