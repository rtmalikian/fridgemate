from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from backend.app.services.data_loader import shelf_life_rules


def parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)


def rule_for_item(name: str) -> dict[str, Any] | None:
    normalized = name.strip().lower()
    rules = shelf_life_rules()
    if normalized in rules:
        return rules[normalized]
    singular = normalized[:-1] if normalized.endswith("s") else normalized
    return rules.get(singular)


def expected_use_by(name: str, first_seen_at: str) -> str | None:
    rule = rule_for_item(name)
    if not rule:
        return None
    first_seen = parse_datetime(first_seen_at)
    return (first_seen + timedelta(days=int(rule["use_soon_days"]))).date().isoformat()


def freshness_status(name: str, first_seen_at: str, now: datetime | None = None) -> str:
    rule = rule_for_item(name)
    if not rule:
        return "unknown"
    current = now or datetime.utcnow()
    age_days = max(0, (current - parse_datetime(first_seen_at)).days)
    if age_days >= int(rule["spoil_days"]):
        return "likely_spoiled"
    if age_days >= int(rule["use_soon_days"]):
        return "use_soon"
    return "fresh"


def freshness_message(name: str, first_seen_at: str, now: datetime | None = None) -> tuple[str, str]:
    status = freshness_status(name, first_seen_at, now)
    age_days = max(0, ((now or datetime.utcnow()) - parse_datetime(first_seen_at)).days)
    if status == "fresh":
        return status, f"{name.title()} look recently tracked."
    if status == "use_soon":
        return status, f"Use {name} soon. They have been tracked for about {age_days} days."
    if status == "likely_spoiled":
        return status, f"Check {name}. They may no longer be good after about {age_days} days."
    return status, f"Confirm freshness for {name}. Fridgemate does not know this item's shelf life yet."

