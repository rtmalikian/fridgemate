from __future__ import annotations

MANUAL_UPLOAD_LOCATIONS = {
    "fridge_top": "Fridge top",
    "fridge_middle": "Fridge middle",
    "fridge_bottom": "Fridge bottom",
    "fridge_top_drawer": "Fridge top drawer",
    "fridge_bottom_drawer": "Fridge bottom drawer",
    "fridge_door": "Fridge door",
    "freezer": "Freezer",
    "freezer_drawer": "Freezer drawer",
    "pantry": "Pantry",
}


def validate_manual_location(location: str) -> str:
    normalized = location.strip().lower()
    if normalized not in MANUAL_UPLOAD_LOCATIONS:
        allowed = ", ".join(MANUAL_UPLOAD_LOCATIONS)
        raise ValueError(f"Unsupported location '{location}'. Allowed locations: {allowed}")
    return normalized
