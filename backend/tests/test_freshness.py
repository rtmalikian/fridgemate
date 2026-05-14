from __future__ import annotations

from datetime import datetime, timedelta

from backend.app.services.freshness import expected_use_by, freshness_status


def test_freshness_status_transitions_to_use_soon() -> None:
    first_seen = (datetime.utcnow() - timedelta(days=29)).isoformat()
    assert freshness_status("apples", first_seen) == "use_soon"


def test_freshness_status_unknown_for_missing_rule() -> None:
    assert freshness_status("mystery leftovers", datetime.utcnow().isoformat()) == "unknown"


def test_expected_use_by_from_rule() -> None:
    first_seen = "2026-05-01T12:00:00"
    assert expected_use_by("spinach", first_seen) == "2026-05-06"

